import type {
  ApiResult,
  Application,
  CvChange,
  CvVersion,
  Job,
  JobContact,
  JobSource,
  LetterView,
  Profile,
  ProfileExtraction,
  SearchFilters,
  SearchFiltersProposal,
} from "../types";
import {
  mapCvChange,
  mapCvVersion,
  mapJobOut,
  mapLetter,
  photoDataUrl,
  type BackendCvChange,
  type BackendCvVersion,
  type BackendJobOut,
  type BackendLetter,
  type BackendSearchResultSet,
} from "./backend";

/**
 * Profilo, ricerca, CV, tailoring e lettera parlano con il backend.
 *
 * In sviluppo Vite inoltra `/api` e `/v1` a http://127.0.0.1:8000, quindi non
 * serve configurare CORS. In produzione impostare VITE_API_BASE_URL.
 */
import { clearSession, getAccessToken } from "./session";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
const cvPhotoCache = new Map<string, string | null>();
const SUPABASE_URL = (import.meta.env.VITE_SUPABASE_URL ?? "").replace(/\/$/, "");
const SUPABASE_ANON_KEY = (import.meta.env.VITE_SUPABASE_ANON_KEY ?? "").trim();


/** Errore HTTP del backend, distinto dagli errori di rete/parsing. */
export class ApiHttpError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiHttpError";
    this.status = status;
  }
}

/** Errore di autenticazione del backend. */
export class ApiAuthError extends ApiHttpError {
  constructor(status: number) {
    super(
      status,
      status === 401
        ? "Accesso non riuscito. Aggiorna la sessione e riprova."
        : "Non hai i permessi per accedere a queste informazioni.",
    );
    this.name = "ApiAuthError";
  }
}

async function request<T>(path: string, init: RequestInit = {}, timeoutMs = 8000): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body) headers.set("Content-Type", "application/json");
  const token = await getAccessToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    signal: AbortSignal.timeout(timeoutMs),
  });
  if (response.status === 401 || response.status === 403) {
    if (response.status === 401) clearSession();
    throw new ApiAuthError(response.status);
  }
  if (!response.ok) {
    throw new ApiHttpError(response.status, await describeError(response));
  }
  return (await response.json()) as T;
}

async function describeError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: string; error?: { message?: string } };
    if (body.detail) return body.detail;
    if (body.error?.message) return body.error.message;
  } catch {
    // Il proxy restituisce HTML quando il backend è spento.
  }
  return "Il servizio non è al momento disponibile. Riprova tra poco.";
}

