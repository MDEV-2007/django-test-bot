// Jonli raqib qidiruvi. Raqib shu vaqt ichida topilmasa yoki socket uzilsa,
// bir marta onFallback chaqiriladi (sahifa Ghost Replay jangini boshlaydi).
export const LIVE_SEARCH_TIMEOUT_MS = 8000;

export type LiveSearchEvent = { event?: string; [key: string]: unknown };

type SearchSocket = Pick<WebSocket, 'close' | 'onmessage' | 'onclose' | 'onerror'>;

/** `matched` va `search_failed` onEvent'ga beriladi; qaytgan funksiya qidiruvni jimgina bekor qiladi. */
export function watchLiveSearch(
  socket: SearchSocket,
  onEvent: (data: LiveSearchEvent) => void,
  onFallback: () => void,
  timeoutMs = LIVE_SEARCH_TIMEOUT_MS,
): () => void {
  let settled = false;
  const settle = () => {
    if (settled) return false;
    settled = true;
    clearTimeout(timer);
    socket.close();
    return true;
  };
  const fallback = () => { if (settle()) onFallback(); };
  const timer = setTimeout(fallback, timeoutMs);

  socket.onmessage = (e) => {
    let data: LiveSearchEvent;
    try { data = JSON.parse(e.data); } catch { return; }
    if (data.event === 'matched' || data.event === 'search_failed') {
      if (settle()) onEvent(data);
    }
  };
  socket.onclose = fallback;
  socket.onerror = fallback;
  return () => { settle(); };
}
