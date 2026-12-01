import type {
  CvChange,
  CvContent,
  CvExperience,
  CvVersion,
  CvVersionStatus,
  Job,
  JobSource,
  LetterView,
  WorkMode,
} from "../types";

/**
 * DTO del backend usati da `/api/jobs/search` (`JobOut` in
 * `backend/app/models`). Lo stipendio mostrato è solo quello dichiarato dalla
 * fonte: le stime di mercato non servono nella UI e non vengono mappate.
 */
export interface BackendSalaryFact {
  min?: number | null;
  max?: number | null;
  currency?: string | null;
  period?: string | null;
}

export interface BackendMatch {
  score?: number | null;
  rank?: number | null;
  reasons?: string[] | null;
  breakdown?: unknown;
}

export interface BackendJobOut {
  id: string;
  source_id: string;
  title: string;
  company?: string | null;
  location?: string | null;
  remote?: boolean | null;
  url?: string | null;
  description?: string | null;
  salary?: BackendSalaryFact | null;
  match?: BackendMatch | null;
  posted_at?: string | null;
  first_seen_at?: string | null;
}

export interface BackendSearchResultSet {
  listings: BackendJobOut[];
  warnings?: string[];
  sources?: { source_id?: string; status?: string }[];
  filterImpact?: {
    considered?: number;
    dropped?: number;
    byFilter?: Record<string, number>;
    keywordSuggestion?: { keyword?: string; matches?: number } | null;
  };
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
  manual: "Manuale",
};

function sourceFromId(sourceId: string): JobSource {
  return SOURCE_LABELS[sourceId.toLowerCase()] ?? "Remotive";
}

function workMode(job: BackendJobOut): WorkMode {
  return job.remote ? "remote" : "hybrid";
}

/** Converte un annuncio del backend nel modello di vista della UI. */
export function mapJobOut(job: BackendJobOut): Job {
  const fact = job.salary;
  const salary = fact && (fact.min || fact.max)
    ? {
        min: fact.min ?? fact.max ?? 0,
        max: fact.max ?? fact.min ?? 0,
        currency: fact.currency ?? "EUR",
        period: (fact.period === "month" ? "month" : "year") as "month" | "year",
      }
    : null;

  return {
    id: job.id,
    title: job.title,
    company: job.company ?? "Azienda non indicata",
    location: job.location ?? "Località non indicata",
    workMode: workMode(job),
    source: sourceFromId(job.source_id),
    sourceUrl: job.url ?? "#",
    postedAt: job.posted_at ?? job.first_seen_at ?? new Date().toISOString(),
    matchScore: Math.round(Number(job.match?.score) || 0),
    matchReasons: (job.match?.reasons ?? []).filter(
      (reason): reason is string => typeof reason === "string" && reason.trim().length > 0,
    ),
    salary,
    tags: [],
    // The page parses HTML (Remotive) and plain text through a sanitising
    // renderer, so the raw source string is kept as-is.
    description: (job.description ?? "").trim(),
    requirements: [],
  };
}

/* --- Versioni CV ------------------------------------------------------- */

/**
 * `content` è il documento normalizzato dal PDF Agent (JSON-Resume):
 * `basics`, `summary`, `work`, `education`, `skills`; il tailoring aggiunge
 * `keywords_added` e `tailored_sections`.
 */
export interface BackendCvBasics {
  name?: unknown;
  headline?: unknown;
  email?: unknown;
  phone?: unknown;
  location?: unknown;
  links?: unknown;
  photo?: unknown;
}

export interface BackendCvLanguage {
  language?: unknown;
  level?: unknown;
}

export interface BackendCvSectionEntry {
  title?: unknown;
  lines?: unknown;
}

export interface BackendWorkEntry {
  role?: unknown;
  company?: unknown;
  start?: unknown;
  end?: unknown;
  highlights?: unknown;
}

