-- 0006 · CV documents, immutable versions, tailoring proposals and cover letters

create table if not exists public.cv_documents (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  title text not null check (length(title) between 1 and 200),
  storage_path text not null,
  mime_type text not null default 'application/pdf' check (mime_type = 'application/pdf'),
  byte_size integer not null check (byte_size > 0 and byte_size <= 8388608),
  sha256 text not null check (length(sha256) between 32 and 64),
  original_filename text not null,
  status text not null default 'active' check (status in ('active', 'deleted')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint cv_documents_storage_path_key unique (storage_path),
  constraint cv_documents_user_sha_key unique (user_id, sha256)
);

create index if not exists cv_documents_user_created_idx
  on public.cv_documents (user_id, created_at desc);

drop trigger if exists cv_documents_set_updated_at on public.cv_documents;
create trigger cv_documents_set_updated_at
  before update on public.cv_documents
  for each row execute function private.set_updated_at();

create table if not exists public.cv_versions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  document_id uuid not null references public.cv_documents (id) on delete cascade,
  parent_version_id uuid references public.cv_versions (id) on delete set null,
  version_no integer not null check (version_no >= 1),
  content jsonb not null default '{}'::jsonb,
  storage_path text,
  status text not null default 'draft'
    check (status in ('draft', 'pending_review', 'approved', 'rejected', 'superseded')),
  change_summary text,
  job_id uuid references public.jobs (id) on delete set null,
  provenance jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  approved_at timestamptz,
  constraint cv_versions_document_version_key unique (document_id, version_no)
);

create index if not exists cv_versions_user_status_idx
  on public.cv_versions (user_id, status);
create index if not exists cv_versions_document_id_idx
  on public.cv_versions (document_id);
create index if not exists cv_versions_parent_id_idx
  on public.cv_versions (parent_version_id);
create index if not exists cv_versions_job_id_idx on public.cv_versions (job_id);

drop trigger if exists cv_versions_protect_approved on public.cv_versions;
create trigger cv_versions_protect_approved
  before update on public.cv_versions
  for each row execute function private.protect_approved_cv_version();

create table if not exists public.cv_tailorings (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  job_id uuid not null references public.jobs (id) on delete cascade,
  base_version_id uuid not null references public.cv_versions (id) on delete cascade,
  run_id uuid,
  status text not null default 'proposed'
    check (status in ('proposed', 'accepted', 'rejected', 'failed')),
  proposal jsonb not null default '{}'::jsonb,
  warnings jsonb not null default '[]'::jsonb,
  produced_version_id uuid references public.cv_versions (id) on delete set null,
  created_at timestamptz not null default now(),
  decided_at timestamptz,
  constraint cv_tailorings_accepted_has_version
    check (status <> 'accepted' or produced_version_id is not null)
);

create index if not exists cv_tailorings_user_job_idx
  on public.cv_tailorings (user_id, job_id);
create index if not exists cv_tailorings_base_version_id_idx
  on public.cv_tailorings (base_version_id);
create index if not exists cv_tailorings_produced_version_id_idx
  on public.cv_tailorings (produced_version_id);

create table if not exists public.cover_letters (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  job_id uuid not null references public.jobs (id) on delete cascade,
  cv_version_id uuid not null references public.cv_versions (id) on delete cascade,
  content text not null default '',
  tone text not null default 'professionale',
  status text not null default 'draft' check (status in ('draft', 'approved', 'discarded')),
  provider text,
  is_mock boolean not null default false,
  warnings jsonb not null default '[]'::jsonb,
  provenance jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  approved_at timestamptz
);

create index if not exists cover_letters_user_job_idx
  on public.cover_letters (user_id, job_id, created_at desc);
create index if not exists cover_letters_cv_version_id_idx
  on public.cover_letters (cv_version_id);

-- A letter may only be *filled* when its CV version is approved. The empty
-- draft row created before the agent runs is allowed, so a failed generation
-- leaves an auditable, empty record instead of a broken one.
create or replace function private.require_approved_cv_version()
returns trigger
language plpgsql
set search_path = ''
as $$
declare
  version_status text;
begin
  select status into version_status
  from public.cv_versions
  where id = new.cv_version_id and user_id = new.user_id;

  if version_status is null then
    raise exception 'cv_version % not found for this user', new.cv_version_id
      using errcode = '23503';
  end if;
  if version_status <> 'approved' then
    raise exception 'a cover letter requires an approved CV version'
      using errcode = '23514';
  end if;
  return new;
end;
$$;

revoke execute on function private.require_approved_cv_version() from public;
revoke execute on function private.require_approved_cv_version() from anon, authenticated;

drop trigger if exists cover_letters_require_approved_cv on public.cover_letters;
create trigger cover_letters_require_approved_cv
  before insert or update of content on public.cover_letters
  for each row
  when (new.content is not null and new.content <> '')
  execute function private.require_approved_cv_version();

alter table public.cv_documents enable row level security;
alter table public.cv_versions enable row level security;
alter table public.cv_tailorings enable row level security;
alter table public.cover_letters enable row level security;

drop policy if exists cv_documents_owner_all on public.cv_documents;
create policy cv_documents_owner_all on public.cv_documents
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists cv_versions_owner_all on public.cv_versions;
create policy cv_versions_owner_all on public.cv_versions
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists cv_tailorings_owner_all on public.cv_tailorings;
create policy cv_tailorings_owner_all on public.cv_tailorings
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists cover_letters_owner_all on public.cover_letters;
create policy cover_letters_owner_all on public.cover_letters
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);
