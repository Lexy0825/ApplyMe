-- ApplyMe for Business · 0003
-- Job drafts, match runs, ranked snapshots and contact requests.
-- All writes go through the business API (service role); authenticated users
-- can only read rows belonging to a company they are a member of.

create table if not exists public.business_job_drafts (
  id uuid primary key default gen_random_uuid(),
  business_id uuid not null references public.business_accounts (id) on delete cascade,
  created_by uuid not null references auth.users (id) on delete cascade,
  title text not null check (length(title) between 3 and 200),
  description text not null check (length(description) between 20 and 20000),
  requirements jsonb not null default '{}'::jsonb,
  status text not null default 'draft'
    check (status in ('draft', 'analyzed', 'matching', 'matched', 'archived')),
  analysis jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists business_job_drafts_business_created_idx
  on public.business_job_drafts (business_id, created_at desc);
create index if not exists business_job_drafts_status_idx
  on public.business_job_drafts (status);

drop trigger if exists business_job_drafts_set_updated_at on public.business_job_drafts;
create trigger business_job_drafts_set_updated_at
  before update on public.business_job_drafts
  for each row execute function private.set_updated_at();

create table if not exists public.business_match_runs (
  id uuid primary key default gen_random_uuid(),
  business_id uuid not null references public.business_accounts (id) on delete cascade,
  job_id uuid not null references public.business_job_drafts (id) on delete cascade,
  status text not null default 'queued'
    check (status in ('queued', 'running', 'completed', 'failed')),
  requirements_hash text not null,
  idempotency_key text not null check (length(idempotency_key) between 8 and 200),
  stage_counts jsonb not null default '{}'::jsonb,
  prefilter_count integer not null default 0 check (prefilter_count >= 0),
  scored_count integer not null default 0 check (scored_count >= 0),
  error text,
  duration_ms integer check (duration_ms is null or duration_ms >= 0),
  created_at timestamptz not null default now(),
  started_at timestamptz,
  completed_at timestamptz,
  constraint business_match_runs_idempotency_key
    unique (business_id, idempotency_key)
);

create index if not exists business_match_runs_business_created_idx
  on public.business_match_runs (business_id, created_at desc);
create index if not exists business_match_runs_job_idx
  on public.business_match_runs (job_id, created_at desc);
create index if not exists business_match_runs_status_idx
  on public.business_match_runs (status);

create table if not exists public.business_match_candidates (
  id uuid primary key default gen_random_uuid(),
  run_id uuid not null references public.business_match_runs (id) on delete cascade,
  business_id uuid not null references public.business_accounts (id) on delete cascade,
  candidate_id uuid not null references public.candidate_search_profiles (id) on delete cascade,
  candidate_ref text not null,
  score numeric(5, 2) not null check (score >= 0 and score <= 100),
  rank integer not null check (rank > 0),
  explanation text not null default '',
  breakdown jsonb not null default '{}'::jsonb,
  is_demo boolean not null default false,
  created_at timestamptz not null default now(),
  constraint business_match_candidates_run_candidate_key unique (run_id, candidate_id),
  constraint business_match_candidates_run_rank_key unique (run_id, rank)
);

create index if not exists business_match_candidates_business_run_idx
  on public.business_match_candidates (business_id, run_id, rank);
create index if not exists business_match_candidates_candidate_idx
  on public.business_match_candidates (candidate_id);

create table if not exists public.business_contact_requests (
  id uuid primary key default gen_random_uuid(),
  business_id uuid not null references public.business_accounts (id) on delete cascade,
  run_id uuid not null references public.business_match_runs (id) on delete cascade,
  match_candidate_id uuid not null references public.business_match_candidates (id) on delete cascade,
  candidate_id uuid not null references public.candidate_search_profiles (id) on delete cascade,
  message text not null check (length(message) between 20 and 4000),
  status text not null default 'pending'
    check (status in ('pending', 'candidate_interested', 'declined', 'contact_shared')),
  created_at timestamptz not null default now(),
  responded_at timestamptz,
  constraint business_contact_requests_match_key unique (match_candidate_id)
);

create index if not exists business_contact_requests_business_created_idx
  on public.business_contact_requests (business_id, created_at desc);
create index if not exists business_contact_requests_candidate_idx
  on public.business_contact_requests (candidate_id, status);

alter table public.business_job_drafts enable row level security;
alter table public.business_match_runs enable row level security;
alter table public.business_match_candidates enable row level security;
alter table public.business_contact_requests enable row level security;

drop policy if exists business_job_drafts_member_select on public.business_job_drafts;
create policy business_job_drafts_member_select on public.business_job_drafts
  for select to authenticated
  using (public.is_business_member(business_id));

drop policy if exists business_match_runs_member_select on public.business_match_runs;
create policy business_match_runs_member_select on public.business_match_runs
  for select to authenticated
  using (public.is_business_member(business_id));

drop policy if exists business_match_candidates_member_select
  on public.business_match_candidates;
create policy business_match_candidates_member_select
  on public.business_match_candidates
  for select to authenticated
  using (public.is_business_member(business_id));

drop policy if exists business_contact_requests_member_select
  on public.business_contact_requests;
create policy business_contact_requests_member_select
  on public.business_contact_requests
  for select to authenticated
  using (public.is_business_member(business_id));
