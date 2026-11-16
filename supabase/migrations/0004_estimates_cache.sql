-- 0004 · Estimate cache (derived values, never verified facts)
--
-- Kept in its own table so an estimated salary can never be read as a value
-- stated by the listing. Every row carries provenance, confidence and expiry,
-- plus explicit invalidation fields.

create table if not exists public.job_estimates (
  id uuid primary key default gen_random_uuid(),
  cache_key text not null check (length(cache_key) between 8 and 400),
  attribute text not null check (attribute in ('salary', 'benefits', 'company_size', 'remote_policy')),
  job_id uuid references public.jobs (id) on delete set null,
  company text,
  role_title text,
  location text,
  value_min numeric(12, 2),
  value_max numeric(12, 2),
  value_point numeric(12, 2),
  currency text,
  period text check (period is null or period in ('year', 'month', 'day', 'hour')),
  provenance text not null,
  source_url text,
  confidence numeric(3, 2) not null default 0.5
    check (confidence >= 0 and confidence <= 1),
  method text not null,
  sample_size integer not null default 0 check (sample_size >= 0),
  collected_at timestamptz not null default now(),
  expires_at timestamptz not null,
  invalidated_at timestamptz,
  invalidated_reason text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint job_estimates_cache_key_key unique (cache_key),
  constraint job_estimates_expiry check (expires_at > collected_at),
  constraint job_estimates_range check (
    value_min is null or value_max is null or value_max >= value_min
  )
);

create index if not exists job_estimates_job_id_idx on public.job_estimates (job_id);
create index if not exists job_estimates_attribute_expiry_idx
  on public.job_estimates (attribute, expires_at);
create index if not exists job_estimates_company_role_idx
  on public.job_estimates (lower(company), lower(role_title));
-- Only usable (not invalidated) rows matter for reads.
create index if not exists job_estimates_live_idx
  on public.job_estimates (expires_at) where invalidated_at is null;

drop trigger if exists job_estimates_set_updated_at on public.job_estimates;
create trigger job_estimates_set_updated_at
  before update on public.job_estimates
  for each row execute function private.set_updated_at();

alter table public.job_estimates enable row level security;

drop policy if exists job_estimates_read_all on public.job_estimates;
create policy job_estimates_read_all on public.job_estimates
  for select to authenticated using (true);
