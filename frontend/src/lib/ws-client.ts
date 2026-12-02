import { useAuthStore } from './auth-store';

/* WebSocket manzili API bilan bir xil mantiqda: `NEXT_PUBLIC_API_URL` bo'sh bo'lsa
   sahifaning o'z origin'i ishlatiladi (https -> wss). */
function wsBase() {
  const configured = process.env.NEXT_PUBLIC_API_URL ?? '';
  if (configured) return configured.replace(/^http/, 'ws');
  if (typeof window === 'undefined') return '';
  return window.location.origin.replace(/^http/, 'ws');
}

/** Opens a WebSocket to the Django Channels backend. The JWT is passed via the
 *  Sec-WebSocket-Protocol header as ``access_token.<jwt>`` so it never appears in
 *  URLs, browser history, server access logs, or proxy logs (audit P0-03). The server
 *  echoes the subprotocol on accept. Extra query params (e.g. ``subject=math``) are
 *  still appended to the URL since they carry no secrets. */
export function openSocket(path: string, extraParams: Record<string, string> = {}) {
  const access = useAuthStore.getState().access;
  const params = new URLSearchParams(extraParams);
  const qs = params.toString();
  const url = `${wsBase()}${path}${qs ? `?${qs}` : ''}`;
  const protocols = access ? [`access_token.${access}`] : undefined;
  return new WebSocket(url, protocols);
}
