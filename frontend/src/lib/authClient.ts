export interface AuthUser {
  id: string;
  email: string;
  fullName?: string;
  marketingConsent: boolean;
}

export interface AuthSession {
  accessToken: string;
  refreshToken: string;
  expiresAt: number;
  user: AuthUser;
}

export interface CaptchaChallenge {
  token: string;
  question: string;
  expiresAt: string;
}

export interface SignupPending {
  status: "pending_confirmation";
  email: string;
  pendingToken: string;
  emailSent: boolean;
  message: string;
}

export interface ConfirmPayload {
  pendingToken?: string;
  tokenHash?: string;
  type?: "signup" | "email";
  accessToken?: string;
  refreshToken?: string;
  expiresAt?: number;
  expiresIn?: number;
}

interface BackendSignupPending {
  status: "pending_confirmation";
  email: string;
  pending_token: string;
  confirmation_required: boolean;
  email_sent: boolean;
  message: string;
}

interface BackendSession {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  expires_at: number;
  user: {
    id: string;
    email: string | null;
    full_name?: string | null;
    marketing_consent?: boolean;
  };
}

export class AuthApiError extends Error {
  readonly status: number;
  readonly code?: string;

  constructor(status: number, message: string, code?: string) {
    super(message);
    this.name = "AuthApiError";
    this.status = status;
    this.code = code;
  }
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

function mapSession(payload: BackendSession): AuthSession {
  return {
    accessToken: payload.access_token,
    refreshToken: payload.refresh_token,
    expiresAt: payload.expires_at,
    user: {
      id: payload.user.id,
      email: payload.user.email ?? "",
      fullName: payload.user.full_name ?? undefined,
      marketingConsent: Boolean(payload.user.marketing_consent),
    },
  };
}

async function authRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body) headers.set("Content-Type", "application/json");
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    signal: AbortSignal.timeout(20000),
  });
  if (!response.ok) {
    let message = "Operazione non riuscita. Riprova.";
    let code: string | undefined;
    try {
      const body = (await response.json()) as {
        detail?: string;
        error?: { code?: string; message?: string };
      };
      message = body.error?.message ?? body.detail ?? message;
      code = body.error?.code;
    } catch {
      // Rete/proxy senza JSON: resta il messaggio generico.
    }
    throw new AuthApiError(response.status, message, code);
  }
  return (await response.json()) as T;
}

export async function loginRequest(email: string, password: string): Promise<AuthSession> {
  const payload = await authRequest<BackendSession>("/v1/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  return mapSession(payload);
}

export async function signupRequest(payload: {
  email: string;
  password: string;
  fullName: string;
  marketingConsent: boolean;
  cookieConsent: boolean;
  termsAccepted: boolean;
  termsVersion: string;
  captchaToken: string;
  captchaAnswer: string;
}): Promise<SignupPending> {
  const response = await authRequest<BackendSignupPending>("/v1/auth/signup", {
    method: "POST",
    body: JSON.stringify({
      email: payload.email,
      password: payload.password,
      full_name: payload.fullName,
      marketing_consent: payload.marketingConsent,
      cookie_consent: payload.cookieConsent,
      terms_accepted: payload.termsAccepted,
      terms_version: payload.termsVersion,
      captcha_token: payload.captchaToken,
      captcha_answer: payload.captchaAnswer,
    }),
  });
  return {
    status: "pending_confirmation",
    email: response.email,
    pendingToken: response.pending_token,
    emailSent: response.email_sent,
    message: response.message,
  };
}

export async function confirmRequest(payload: ConfirmPayload): Promise<AuthSession> {
  const response = await authRequest<BackendSession>("/v1/auth/confirm", {
    method: "POST",
    body: JSON.stringify({
      pending_token: payload.pendingToken,
      token_hash: payload.tokenHash,
      type: payload.type ?? "signup",
      access_token: payload.accessToken,
      refresh_token: payload.refreshToken,
      expires_at: payload.expiresAt,
      expires_in: payload.expiresIn,
    }),
  });
  return mapSession(response);
}

export async function resendConfirmationRequest(
  email: string,
  pendingToken?: string,
): Promise<{ sent: boolean; message: string }> {
  return authRequest<{ sent: boolean; message: string }>("/v1/auth/resend", {
    method: "POST",
    body: JSON.stringify({ email, pending_token: pendingToken }),
  });
}

export async function refreshRequest(refreshToken: string): Promise<AuthSession> {
  const payload = await authRequest<BackendSession>("/v1/auth/refresh", {
    method: "POST",
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
  return mapSession(payload);
}

export async function logoutRequest(accessToken: string): Promise<void> {
  if (!accessToken) return;
  await fetch(`${API_BASE}/v1/auth/logout`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}`, Accept: "application/json" },
    signal: AbortSignal.timeout(8000),
  });
}

export async function fetchCaptcha(): Promise<CaptchaChallenge> {
  const payload = await authRequest<{
    token: string;
    question: string;
    expires_at: string;
  }>("/v1/auth/captcha");
  return {
    token: payload.token,
    question: payload.question,
    expiresAt: payload.expires_at,
  };
}
