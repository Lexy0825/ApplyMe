-- 0003 · Sources, saved searches, shared job catalogue and immutable snapshots
--
-- The job catalogue is shared reference data: authenticated users may read it,
-- only the service role writes it (service_role bypasses RLS).

create table if not exists public.sources (
  id text primary key check (id ~ '^[a-z0-9_-]{2,40}$'),
  display_name text not null,
  kind text not null check (kind in ('public_api', 'fixture_only')),
  requires_auth boolean not null default false,
  is_enabled_default boolean not null default true,
  terms_url text,
  notes text,
  created_at timestamptz not null default now()
);

create table if not exists public.user_sources (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  source_id text not null references public.sources (id) on delete cascade,
  enabled boolean not null default true,
  config jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint user_sources_user_source_key unique (user_id, source_id)
);

create index if not exists user_sources_user_id_idx on public.user_sources (user_id);
create index if not exists user_sources_source_id_idx on public.user_sources (source_id);

drop trigger if exists user_sources_set_updated_at on public.user_sources;
create trigger user_sources_set_updated_at
  before update on public.user_sources
  for each row execute function private.set_updated_at();

create table if not exists public.searches (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  name text,
  keywords text not null check (length(keywords) between 1 and 200),
  location text,
  remote boolean,
  filters jsonb not null default '{}'::jsonb,
  sources text[] not null default '{}'::text[],
  last_run_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists searches_user_created_idx
  on public.searches (user_id, created_at desc);

drop trigger if exists searches_set_updated_at on public.searches;
create trigger searches_set_updated_at
  before update on public.searches
  for each row execute function private.set_updated_at();

create table if not exists public.jobs (
  id uuid primary key default gen_random_uuid(),
  source_id text not null references public.sources (id),
  external_id text,
  dedup_key text not null,
  title text not null,
  company text,
  location text,
  remote boolean,
  url text,
  description text,
  salary_min numeric(12, 2),
  salary_max numeric(12, 2),
  salary_currency text,
  salary_period text check (salary_period is null or salary_period in ('year', 'month', 'day', 'hour')),
  -- True only when the values above came from the estimate cache. Estimates
  -- normally live in job_estimates; this flag exists so a cached range can
  -- never be mistaken for a value stated by the listing.
  salary_is_estimate boolean not null default false,
  posted_at timestamptz,
  first_seen_at timestamptz not null default now(),
  last_seen_at timestamptz not null default now(),
  is_active boolean not null default true,
  raw jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint jobs_dedup_key_key unique (dedup_key),
  constraint jobs_salary_range check (
    salary_min is null or salary_max is null or salary_max >= salary_min
  )
);

-- Hot paths: latest per source, newest first, company filter, active only.
create index if not exists jobs_source_last_seen_idx
  on public.jobs (source_id, last_seen_at desc);
create index if not exists jobs_posted_at_idx
  on public.jobs (posted_at desc nulls last);
create index if not exists jobs_company_idx on public.jobs (lower(company));
create index if not exists jobs_active_idx on public.jobs (is_active) where is_active;
-- Trigram-less title search fallback: a lower(title) index keeps ILIKE on prefix cheap.
create index if not exists jobs_title_lower_idx on public.jobs (lower(title));

drop trigger if exists jobs_set_updated_at on public.jobs;
create trigger jobs_set_updated_at
  before update on public.jobs
  for each row execute function private.set_updated_at();

create table if not exists public.job_snapshots (
  id uuid primary key default gen_random_uuid(),
  job_id uuid not null references public.jobs (id) on delete cascade,
  content_hash text,
  payload jsonb not null default '{}'::jsonb,
  source_http_status integer,
  fetched_at timestamptz not null default now()
);

create index if not exists job_snapshots_job_fetched_idx
  on public.job_snapshots (job_id, fetched_at desc);
create index if not exists job_snapshots_content_hash_idx
  on public.job_snapshots (content_hash);

alter table public.sources enable row level security;
alter table public.user_sources enable row level security;
alter table public.searches enable row level security;
alter table public.jobs enable row level security;
alter table public.job_snapshots enable row level security;

drop policy if exists sources_read_all on public.sources;
create policy sources_read_all on public.sources
  for select to authenticated using (true);

drop policy if exists user_sources_owner_all on public.user_sources;
create policy user_sources_owner_all on public.user_sources
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists searches_owner_all on public.searches;
create policy searches_owner_all on public.searches
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- Catalogue writes: no policy for authenticated, so only the service role writes.
drop policy if exists jobs_read_all on public.jobs;
create policy jobs_read_all on public.jobs
  for select to authenticated using (true);

drop policy if exists job_snapshots_read_all on public.job_snapshots;
create policy job_snapshots_read_all on public.job_snapshots
  for select to authenticated using (true);
