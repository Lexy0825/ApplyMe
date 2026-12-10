import type {
  AdminCompany,
  AuthSession,
  CaptchaChallenge,
  CompanyAccount,
  ContactRequest,
  JobDraft,
  JobRequirements,
  MatchCandidate,
  MatchRun,
  OnboardingResult,
  SignupPending,
} from "../types";

const BUSINESS_BASE = (import.meta.env.VITE_BUSINESS_API_URL ?? "").replace(/\/$/, "");
const AUTH_BASE = (import.meta.env.VITE_AUTH_API_URL ?? "").replace(/\/$/, "");
const SESSION_KEY = "applyme.business.session";
export const SESSION_EVENT = "applyme:business-session";

export class ApiError extends Error {
  readonly status: number;
  readonly code?: string;
  readonly details?: Record<string, unknown>;

  constructor(status: number, message: string, code?: string, details?: Record<string, unknown>) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

interface BackendAuthSession {
  access_token: string;
  refresh_token: string;
  expires_at: number;
  user: { id: string; email: string | null; full_name?: string | null };
}

function mapSession(payload: BackendAuthSession): AuthSession {
  return {
    accessToken: payload.access_token,
    refreshToken: payload.refresh_token,
    expiresAt: payload.expires_at,
    user: {
      id: payload.user.id,
      email: payload.user.email ?? "",
      fullName: payload.user.full_name ?? undefined,
    },
  };
}

export function readSession(): AuthSession | null {
  try {
    const raw = localStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<AuthSession>;
    if (
      typeof parsed.accessToken !== "string" ||
      typeof parsed.refreshToken !== "string" ||
      typeof parsed.expiresAt !== "number" ||
      !parsed.user
    ) {
      return null;
    }
    return parsed as AuthSession;
  } catch {
    return null;
  }
}

export function saveSession(session: AuthSession): void {
  localStorage.setItem(SESSION_KEY, JSON.stringify(session));
  window.dispatchEvent(new Event(SESSION_EVENT));
}

export function clearSession(): void {
  localStorage.removeItem(SESSION_KEY);
  window.dispatchEvent(new Event(SESSION_EVENT));
}

/** Le tabelle business non sono ancora state create nel database. */
export function isSchemaMissing(cause: unknown): boolean {
  return cause instanceof ApiError && cause.code === "business_schema_missing";
}

async function parseError(response: Response): Promise<ApiError> {
  try {
    const body = (await response.json()) as {
      error?: { message?: string; code?: string; details?: Record<string, unknown> };
      detail?: string;
    };
    return new ApiError(
      response.status,
      body.error?.message ?? body.detail ?? "Operazione non riuscita.",
      body.error?.code,
      body.error?.details,
    );
  } catch {
    return new ApiError(response.status, "Operazione non riuscita.");
  }
}

let refreshInFlight: Promise<string> | null = null;

async function accessToken(): Promise<string> {
  const session = readSession();
  if (!session) return "";
  if (session.expiresAt * 1000 - Date.now() > 60_000) return session.accessToken;
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    try {
      const response = await fetch(`${AUTH_BASE}/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ refresh_token: session.refreshToken }),
      });
      if (!response.ok) throw await parseError(response);
      const refreshed = mapSession((await response.json()) as BackendAuthSession);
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

async function request<T>(
  base: string,
  path: string,
  init: RequestInit = {},
  authenticated = true,
): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body) headers.set("Content-Type", "application/json");
  if (authenticated) {
    const token = await accessToken();
    if (token) headers.set("Authorization", `Bearer ${token}`);
  }
  const response = await fetch(`${base}${path}`, {
    ...init,
    headers,
    signal: AbortSignal.timeout(30_000),
  });
  if (!response.ok) {
    const error = await parseError(response);
    if (response.status === 401 && authenticated) clearSession();
    throw error;
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function business<T>(path: string, init: RequestInit = {}): Promise<T> {
  return request<T>(BUSINESS_BASE, `/business/v1${path}`, init);
}

function auth<T>(path: string, init: RequestInit = {}): Promise<T> {
  return request<T>(AUTH_BASE, `/v1/auth${path}`, init, false);
}

export async function login(email: string, password: string): Promise<AuthSession> {
  const payload = await auth<BackendAuthSession>("/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  return mapSession(payload);
}

export async function signup(payload: {
  email: string;
  password: string;
  fullName: string;
  marketingConsent: boolean;
  cookieConsent: boolean;
  captchaToken: string;
  captchaAnswer: string;
}): Promise<SignupPending> {
  return auth<SignupPending>("/signup", {
    method: "POST",
    body: JSON.stringify({
      email: payload.email,
      password: payload.password,
      full_name: payload.fullName,
      marketing_consent: payload.marketingConsent,
      cookie_consent: payload.cookieConsent,
      captcha_token: payload.captchaToken,
      captcha_answer: payload.captchaAnswer,
    }),
  });
}

export async function captcha(): Promise<CaptchaChallenge> {
  return auth<CaptchaChallenge>("/captcha");
}

export async function confirm(payload: {
  pendingToken?: string;
  tokenHash?: string;
  accessToken?: string;
  refreshToken?: string;
  expiresAt?: number;
}): Promise<AuthSession> {
  const result = await auth<BackendAuthSession>("/confirm", {
    method: "POST",
    body: JSON.stringify({
      pending_token: payload.pendingToken,
      token_hash: payload.tokenHash,
      type: "signup",
      access_token: payload.accessToken,
      refresh_token: payload.refreshToken,
      expires_at: payload.expiresAt,
    }),
  });
  return mapSession(result);
}

export function me(): Promise<CompanyAccount> {
  return business<CompanyAccount>("/me");
}

export function onboard(payload: {
  company_name: string;
  legal_name?: string;
  vat_number?: string;
  website?: string;
  work_email: string;
  contact_name: string;
}): Promise<OnboardingResult> {
  return business<OnboardingResult>("/onboarding", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export interface QuestionnaireQuestion {
  id: string;
  kind: "choice" | "open";
  prompt: string;
  options?: string[] | null;
  skill?: string | null;
}

export interface Questionnaire {
  id: string;
  token: string;
  status: string;
  job_title?: string | null;
  candidate_ref?: string | null;
  questions: QuestionnaireQuestion[];
  created_at?: string | null;
  expires_at?: string | null;
  submitted_at?: string | null;
  score?: number | null;
  link: string;
}

export function createQuestionnaire(payload: {
  job_id?: string;
  match_candidate_id?: string;
  choice_questions: { prompt: string; options: string[]; correct_index: number }[];
}): Promise<Questionnaire> {
  return business<Questionnaire>("/questionnaires", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listQuestionnaires(jobId?: string): Promise<Questionnaire[]> {
  const query = jobId ? `?job_id=${encodeURIComponent(jobId)}` : "";
  return business<Questionnaire[]>(`/questionnaires${query}`);
}

export function listJobs(): Promise<JobDraft[]> {
  return business<JobDraft[]>("/job-drafts");
}

export function getJob(id: string): Promise<JobDraft> {
  return business<JobDraft>(`/job-drafts/${id}`);
}

export function createJob(payload: {
  title: string;
  description: string;
}): Promise<JobDraft> {
  return business<JobDraft>("/job-drafts", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateJob(
  id: string,
  payload: { title?: string; description?: string; requirements?: JobRequirements },
): Promise<JobDraft> {
  return business<JobDraft>(`/job-drafts/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function analyzeJob(
  id: string,
  requirements?: JobRequirements,
): Promise<JobDraft> {
  return business<JobDraft>(`/job-drafts/${id}/analyze`, {
    method: "POST",
    body: JSON.stringify(requirements ?? null),
  });
}

export function startMatch(jobId: string): Promise<MatchRun> {
  return business<MatchRun>(`/job-drafts/${jobId}/match-runs`, {
    method: "POST",
    headers: { "Idempotency-Key": `match-${jobId}-${crypto.randomUUID()}` },
    body: JSON.stringify({ refresh: true }),
  });
}

export function getLatestRun(jobId: string): Promise<MatchRun | null> {
  return business<MatchRun | null>(`/job-drafts/${jobId}/match-runs`);
}

export function getRun(runId: string): Promise<MatchRun> {
  return business<MatchRun>(`/match-runs/${runId}`);
}

export function getCandidates(runId: string): Promise<MatchCandidate[]> {
  return business<MatchCandidate[]>(`/match-runs/${runId}/candidates`);
}

export function requestContact(resultId: string, message: string): Promise<ContactRequest> {
  return business<ContactRequest>(`/match-results/${resultId}/contact-request`, {
    method: "POST",
    body: JSON.stringify({ message }),
  });
}

export function adminCompanies(status?: string): Promise<AdminCompany[]> {
  const query = status ? `?status=${encodeURIComponent(status)}` : "";
  return business<AdminCompany[]>(`/admin/companies${query}`);
}

export function decideCompany(
  id: string,
  action: "approve" | "reject" | "suspend",
  reason?: string,
): Promise<CompanyAccount> {
  return business<CompanyAccount>(`/admin/companies/${id}/${action}`, {
    method: "POST",
    body: JSON.stringify({ reason: reason || null }),
  });
}

export function setCandidateVisibility(payload: {
  visible: boolean;
  headline?: string;
  role_families?: string[];
  skills?: string[];
  languages?: string[];
  locations?: string[];
  work_modes?: string[];
  seniority_band?: number;
  years_experience?: number;
}): Promise<{ visible: boolean; message: string }> {
  return business<{ visible: boolean; message: string }>("/candidate-visibility", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}
