-- 0005 · Transparent matches and saved listings

create table if not exists public.matches (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  job_id uuid not null references public.jobs (id) on delete cascade,
  search_id uuid references public.searches (id) on delete set null,
  score numeric(5, 2) not null check (score >= 0 and score <= 100),
  rank integer check (rank is null or rank > 0),
  explanation text,
  breakdown jsonb not null default '{}'::jsonb,
  computed_at timestamptz not null default now(),
  constraint matches_user_job_key unique (user_id, job_id)
);

create index if not exists matches_user_score_idx
  on public.matches (user_id, score desc);
create index if not exists matches_job_id_idx on public.matches (job_id);
create index if not exists matches_search_id_idx on public.matches (search_id);

create table if not exists public.saved_jobs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  job_id uuid not null references public.jobs (id) on delete cascade,
  note text,
  saved_at timestamptz not null default now(),
  constraint saved_jobs_user_job_key unique (user_id, job_id)
);

create index if not exists saved_jobs_user_saved_idx
  on public.saved_jobs (user_id, saved_at desc);
create index if not exists saved_jobs_job_id_idx on public.saved_jobs (job_id);

alter table public.matches enable row level security;
alter table public.saved_jobs enable row level security;

drop policy if exists matches_owner_all on public.matches;
create policy matches_owner_all on public.matches
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists saved_jobs_owner_all on public.saved_jobs;
create policy saved_jobs_owner_all on public.saved_jobs
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);
