/**
 * Modelli di vista usati dalla UI.
 *
 * Sono volutamente più semplici dei DTO Python in `backend/app/models`: il
 * mapping avviene in `src/lib/backend.ts`, dove `JobOut` + `EstimateValue`
 * diventano un unico `Job` con stipendio verificato o stimato.
 */

export type DataSource = "api";

/** Dati ricevuti dal backend e relativi avvisi. */
export interface SearchFilterImpact {
  /** Annunci restituiti dalle fonti prima dei filtri post-fetch. */
  considered: number;
  /** Annunci scartati dai filtri. */
  dropped: number;
  /** Id criterio → annunci esclusi da quel criterio. */
  byFilter: Record<string, number>;
  /** Parola più ampia da riprovare quando è la frase a non trovare nulla. */
  keywordSuggestion?: { keyword: string; matches: number } | null;
}

export interface ApiResult<T> {
  data: T;
  source: DataSource;
  notice?: string;
  /** Fonti selezionate che non hanno girato: chiave mancante o guasto. */
  inactiveSources?: JobSource[];
  /** Perché una ricerca può tornare vuota: conteggio per filtro. */
  filterImpact?: SearchFilterImpact;
}

export type WorkMode = "on-site" | "hybrid" | "remote";
export type JobSource =
  | "Adzuna"
  | "Jooble"
  | "Careerjet"
  | "Jobicy"
  | "Remotive"
  | "Arbeitnow"
  | "inPA"
  | "LinkedIn"
  | "Indeed"
  /** Annuncio aggiunto dall'utente con un link trovato altrove. */
  | "Manuale";
export type FactKind = "skill" | "experience" | "education" | "language" | "link";
export type FactSource = "cv" | "link" | "manual" | "llm_inferred";

export interface SalaryView {
  min: number;
  max: number;
  currency: string;
  period: "year" | "month";
}

export interface Job {
  id: string;
  title: string;
  company: string;
  location: string;
  workMode: WorkMode;
  source: JobSource;
  sourceUrl: string;
  postedAt: string;
  savedAt?: string;
  matchScore: number;
  matchReasons: string[];
  salary: SalaryView | null;
  tags: string[];
  /** HTML or plain text from the source; rendered by JobDescription. */
  description: string;
  requirements: string[];
}

export interface ProfileLink {
  label: string;
  url: string;
  source: FactSource;
}

export interface ProfileFact {
  id: string;
  kind: FactKind;
  label: string;
  detail?: string;
  source: FactSource;
  confidence?: number;
  /** Gruppo del catalogo CV: "technical" | "soft" | "experience" | ... */
  category?: string;
  isVerified: boolean;
}

export interface ProfilePreferences {
  targetRoles: string[];
  locations: string[];
  remoteOnly: boolean;
  salaryTarget?: number;
}

export interface Profile {
  id: string;
  headline: string;
  summary: string;
  location: string;
  seniority: string;
  yearsExperience: number;
  links: ProfileLink[];
  facts: ProfileFact[];
  preferences: ProfilePreferences;
  updatedAt: string | null;
}

/** Esito dell'estrazione profilo da una versione CV (run A2A2U). */
export interface ProfileExtraction {
  headline: string | null;
  summary: string | null;
  facts: ProfileFact[];
  warnings: string[];
  isMock: boolean;
}

export interface CvLine {
  text: string;
  highlighted?: boolean;
}

export interface CvExperience {
  role: string;
  company: string;
  period: string;
  lines: CvLine[];
}

export interface CvLanguage {
  language: string;
  level: string;
}

export interface CvSection {
  title: string;
  lines: string[];
}

export interface CvContent {
  fullName: string;
  headline: string;
  location: string;
  email: string;
  phone: string;
  links: string[];
  /** JPEG data URL extracted from the first page, when a face is found. */
  photo?: string;
  summary: CvLine;
  experience: CvExperience[];
  skills: string[];
  highlightedSkills: string[];
  education: string[];
  languages: CvLanguage[];
  sections: CvSection[];
  /** Blocchi prodotti dall'adattamento per un annuncio. */
  tailoredSections?: CvSection[];
  keywordsAdded?: string[];
}

export type CvVersionStatus =
  | "draft"
  | "pending_review"
  | "approved"
  | "superseded"
  | "rejected";

export interface CvVersion {
  id: string;
  label: string;
  versionNo: number;
  status: CvVersionStatus;
  jobId?: string;
  /** Annuncio da cui è nata la versione, quando esiste. */
  jobTitle?: string;
  jobCompany?: string;
  createdAt: string;
  approvedAt?: string;
  parseMeta?: { pages?: number; ocrUsed?: boolean; warnings: string[] };
  content: CvContent;
}

export interface CvChange {
  id: string;
  section: string;
  original: string;
  adapted: string;
  reason: string;
  status: "pending" | "accepted" | "rejected";
}

export type ApplicationStatus =
  | "draft"
  | "ready"
  | "submitted_manually"
  | "interviewing"
  | "rejected"
  | "offer"
  | "withdrawn"
  | "archived";

export interface ApplicationEvent {
  at: string;
  label: string;
  actor: "user" | "agent" | "system";
}

export type ReviewStatus = "not_requested" | "requested" | "reviewed";

export interface Application {
  id: string;
  jobId: string;
  company: string;
  role: string;
  status: ApplicationStatus;
  updatedAt: string;
  nextAction: string;
  reviewStatus: ReviewStatus;
  reviewRequestedAt: string | null;
  reviewerEmail: string | null;
  events: ApplicationEvent[];
}

export interface JobContactEmail {
  address: string;
  /** true se il dominio dell'email coincide con quello dell'annuncio. */
  domainMatches: boolean | null;
}

export interface JobContact {
  emails: JobContactEmail[];
  applyUrl: string | null;
  method: "email" | "form" | "unknown";
  source: "mailto" | "text" | "ats-link" | "none";
  sourceUrl: string | null;
  notice: string;
}

export interface LetterView {
  id?: string;
  jobId: string;
  cvVersionId?: string;
  content: string;
  tone: string;
  status: "draft" | "approved" | "discarded";
  updatedAt: string;
  isMock: boolean;
  warnings?: string[];
}

export type SeniorityFilter = "" | "internship" | "junior" | "mid" | "senior" | "lead";
export type JobTypeFilter =
  | "full-time"
  | "part-time"
  | "contract"
  | "internship"
  | "temporary";

export interface SearchFilters {
  query: string;
  sources: JobSource[];
  location: string;
  remoteOnly: boolean;
  salaryMin?: number;
  salaryCurrency?: string;
  seniority?: SeniorityFilter;
  jobTypes?: JobTypeFilter[];
  postedWithinDays?: number;
  company?: string;
  excludeCompanies?: string[];
  excludeKeywords?: string[];
  skills?: string[];
  workModes?: WorkMode[];
}

export interface SearchFiltersProposal {
  filters: SearchFilters;
  generated: boolean;
  source: string;
  reason: string;
  generatedAt?: string;
}

export interface SourceOption {
  id: string;
  name: JobSource;
  description: string;
  note: string;
  enabled: boolean;
}

export interface SavedFilter {
  id: string;
  label: string;
  filters: SearchFilters;
}
