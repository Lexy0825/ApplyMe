export type CompanyStatus = "pending" | "verified" | "rejected" | "suspended";
export type JobStatus = "draft" | "analyzed" | "matching" | "matched" | "archived";
export type RunStatus = "queued" | "running" | "completed" | "failed";
export type WorkMode = "on-site" | "hybrid" | "remote";

export interface AuthUser {
  id: string;
  email: string;
  fullName?: string;
}

export interface AuthSession {
  accessToken: string;
  refreshToken: string;
  expiresAt: number;
  user: AuthUser;
}

export interface CompanyAccount {
  id: string;
  company_name: string;
  legal_name?: string | null;
  vat_number?: string | null;
  website?: string | null;
  work_email: string;
  contact_name: string;
  status: CompanyStatus;
  status_reason?: string | null;
  created_at?: string | null;
  verified_at?: string | null;
  role: string;
}

export interface OnboardingResult {
  account: CompanyAccount;
  admin_notification: "sent" | "queued" | "failed" | "not_configured";
  message: string;
}

export interface JobRequirements {
  role_families: string[];
  must_have_skills: string[];
  nice_to_have_skills: string[];
  languages: string[];
  locations: string[];
  work_modes: WorkMode[];
  seniority_min: number;
  seniority_max: number;
  min_years: number;
  remote_ok: boolean;
  query: string;
}

export interface JobDraft {
  id: string;
  title: string;
  description: string;
  status: JobStatus;
  requirements: JobRequirements;
  analysis: {
    source?: string;
    warnings?: string[];
    skills?: string[];
    role_families?: string[];
  };
  created_at?: string | null;
  updated_at?: string | null;
}

export interface MatchRun {
  id: string;
  job_id: string;
  status: RunStatus;
  stage_counts: Record<string, number>;
  prefilter_count: number;
  scored_count: number;
  error?: string | null;
  requirements_hash: string;
  created_at?: string | null;
  completed_at?: string | null;
}

export interface ScoreComponent {
  key: string;
  weight: number;
  score: number;
  detail?: string;
}

export interface MatchCandidate {
  id: string;
  run_id: string;
  candidate_ref: string;
  score: number;
  rank: number;
  explanation: string;
  breakdown: {
    version?: string;
    components?: ScoreComponent[];
    matched_skills?: string[];
    missing_skills?: string[];
    notes?: string[];
  };
  is_demo: boolean;
}

export interface ContactRequest {
  id: string;
  match_candidate_id: string;
  status: string;
  message: string;
  created_at?: string | null;
}

export interface AdminCompany extends CompanyAccount {
  owner_user_id: string;
  jobs_count: number;
}

export interface CaptchaChallenge {
  token: string;
  question: string;
  expires_at: string;
}

export interface SignupPending {
  status: "pending_confirmation";
  email: string;
  pending_token: string;
  email_sent: boolean;
  message: string;
}
