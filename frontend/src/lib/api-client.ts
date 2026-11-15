import { useAuthStore, type Profile, ACCESS_KEY, REFRESH_KEY } from './auth-store';
import { isTelegramEnv } from './telegram';
import { getSource } from './attribution';

/* API manzili.
 *
 * Sukut bo'yicha BO'SH satr — ya'ni so'rovlar sahifaning o'z origin'iga ketadi
 * (`/api/...`) va Next ularni `next.config.ts` dagi rewrite orqali Django'ga uzatadi.
 * Bu eng ishonchli holat: tunnel manzili o'zgarsa ham hech narsani qayta yig'ish
 * (build) shart emas, CORS muammosi umuman yo'q va telefon `localhost` ga urinmaydi.
 *
 * Alohida domen kerak bo'lsa (masalan backend boshqa serverda) — `NEXT_PUBLIC_API_URL`
 * ni to'liq manzil bilan to'ldiring. `??` emas `||` ishlatilmaydi: bo'sh satr ATAYLAB
 * "shu origin" degani. */
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? '';

const API_TIMEOUT_MS = 60_000;

/* `AbortSignal.timeout` eski Telegram WebView'larida (iOS < 16) yo'q — u yerda
   so'rov taymautsiz ketadi, lekin umuman yiqilmaydi. */
function timeoutSignal(): AbortSignal | undefined {
  return typeof AbortSignal !== 'undefined' && typeof AbortSignal.timeout === 'function'
    ? AbortSignal.timeout(API_TIMEOUT_MS)
    : undefined;
}

export class ApiError extends Error {
  status: number;
  /* Serverning to'liq javob tanasi. `message` faqat qisqa kod bo'lishi mumkin
     ("premium_required"), foydalanuvchiga ko'rsatiladigan matn esa shu yerda
     `message` maydonida keladi — chaqiruvchi kerak bo'lsa o'shani oladi. */
  payload: Record<string, unknown>;
  constructor(status: number, message: string, payload: Record<string, unknown> = {}) {
    super(message);
    this.status = status;
    this.payload = payload;
  }
}

/* Majburiy kanal obunasi FAQAT Telegram ichida qo'llanadi: bot orqali kirgan
   foydalanuvchidan kanalga a'zo bo'lish so'raladi, oddiy brauzerdan saytga kirgan
   odamdan — yo'q (hisobiga Telegram ulangan bo'lsa ham). Server buni shu sarlavha
   orqali biladi (accounts/permissions.py, accounts/api.py `_from_miniapp`).

   `isTelegramEnv` sessiyaga yozib qo'yadi, ya'ni ichki navigatsiyada `#tgWebApp...`
   fragmenti yo'qolsa ham javob o'zgarmaydi. */
function miniAppHeader(): Record<string, string> {
  return isTelegramEnv() ? { 'X-Telegram-Miniapp': '1' } : {};
}

// Bir vaqtning o'zida bir nechta so'rovlar refresh chaqirsa, ularni bitta
// yagona Promise'ga birlashtirish (Deduplication / Mutex). Bu serverga parallel
// so'rovlar tushishi va token rotation poygasi (race condition) tufayli
// sessiya o'chib ketishining oldini oladi.
let refreshPromise: Promise<string | null> | null = null;

/* Refresh vaqtinchalik (tarmoq / 5xx) sabab bajarilmadi — sessiya YAROQLI, faqat hozir
   yangilab bo'lmadi. Bunday holatda foydalanuvchi chiqarib yuborilmaydi (audit FE-002):
   ilgari mobil tarmoq bir lahza uzilsa, token muddati tugagan zahoti hisobdan chiqib ketardi. */
class RefreshUnavailableError extends Error {}

function storedTokens(): { access: string | null; refresh: string | null } {
  if (typeof window === 'undefined') return { access: null, refresh: null };
  try {
    return { access: localStorage.getItem(ACCESS_KEY), refresh: localStorage.getItem(REFRESH_KEY) };
  } catch {
    return { access: null, refresh: null };
  }
}

function saveTokens(access: string, refresh?: string) {
  useAuthStore.getState().setAccess(access);
  if (refresh) useAuthStore.setState({ refresh });
  if (typeof window === 'undefined') return;
  try {
    localStorage.setItem(ACCESS_KEY, access);
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
  } catch { /* storage */ }
}

