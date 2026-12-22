export class ApiError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly details: Record<string, unknown>;

  constructor(status: number, code: string, message: string, details: Record<string, unknown> = {}) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') ?? '';

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem('slotsync_token');
  } catch {
    return null;
  }
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean } = {}
): Promise<T> {
  const { skipAuth, headers, ...rest } = options;
  const reqHeaders = new Headers(headers);
  if (!reqHeaders.has('Content-Type') && rest.body && !(rest.body instanceof FormData)) {
    reqHeaders.set('Content-Type', 'application/json');
  }
  if (!skipAuth) {
    const token = getStoredToken();
    if (token) {
      reqHeaders.set('Authorization', `Bearer ${token}`);
    }
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...rest,
      headers: reqHeaders,
    });
  } catch {
    throw new ApiError(0, 'NETWORK_ERROR', 'Unable to reach SlotSync server. Check that the backend is running.');
  }

  const contentType = response.headers.get('content-type') || '';
  const data = contentType.includes('application/json') ? await response.json() : null;

  if (!response.ok) {
    const errObj = data?.error;
    throw new ApiError(
      response.status,
      errObj?.code || 'REQUEST_FAILED',
      errObj?.message || `Request failed with status ${response.status}.`,
      errObj?.details || {}
    );
  }

  return data as T;
}

export function buildWsUrl(path: string, token: string | null): string {
  const configured = (import.meta.env.VITE_WS_BASE_URL as string | undefined)?.replace(/\/$/, '');
  const base =
    configured && configured.length > 0
      ? configured
      : `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}`;
  const query = token ? `?token=${encodeURIComponent(token)}` : '';
  return `${base}${path}${query}`;
}
