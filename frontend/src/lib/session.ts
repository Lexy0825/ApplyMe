import {
  refreshRequest,
  type AuthSession,
} from "./authClient";

const STORAGE_KEY = "applyme.auth.session";
export const AUTH_CHANGE_EVENT = "applyme:auth-change";
let refreshInFlight: Promise<string> | null = null;

function isSession(value: unknown): value is AuthSession {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<AuthSession>;
  return (
    typeof candidate.accessToken === "string" &&
    typeof candidate.refreshToken === "string" &&
    typeof candidate.expiresAt === "number" &&
    Boolean(candidate.user)
  );
}

export function readSession(): AuthSession | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed: unknown = JSON.parse(raw);
    return isSession(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

export function saveSession(session: AuthSession): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
  emitAuthChange();
}

export function clearSession(): void {
  localStorage.removeItem(STORAGE_KEY);
  emitAuthChange();
}

export function emitAuthChange(): void {
  window.dispatchEvent(new Event(AUTH_CHANGE_EVENT));
}

/**
 * Return a valid access token. A session close to expiry is refreshed once;
 * concurrent callers share the same refresh request.
 */
export async function getAccessToken(): Promise<string> {
  const session = readSession();
  if (!session) return "";
  if (session.expiresAt * 1000 - Date.now() > 60_000) return session.accessToken;
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    try {
      const refreshed = await refreshRequest(session.refreshToken);
      saveSession(refreshed);
      return refreshed.accessToken;
    } catch {
      clearSession();
      return "";
    } finally {
      refreshInFlight = null;
    }
  })();
  return refreshInFlight;
}