export interface BackendEducationEntry {
  degree?: unknown;
  institution?: unknown;
  start?: unknown;
  end?: unknown;
}

export interface BackendSkillGroup {
  keywords?: unknown;
}

export interface BackendCvContent {
  basics?: BackendCvBasics | null;
  summary?: unknown;
  work?: unknown;
  education?: unknown;
  skills?: unknown;
  languages?: unknown;
  sections?: unknown;
  tailored_sections?: unknown;
  keywords_added?: unknown;
}

export interface BackendCvTailoredSection {
  heading?: unknown;
  items?: unknown;
}

export interface BackendCvVersion {
  id: string;
  label?: string | null;
  version_no?: number | null;
  versionNo?: number | null;
  parent_version_id?: string | null;
  job_id?: string | null;
  jobTitle?: string | null;
  jobCompany?: string | null;
  created_at?: string | null;
  approved_at?: string | null;
  provenance?: { pages?: unknown; ocr_used?: unknown; warnings?: unknown } | null;
  status?: string | null;
  jobId?: string | null;
  createdAt?: string | null;
  approvedAt?: string | null;
  content?: BackendCvContent | null;
}

export interface BackendCvChange {
  id: string;
  section?: string | null;
  original?: string | null;
  adapted?: string | null;
  reason?: string | null;
  status?: string | null;
}

export interface BackendLetter {
  id?: string | null;
  jobId?: string | null;
  job_id?: string | null;
  cvVersionId?: string | null;
  cv_version_id?: string | null;
  content?: string | null;
  tone?: string | null;
  status?: string | null;
  updatedAt?: string | null;
  created_at?: string | null;
  isMock?: boolean | null;
  is_mock?: boolean | null;
  warnings?: string[] | null;
}

const CV_STATUSES: ReadonlySet<string> = new Set([
  "draft",
  "pending_review",
  "approved",
  "superseded",
  "rejected",
]);

function text(value: unknown): string {
  return typeof value === "string" ? value : "";
}

export function photoDataUrl(value: unknown): string | undefined {
  return typeof value === "string" &&
    value.length <= 200_000 &&
    /^data:image\/(?:jpeg|png|webp);base64,[a-z0-9+/=]+$/i.test(value)
    ? value
    : undefined;
}

function stringList(value: unknown): string[] {
  return Array.isArray(value)
    ? value.filter((item): item is string => typeof item === "string" && item.trim().length > 0)
    : [];
}

function periodLabel(start: unknown, end: unknown): string {
  const normalise = (value: string) =>
    ["present", "presente", "oggi", "current", "in corso"].includes(value.toLowerCase())
      ? "oggi"
      : value;
  const from = normalise(text(start));
  const to = normalise(text(end));
  if (from && to) return `${from}–${to}`;
  return from || to;
}

function unique(values: string[]): string[] {
  return [...new Set(values)];
}

function cvStatus(value: unknown): CvVersionStatus {
  return typeof value === "string" && CV_STATUSES.has(value)
    ? (value as CvVersionStatus)
    : "draft";
}