async function downloadPdf(path: string, filename: string, query = ""): Promise<void> {
  const token = await getAccessToken();
  const response = await fetch(`${API_BASE}${path}${query}`, {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    signal: AbortSignal.timeout(60000),
  });
  if (response.status === 401 || response.status === 403) {
    if (response.status === 401) clearSession();
    throw new ApiAuthError(response.status);
  }
  if (!response.ok) {
    throw new ApiHttpError(response.status, await describeError(response));
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.rel = "noopener";
  link.click();
  URL.revokeObjectURL(url);
}

async function uploadAndParseCv(file: File): Promise<CvVersion> {
  if (file.size === 0) throw new Error("Il file è vuoto.");
  if (file.size > 8 * 1024 * 1024) throw new Error("Il file supera il limite di 8 MB.");
  if (file.type !== "application/pdf" && !file.name.toLowerCase().endsWith(".pdf")) {
    throw new Error("Scegli un file PDF.");
  }
  if (!SUPABASE_URL || !SUPABASE_ANON_KEY) {
    throw new Error("Il caricamento dei CV non è configurato.");
  }
  const signature = new Uint8Array(await file.slice(0, 5).arrayBuffer());
  if (new TextDecoder().decode(signature) !== "%PDF-") throw new Error("Il file non è un PDF valido.");

  const ticket = await request<{
    document_id: string;
    bucket: string;
    path: string;
    token?: string | null;
    signed_url?: string | null;
    expires_in?: number;
  }>("/v1/cv/upload-url", {
    method: "POST",
    body: JSON.stringify({ filename: file.name, mime_type: "application/pdf", byte_size: file.size }),
  });
  if (!ticket.token) throw new Error("Non è stato possibile preparare il caricamento.");

  const storagePath = ticket.path.split("/").map(encodeURIComponent).join("/");
  const signedPath = ticket.signed_url ?? `/object/upload/sign/${encodeURIComponent(ticket.bucket)}/${storagePath}`;
  const uploadUrl = new URL(
    signedPath.startsWith("http")
      ? signedPath
      : `${SUPABASE_URL}${signedPath.startsWith("/storage/v1") ? "" : "/storage/v1"}${signedPath.startsWith("/") ? signedPath : `/${signedPath}`}`,
  );
  if (!uploadUrl.searchParams.has("token")) uploadUrl.searchParams.set("token", ticket.token);
  // Supabase Storage accetta i signed upload solo con PUT (POST è riservato
  // all'upload multipart autenticato e risponde 400 su un token firmato).
  const uploaded = await fetch(uploadUrl, {
    method: "PUT",
    headers: { "Content-Type": "application/pdf", "x-upsert": "false" },
    body: file,
  });
  if (!uploaded.ok) throw new Error("Caricamento non riuscito. Riprova.");

  const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
  const sha256 = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
  // Il documento nasce con un id generato dal backend: è quello da usare per
  // il parse, non il document_id del ticket di upload.
  const document = await request<{ id: string }>("/v1/cv/documents", {
    method: "POST",
    body: JSON.stringify({
      title: file.name.replace(/\.pdf$/i, ""),
      storage_path: ticket.path,
      mime_type: "application/pdf",
      byte_size: file.size,
      sha256,
      original_filename: file.name,
    }),
  });
  const version = await request<BackendCvVersion>(
    `/v1/cv/documents/${encodeURIComponent(document.id)}/parse`,
    { method: "POST" },
    120000,
  );
  return mapCvVersion(version);
}

/**
 * Estrae il profilo dal testo di una versione CV già salvata: il testo non
 * passa dal browser, il backend lo legge dal database.
 */
async function extractProfileFromVersion(versionId: string): Promise<ApiResult<ProfileExtraction>> {
  const row = await request<{
    headline?: string | null;
    summary?: string | null;
    facts?: {
      id: string;
      kind: string;
      label: string;
      detail?: string | null;
      source: string;
      confidence?: number | null;
      category?: string | null;
      provenance?: { category?: string | null } | null;
      is_verified?: boolean;
    }[];
    warnings?: string[];
    is_mock?: boolean;
  }>(`/v1/cv/versions/${encodeURIComponent(versionId)}/profile`, { method: "POST" }, 120000);
  return {
    data: {
      headline: row.headline ?? null,
      summary: row.summary ?? null,
      facts: (row.facts ?? []).map((fact) => ({
        id: fact.id,
        kind: fact.kind as ProfileExtraction["facts"][number]["kind"],
        label: fact.label,
        detail: fact.detail ?? undefined,
        source: fact.source as ProfileExtraction["facts"][number]["source"],
        confidence: fact.confidence ?? undefined,
        category: fact.category ?? fact.provenance?.category ?? undefined,
        isVerified: Boolean(fact.is_verified),
      })),
      warnings: row.warnings ?? [],
      isMock: Boolean(row.is_mock),
    },
    source: "api",
  };
}

/** Rilancia gli errori di autenticazione: il fallback è solo per la rete. */
function rethrowAuth(cause: unknown): void {
  if (cause instanceof ApiAuthError) throw cause;
}

function isNotFound(cause: unknown): boolean {
  return cause instanceof ApiHttpError && cause.status === 404;
}

const SOURCE_LABELS: Record<string, JobSource> = {
  adzuna: "Adzuna",
  jooble: "Jooble",
  careerjet: "Careerjet",
  jobicy: "Jobicy",
  remotive: "Remotive",
  arbeitnow: "Arbeitnow",
  inpa: "inPA",
  indeed: "Indeed",
  linkedin: "LinkedIn",
};

/** Nome mostrato → id del backend: non sempre basta il minuscolo. */
const SOURCE_IDS: Record<JobSource, string> = {
  Adzuna: "adzuna",
  Jooble: "jooble",
  Careerjet: "careerjet",
  Jobicy: "jobicy",
  Remotive: "remotive",
  Arbeitnow: "arbeitnow",
  inPA: "inpa",
  Indeed: "indeed",
  LinkedIn: "linkedin",
};

function sourceId(source: JobSource): string {
  return SOURCE_IDS[source] ?? source.toLowerCase();
}

function mapBackendSearchFilters(row: Record<string, unknown>): SearchFilters {
  const sourceIds = Array.isArray(row.sources) ? row.sources.map(String) : [];
  const sourceNames = sourceIds
    .map((id) => SOURCE_LABELS[id.toLowerCase()])
    .filter((name): name is JobSource => Boolean(name));
  const workModes = Array.isArray(row.work_modes)
    ? (row.work_modes.filter(
        (item): item is "remote" | "hybrid" | "on-site" =>
          item === "remote" || item === "hybrid" || item === "on-site",
      ) as SearchFilters["workModes"])
    : undefined;
  return {
    query: String(row.keywords ?? ""),
    sources: sourceNames.length > 0 ? sourceNames : ["Remotive", "Jobicy"],
    location: typeof row.location === "string" && row.location.trim() ? row.location : "Tutte",
    remoteOnly: Boolean(row.remote) || (workModes?.length === 1 && workModes[0] === "remote"),
    salaryMin: typeof row.salary_min === "number" ? row.salary_min : undefined,
    salaryCurrency: typeof row.salary_currency === "string" ? row.salary_currency : "EUR",
    seniority: (typeof row.seniority === "string" ? row.seniority : "") as SearchFilters["seniority"],
    jobTypes: Array.isArray(row.job_types)
      ? (row.job_types.map(String) as SearchFilters["jobTypes"])
      : undefined,
    postedWithinDays:
      typeof row.posted_within_days === "number" ? row.posted_within_days : undefined,
    company: typeof row.company === "string" ? row.company : undefined,
    excludeCompanies: Array.isArray(row.exclude_companies)
      ? row.exclude_companies.map(String)
      : undefined,
    excludeKeywords: Array.isArray(row.exclude_keywords)
      ? row.exclude_keywords.map(String)
      : undefined,
    skills: Array.isArray(row.skills) ? row.skills.map(String) : undefined,
    workModes,
  };
}

interface BackendSearchFiltersProposal {
  filters: Record<string, unknown>;
  generated: boolean;
  source: string;
  reason: string;
  generated_at?: string | null;
}

function mapSearchFiltersProposal(row: BackendSearchFiltersProposal): SearchFiltersProposal {
  return {
    filters: mapBackendSearchFilters(row.filters),
    generated: row.generated,
    source: row.source,
    reason: row.reason,
    generatedAt: row.generated_at ?? undefined,
  };
}

function serializeSearchFilters(filters: SearchFilters): Record<string, unknown> {
  return {
    keywords: filters.query.trim() || "developer",
    location: filters.location && filters.location !== "Tutte" ? filters.location : null,
    remote: filters.remoteOnly ? true : null,
    salary_min: filters.salaryMin || null,
    salary_currency: filters.salaryCurrency || "EUR",
    seniority: filters.seniority || null,
    job_types: filters.jobTypes ?? [],
    posted_within_days: filters.postedWithinDays || null,
    sources: filters.sources.map(sourceId),
    company: filters.company?.trim() || null,
    exclude_companies: filters.excludeCompanies ?? [],
    exclude_keywords: filters.excludeKeywords ?? [],
    skills: filters.skills ?? [],
    work_modes: filters.workModes ?? [],
    limit: 25,
  };
}

export const api = {
  uploadAndParseCv,
  extractProfileFromVersion,
  async getProfile(): Promise<ApiResult<Profile>> {
    const data = await request<Profile>("/api/profile");
    return { data, source: "api" };
  },

  async saveProfileLinks(links: Record<string, string>): Promise<ApiResult<boolean>> {
    await request<unknown>("/v1/profiles/me", {
      method: "PUT",
      body: JSON.stringify({ links }),
    });
    return { data: true, source: "api" };
  },

  async getSearchFilters(): Promise<SearchFiltersProposal> {
    const row = await request<BackendSearchFiltersProposal>("/v1/search/filters");
    return mapSearchFiltersProposal(row);
  },

  async saveSearchFilters(filters: SearchFilters): Promise<SearchFiltersProposal> {
    const row = await request<BackendSearchFiltersProposal>("/v1/search/filters", {
      method: "PUT",
      body: JSON.stringify({ filters: serializeSearchFilters(filters) }),
    });
    return mapSearchFiltersProposal(row);
  },

  async regenerateSearchFilters(): Promise<SearchFiltersProposal> {
    const row = await request<BackendSearchFiltersProposal>("/v1/search/filters/regenerate", {
      method: "POST",
    });
    return mapSearchFiltersProposal(row);
  },

  async listJobs(filters: SearchFilters): Promise<ApiResult<Job[]>> {
    const params = new URLSearchParams({ limit: "25" });
    const query = filters.query.trim();
    if (query) params.set("keywords", query);
    if (filters.location && filters.location !== "Tutte") params.set("location", filters.location);
    if (filters.remoteOnly) params.set("remote", "true");
    if (typeof filters.salaryMin === "number" && filters.salaryMin > 0) {
      params.set("salary_min", String(filters.salaryMin));
      params.set("salary_currency", filters.salaryCurrency ?? "EUR");
    }
    if (filters.seniority) params.set("seniority", filters.seniority);
    if (filters.postedWithinDays) params.set("posted_within_days", String(filters.postedWithinDays));
    if (filters.company?.trim()) params.set("company", filters.company.trim());
    filters.jobTypes?.forEach((item) => params.append("job_types", item));
    filters.skills?.forEach((item) => params.append("skills", item));
    filters.excludeCompanies?.forEach((item) => params.append("exclude_companies", item));
    filters.excludeKeywords?.forEach((item) => params.append("exclude_keywords", item));
    filters.workModes?.forEach((item) => params.append("work_modes", item));
    filters.sources.forEach((source) => params.append("sources", sourceId(source)));

    // Le fonti live (Arbeitnow/Remotive) rispondono in alcuni secondi e a
    // volte più lentamente: 20s faceva scattare l'abort sulla pagina Ricerca.
    const result = await request<BackendSearchResultSet>(
      `/api/jobs/search?${params.toString()}`,
      {},
      60000,
    );
    const warnings = result.warnings ?? [];
    // Le fonti senza chiave rispondono "disabled": restano nei filtri come non
    // attive, senza trasformarsi in un avviso a ogni ricerca.
    const inactiveSources = (result.sources ?? [])
      .filter((source) => source.status === "disabled" || source.status === "unavailable")
      .map((source) => SOURCE_LABELS[String(source.source_id ?? "").toLowerCase()])
      .filter((name): name is JobSource => Boolean(name));
    const suggested = result.filterImpact?.keywordSuggestion;
    const filterImpact = result.filterImpact
      ? {
          considered: Number(result.filterImpact.considered ?? 0),
          dropped: Number(result.filterImpact.dropped ?? 0),
          byFilter: result.filterImpact.byFilter ?? {},
          keywordSuggestion:
            suggested?.keyword ?
              { keyword: suggested.keyword, matches: Number(suggested.matches ?? 0) }
            : null,
        }
      : undefined;
    return {
      data: result.listings.map((job) => mapJobOut(job)),
      source: "api",
      notice: warnings.length > 0 ? warnings.join(" ") : undefined,
      inactiveSources: inactiveSources.length > 0 ? inactiveSources : undefined,
      filterImpact,
    };
  },

  async getJob(id: string): Promise<ApiResult<Job | null>> {
    try {
      const row = await request<BackendJobOut>(`/api/jobs/${encodeURIComponent(id)}`);
      return { data: mapJobOut(row), source: "api" };
    } catch (cause) {
      rethrowAuth(cause);
      if (isNotFound(cause)) return { data: null, source: "api" };
      throw cause;
    }
  },

  async getCvPhoto(versionId: string): Promise<string | null> {
    if (cvPhotoCache.has(versionId)) return cvPhotoCache.get(versionId) ?? null;
    try {
      const row = await request<{ photo?: string | null }>(
        `/v1/cv/versions/${encodeURIComponent(versionId)}/photo`,
        {},
        20000,
      );
      const photo = photoDataUrl(row.photo) ?? null;
      cvPhotoCache.set(versionId, photo);
      return photo;
    } catch {
      // La foto è opzionale: un errore non deve rompere l'anteprima del CV.
      cvPhotoCache.set(versionId, null);
      return null;
    }
  },

  async listCvVersions(): Promise<ApiResult<CvVersion[]>> {
    try {
      const rows = await request<BackendCvVersion[]>("/api/cv/versions");
      return { data: rows.map(mapCvVersion), source: "api" };
    } catch (cause) {
      rethrowAuth(cause);
      if (isNotFound(cause)) return { data: [], source: "api" };
      throw cause;
    }
  },

  async getCvChanges(jobId: string): Promise<ApiResult<CvChange[]>> {
    try {
      const rows = await request<BackendCvChange[]>(
        `/api/cv/tailoring/${encodeURIComponent(jobId)}/changes`,
      );
      return { data: rows.map(mapCvChange), source: "api" };
    } catch (cause) {
      rethrowAuth(cause);
      if (isNotFound(cause)) return { data: [], source: "api" };
      throw cause;
    }
  },

  async createTailoring(jobId: string): Promise<ApiResult<CvChange[]>> {
    const rows = await request<BackendCvChange[]>(
      `/api/cv/tailoring/${encodeURIComponent(jobId)}`,
      { method: "POST" },
      180000,
    );
    return { data: rows.map(mapCvChange), source: "api" };
  },

  async acceptTailoring(
    jobId: string,
    accepted: string[],
    note?: string,
  ): Promise<CvVersion> {
    const row = await request<BackendCvVersion>(
      `/api/cv/tailoring/${encodeURIComponent(jobId)}/accept`,
      { method: "POST", body: JSON.stringify({ accepted, note }) },
      30000,
    );
    return mapCvVersion(row);
  },

  async approveCvVersion(versionId: string): Promise<CvVersion> {
    const row = await request<BackendCvVersion>(
      `/v1/cv/versions/${encodeURIComponent(versionId)}/approve`,
      { method: "POST" },
      30000,
    );
    return mapCvVersion(row);
  },

  async downloadCvPdf(
    versionId: string,
    filename = "cv-applyme.pdf",
    template: "modern" | "classic" = "modern",
  ): Promise<void> {
    await downloadPdf(
      `/v1/cv/versions/${encodeURIComponent(versionId)}/render`,
      filename,
      `?template=${template}`,
    );
  },

  async downloadLetterPdf(letterId: string, filename = "lettera-applyme.pdf"): Promise<void> {
    await downloadPdf(`/v1/letters/${encodeURIComponent(letterId)}/render`, filename);
  },

  async getApprovedCvVersion(jobId: string): Promise<CvVersion | null> {
    const result = await api.listCvVersions();
    return (
      result.data.find((version) => version.status === "approved" && version.jobId === jobId) ??
      null
    );
  },

  async generateLetter(jobId: string, cvVersionId: string): Promise<LetterView> {
    const row = await request<BackendLetter>(
      "/v1/letters",
      {
        method: "POST",
        body: JSON.stringify({ job_id: jobId, cv_version_id: cvVersionId, tone: "professionale" }),
      },
      180000,
    );
    return mapLetter(row);
  },

  async saveLetter(letterId: string, content: string): Promise<LetterView> {
    const row = await request<BackendLetter>(`/v1/letters/${encodeURIComponent(letterId)}`, {
      method: "PATCH",
      body: JSON.stringify({ content }),
    });
    return mapLetter(row);
  },

  async approveLetter(letterId: string): Promise<LetterView> {
    const row = await request<BackendLetter>(
      `/v1/letters/${encodeURIComponent(letterId)}/approve`,
      { method: "POST" },
      30000,
    );
    return mapLetter(row);
  },

  async sendApplication(payload: {
    jobId: string;
    cvVersionId: string;
    letterId: string;
    toEmail: string;
    subject?: string;
    note?: string;
    template?: "modern" | "classic";
  }): Promise<{ id: string; status: string }> {
    return request<{ id: string; status: string }>(
      "/v1/applications/send",
      {
        method: "POST",
        body: JSON.stringify({
          job_id: payload.jobId,
          cv_version_id: payload.cvVersionId,
          cover_letter_id: payload.letterId,
          to_email: payload.toEmail,
          subject: payload.subject,
          note: payload.note,
          template: payload.template ?? "modern",
        }),
      },
      120000,
    );
  },

  async getJobContact(jobId: string): Promise<JobContact> {
    // Best-effort: se la pagina dell'annuncio non è leggibile l'utente scrive
    // l'indirizzo a mano, quindi un errore qui non deve bloccare la lettera.
    try {
      return await request<JobContact>(
        `/api/jobs/${encodeURIComponent(jobId)}/contact`,
        {},
        20000,
      );
    } catch (cause) {
      rethrowAuth(cause);
      return {
        emails: [],
        applyUrl: null,
        method: "unknown",
        source: "none",
        sourceUrl: null,
        notice: "Non è stato possibile leggere la pagina: inserisci l'email a mano.",
      };
    }
  },

  async getLetter(jobId: string): Promise<ApiResult<LetterView | null>> {
    try {
      const row = await request<BackendLetter>(`/api/letters/${encodeURIComponent(jobId)}`);
      return { data: mapLetter(row), source: "api" };
    } catch (cause) {
      rethrowAuth(cause);
      if (isNotFound(cause)) return { data: null, source: "api" };
      throw cause;
    }
  },

  async listApplications(): Promise<Application[]> {
    return request<Application[]>("/api/applications");
  },

  /** Chiede la revisione finale. L'email parte solo se SMTP è configurato. */
  async requestReview(
    applicationId: string,
    reviewerEmail?: string,
  ): Promise<{ emailSent: boolean; emailCode: string }> {
    const row = await request<{ email_sent: boolean; email_code: string }>(
      `/v1/applications/${encodeURIComponent(applicationId)}/request-review`,
      {
        method: "POST",
        body: JSON.stringify({ reviewer_email: reviewerEmail ?? null }),
      },
      30000,
    );
    return { emailSent: row.email_sent, emailCode: row.email_code };
  },
};