async function refreshAccessToken(): Promise<string | null> {
  if (refreshPromise) {
    return refreshPromise;
  }

  refreshPromise = (async () => {
    try {
      const state = useAuthStore.getState();
      const currentRefresh = state.refresh || storedTokens().refresh;
      let transient = false;

      // 1. Refresh token orqali yangilash. Server endi har refreshda YANGI refresh token
      //    beradi (rotation) va eskisini bekor qiladi — yangisi albatta saqlanadi.
      if (currentRefresh) {
        try {
          const res = await fetch(`${API_URL}/api/auth/refresh/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh: currentRefresh }),
          });

          if (res.ok) {
            const data = await res.json();
            if (data.access) {
              saveTokens(data.access as string, data.refresh as string | undefined);
              return data.access as string;
            }
          } else if (res.status === 400 || res.status === 401) {
            // Boshqa tab shu refresh tokenni allaqachon almashtirgan bo'lishi mumkin —
            // u holda yangi juftlik localStorage'da turibdi.
            const stored = storedTokens();
            if (stored.refresh && stored.refresh !== currentRefresh && stored.access) {
              useAuthStore.setState({ access: stored.access, refresh: stored.refresh });
              return stored.access;
            }
          } else {
            transient = true; // 429 / 5xx — server vaqtincha javob bermadi
          }
        } catch (err) {
          console.warn('Token refresh network error:', err);
          transient = true;
        }
      }

      if (transient) {
        throw new RefreshUnavailableError('refresh temporarily unavailable');
      }

      // 2. Refresh yaroqsiz yoki yo'q: Telegram Mini App ichida avtomatik qayta kirish
      if (typeof window !== 'undefined' && isTelegramEnv()) {
        try {
          const tg = (window as unknown as { Telegram?: { WebApp?: { initData?: string; initDataUnsafe?: { start_param?: string } } } }).Telegram?.WebApp;
          const initData = tg?.initData;
          if (initData) {
            const res = await fetch(`${API_URL}/api/auth/telegram/`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json', ...miniAppHeader() },
              body: JSON.stringify({ initData, start_param: tg?.initDataUnsafe?.start_param, source: getSource() }),
            });
            if (res.ok) {
              const data = await res.json();
              if (data.access) {
                useAuthStore.getState().setSession(data.access, data.refresh, data.user);
                return data.access as string;
              }
            }
          }
        } catch (tgErr) {
          console.warn('Telegram auto re-auth error:', tgErr);
        }
      }

      // 3. Refresh aniq yaroqsiz va qayta kirish ham bo'lmadi — chiqish
      useAuthStore.getState().logout();
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

/** JSON API call to the Django backend, attaching the JWT and retrying once on a 401
 * after a token refresh — see accounts/api.py for why this is JWT, not the session cookie. */
/* Server panel MFA tasdig'i eskirgan (12 soat) yoki yo'q: panel sahifasini qayta yuklaymiz —
   PanelShell /api/panel/mfa/status/ ni qayta so'raydi va MFA kod ekranini ko'rsatadi. */
function handleMfaRequired(status: number, body: Record<string, unknown>) {
  if (status !== 403 || body?.code !== 'MFA_REQUIRED' || typeof window === 'undefined') return;
  if (window.location.pathname.startsWith('/panel') && !sessionStorage.getItem('ilm_mfa_reload')) {
    sessionStorage.setItem('ilm_mfa_reload', '1');
    window.location.reload();
  }
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  let { access } = useAuthStore.getState();
  if (!access && typeof window !== 'undefined') {
    access = localStorage.getItem(ACCESS_KEY);
  }

  const isFormData = typeof FormData !== 'undefined' && init.body instanceof FormData;

  /* Server osilib qolsa so'rov abadiy kutmasin: ilgari dashboard shunday holatda cheksiz
     skeleton ko'rsatib turardi. 60s — AI baholash (finish, esse) uchun ham yetarli.
     Chaqiruvchi o'z `signal`ini bersa, o'shasi ishlatiladi. */
  const doFetch = async (token: string | null) =>
    fetch(`${API_URL}${path}`, {
      signal: timeoutSignal(),
      ...init,
      headers: {
        ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...miniAppHeader(),
        ...init.headers,
      },
    });

  let res: Response;
  try {
    res = await doFetch(access);
    if (res.status === 401) {
      access = await refreshAccessToken();
      if (access) {
        res = await doFetch(access);
      } else {
        // Eskirgan token rad etilganda, ochiq (public) API'lar uchun bir marta tokensiz so'rab ko'ramiz
        res = await doFetch(null);
      }
    }
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    if (err instanceof RefreshUnavailableError) {
      throw new ApiError(0, "Internet aloqasi yoki server bilan bog'lanishda uzilish yuz berdi. Iltimos qayta urinib ko'ring.");
    }
    if (err instanceof DOMException && err.name === 'TimeoutError') {
      throw new ApiError(0, "Server javob bermadi. Birozdan so'ng qayta urinib ko'ring.");
    }
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    throw new ApiError(0, "Internet aloqasi yoki server bilan bog'lanishda uzilish yuz berdi. Iltimos qayta urinib ko'ring.");
  }

  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    handleMfaRequired(res.status, body);
    throw new ApiError(res.status, httpErrorMessage(res, body), body);
  }
  return res.json() as Promise<T>;
}

/** Same as apiFetch, but for multipart/form-data (file uploads) — the browser must set its
 * own Content-Type (with the multipart boundary), so this deliberately does NOT send one. */
export async function apiUpload<T>(path: string, formData: FormData): Promise<T> {
  let { access } = useAuthStore.getState();
  if (!access && typeof window !== 'undefined') {
    access = localStorage.getItem(ACCESS_KEY);
  }

  const doFetch = async (token: string | null) =>
    fetch(`${API_URL}${path}`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    });

  let res: Response;
  try {
    res = await doFetch(access);
    if (res.status === 401) {
      access = await refreshAccessToken();
      if (access) {
        res = await doFetch(access);
      }
    }
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError(0, "Fayl yuklashda tarmoq xatoligi yuz berdi. Internetni tekshirib qayta urinib ko'ring.");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new ApiError(res.status, httpErrorMessage(res, body), body);
  }
  return res.json() as Promise<T>;
}

export async function login(username: string, password: string) {
  const data = await apiFetch<{ access: string; refresh: string; user: Profile }>(
    '/api/auth/login/',
    { method: 'POST', body: JSON.stringify({ username, password }) },
  );
  useAuthStore.getState().setSession(data.access, data.refresh, data.user);
  return data.user;
}

export async function register(payload: { username: string; first_name: string; last_name?: string; password: string; ref?: string }) {
  const data = await apiFetch<{ access: string; refresh: string; user: Profile }>(
    '/api/auth/register/',
    { method: 'POST', body: JSON.stringify({ ...payload, source: getSource() }) },
  );
  useAuthStore.getState().setSession(data.access, data.refresh, data.user);
  return data.user;
}

export async function fetchMe() {
  return apiFetch<Profile>('/api/auth/me/');
}

export async function fetchAuthConfig() {
  return apiFetch<{ google_client_id: string | null; telegram_bot_username: string | null }>('/api/auth/config/');
}

export async function loginWithGoogle(credential: string, ref?: string) {
  const data = await apiFetch<{ access: string; refresh: string; user: Profile }>(
    '/api/auth/google/',
    { method: 'POST', body: JSON.stringify({ credential, ref, source: getSource() }) },
  );
  useAuthStore.getState().setSession(data.access, data.refresh, data.user);
  return data.user;
}

export async function loginWithTelegram(initData: string, startParam?: string) {
  const data = await apiFetch<{ access: string; refresh: string; user: Profile }>(
    '/api/auth/telegram/',
    { method: 'POST', body: JSON.stringify({ initData, start_param: startParam, source: getSource() }) },
  );
  useAuthStore.getState().setSession(data.access, data.refresh, data.user);
  return data.user;
}

export { refreshAccessToken, API_URL };

/** Foydalanuvchiga ko'rinadigan xabar. 429 va 5xx uchun DRF/serverning inglizcha yoki HTML
 *  matni ("Request was throttled...", "Internal Server Error") o'rniga o'zbekcha xabar. */
function httpErrorMessage(res: Response, body: unknown): string {
  if (res.status === 429) {
    const retry = Number(res.headers.get('Retry-After'));
    return retry > 0
      ? `Juda ko'p so'rov yuborildi. ${Math.ceil(retry)} soniyadan so'ng qayta urinib ko'ring.`
      : "Juda ko'p so'rov yuborildi. Birozdan so'ng qayta urinib ko'ring.";
  }
  const b = body && typeof body === 'object' ? (body as Record<string, unknown>) : {};
  const serverMsg = b.error || b.detail || b.message;
  // 503 — bizning o'zbekcha xabarlarimiz (masalan "AI hozir ishlamayapti"); 500 — ichki xato matni ko'rsatilmaydi.
  if (serverMsg && (res.status < 500 || res.status === 503)) return String(serverMsg);
  if (res.status >= 500) return "Serverda vaqtinchalik xatolik. Birozdan so'ng qayta urinib ko'ring.";
  if (res.status === 401) return "Sessiya tugadi. Iltimos, qayta kiring.";
  if (res.status === 403) return "Bu amalga ruxsatingiz yo'q.";
  if (res.status === 404) return "Ma'lumot topilmadi.";
  return (res.statusText && res.statusText.trim()) || `Server ${res.status} xato qaytardi`;
}

/** Himoyalangan faylni (rasm, zaxira) Authorization header bilan yuklaydi va Blob qaytaradi.
 *  Ilgari JWT `?token=` sifatida URL'ga qo'yilardi — u server loglari, brauzer tarixi va
 *  Referer orqali chiqib ketishi mumkin edi. */
export async function apiFetchBlob(path: string): Promise<Blob> {
  let { access } = useAuthStore.getState();
  if (!access && typeof window !== 'undefined') {
    access = localStorage.getItem(ACCESS_KEY);
  }
  const doFetch = (token: string | null) =>
    fetch(`${API_URL}${path}`, {
      signal: timeoutSignal(),
      headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...miniAppHeader() },
    });
  let res = await doFetch(access);
  if (res.status === 401) {
    try {
      access = await refreshAccessToken();
    } catch {
      throw new ApiError(0, "Internet aloqasi yoki server bilan bog'lanishda uzilish yuz berdi. Iltimos qayta urinib ko'ring.");
    }
    // Token yangilanmasa ham ochiq endpointlar mehmon sifatida ishlashi uchun tokensiz qayta so'raymiz.
    res = await doFetch(access || null);
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new ApiError(res.status, httpErrorMessage(res, body), body);
  }
  return res.blob();
}