function mapContent(content: BackendCvContent): CvContent {
  const basics = content.basics ?? {};
  const work = Array.isArray(content.work) ? (content.work as BackendWorkEntry[]) : [];
  const education = Array.isArray(content.education)
    ? (content.education as BackendEducationEntry[])
    : [];
  const skillGroups = Array.isArray(content.skills) ? (content.skills as BackendSkillGroup[]) : [];
  const languageRows = Array.isArray(content.languages)
    ? (content.languages as BackendCvLanguage[])
    : [];
  const sectionRows = Array.isArray(content.sections)
    ? (content.sections as BackendCvSectionEntry[])
    : [];
  const tailoredRows = Array.isArray(content.tailored_sections)
    ? (content.tailored_sections as BackendCvTailoredSection[])
    : [];

  const skills = unique(skillGroups.flatMap((group) => stringList(group.keywords)));
  const added = unique(stringList(content.keywords_added));

  const experience: CvExperience[] = work.map((entry) => ({
    role: text(entry.role) || "Ruolo non indicato",
    company: text(entry.company),
    period: periodLabel(entry.start, entry.end),
    lines: stringList(entry.highlights).map((line) => ({ text: line })),
  }));

  return {
    fullName: text(basics.name) || "CV senza nome",
    headline: text(basics.headline),
    location: text(basics.location),
    email: text(basics.email),
    phone: text(basics.phone),
    links: stringList(basics.links),
    photo: photoDataUrl(basics.photo),
    summary: { text: text(content.summary) },
    experience,
    skills,
    highlightedSkills: added.filter((keyword) => skills.includes(keyword)),
    education: education
      .map((entry) =>
        [text(entry.degree), text(entry.institution), periodLabel(entry.start, entry.end)]
          .filter(Boolean)
          .join(", "),
      )
      .filter(Boolean),
    languages: languageRows
      .map((entry) => ({ language: text(entry.language), level: text(entry.level) }))
      .filter((entry) => entry.language),
    sections: sectionRows
      .map((entry) => ({ title: text(entry.title), lines: stringList(entry.lines) }))
      .filter((entry) => entry.title && entry.lines.length > 0),
    tailoredSections: tailoredRows
      .map((entry) => ({
        title: text(entry.heading),
        lines: Array.isArray(entry.items)
          ? entry.items
              .map((item) =>
                item && typeof item === "object"
                  ? text((item as { text?: unknown }).text)
                  : "",
              )
              .filter(Boolean)
          : [],
      }))
      .filter((entry) => entry.title && entry.lines.length > 0),
    keywordsAdded: added,
  };
}

/** Converte una versione CV del backend nel modello di vista della UI. */
export function mapCvVersion(row: BackendCvVersion): CvVersion {
  const versionNo = Number(row.versionNo ?? row.version_no) || 1;
  const provenance = row.provenance ?? {};
  const pages = Number(provenance.pages);
  return {
    id: row.id,
    label: row.label?.trim() || `Versione ${versionNo}`,
    versionNo,
    status: cvStatus(row.status),
    jobId: row.jobId ?? row.job_id ?? undefined,
    jobTitle: row.jobTitle?.trim() || undefined,
    jobCompany: row.jobCompany?.trim() || undefined,
    createdAt: row.createdAt ?? row.created_at ?? "",
    approvedAt: row.approvedAt ?? row.approved_at ?? undefined,
    parseMeta: provenance
      ? {
          pages: Number.isFinite(pages) && pages > 0 ? pages : undefined,
          ocrUsed: Boolean(provenance.ocr_used),
          warnings: stringList(provenance.warnings),
        }
      : undefined,
    content: mapContent(row.content ?? {}),
  };
}

/** Normalizza una modifica proposta: `original` è spesso vuoto nel compat. */
export function mapCvChange(row: BackendCvChange): CvChange {
  const status =
    row.status === "accepted" || row.status === "rejected" ? row.status : "pending";
  return {
    id: row.id,
    section: row.section?.trim() || "Sezione",
    original: row.original ?? "",
    adapted: row.adapted ?? "",
    reason: row.reason?.trim() || "Modifica proposta dall'agente.",
    status,
  };
}

/** Converte la lettera del backend nel modello di vista della UI. */
export function mapLetter(row: BackendLetter): LetterView {
  const status =
    row.status === "approved" || row.status === "discarded" ? row.status : "draft";
  return {
    id: row.id ?? undefined,
    jobId: row.jobId ?? row.job_id ?? "",
    cvVersionId: row.cvVersionId ?? row.cv_version_id ?? undefined,
    content: row.content ?? "",
    tone: row.tone?.trim() || "professionale",
    status,
    updatedAt: row.updatedAt ?? row.created_at ?? "",
    isMock: Boolean(row.isMock ?? row.is_mock),
    warnings: row.warnings ?? [],
  };
}
