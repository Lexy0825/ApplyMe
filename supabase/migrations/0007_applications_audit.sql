-- 0007 · Application tracking with an append-only history, plus a minimal audit log

create table if not exists public.applications (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  job_id uuid not null references public.jobs (id) on delete cascade,
  status text not null default 'draft'
    check (status in (
      'draft', 'ready', 'submitted_manually', 'interviewing',
      'rejected', 'offer', 'withdrawn', 'archived'
    )),
  cv_version_id uuid references public.cv_versions (id) on delete set null,
  cover_letter_id uuid references public.cover_letters (id) on delete set null,
  notes text,
  applied_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint applications_user_job_key unique (user_id, job_id)
);

create index if not exists applications_user_status_idx
  on public.applications (user_id, status, created_at desc);
create index if not exists applications_job_id_idx on public.applications (job_id);
create index if not exists applications_cv_version_id_idx
  on public.applications (cv_version_id);
create index if not exists applications_cover_letter_id_idx
  on public.applications (cover_letter_id);

drop trigger if exists applications_set_updated_at on public.applications;
create trigger applications_set_updated_at
  before update on public.applications
  for each row execute function private.set_updated_at();

create table if not exists public.application_events (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  application_id uuid not null references public.applications (id) on delete cascade,
  event_type text not null,
  from_status text,
  to_status text,
  note text,
  occurred_at timestamptz not null default now(),
  created_at timestamptz not null default now()
);

create index if not exists application_events_application_idx
  on public.application_events (application_id, occurred_at);
create index if not exists application_events_user_idx
  on public.application_events (user_id, occurred_at desc);

create table if not exists public.audit_log (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  actor text not null check (actor in ('user', 'system', 'agent')),
  action text not null,
  entity_type text not null,
  entity_id text,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists audit_log_user_created_idx
  on public.audit_log (user_id, created_at desc);
create index if not exists audit_log_entity_idx
  on public.audit_log (entity_type, entity_id);

alter table public.applications enable row level security;
alter table public.application_events enable row level security;
alter table public.audit_log enable row level security;

drop policy if exists applications_owner_all on public.applications;
create policy applications_owner_all on public.applications
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists application_events_owner_all on public.application_events;
create policy application_events_owner_all on public.application_events
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists audit_log_owner_select on public.audit_log;
create policy audit_log_owner_select on public.audit_log
  for select to authenticated
  using ((select auth.uid()) = user_id);
