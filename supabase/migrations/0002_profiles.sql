-- 0002 · Profiles and profile facts (user-owned data, RLS enforced)

create table if not exists public.profiles (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  headline text,
  summary text,
  location text,
  seniority text,
  years_experience numeric(4, 1),
  links jsonb not null default '{}'::jsonb,
  preferences jsonb not null default '{}'::jsonb,
  consent_store_cv boolean not null default false,
  consent_contact boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint profiles_user_id_key unique (user_id),
  constraint profiles_years_experience_range
    check (years_experience is null or (years_experience >= 0 and years_experience <= 70))
);

drop trigger if exists profiles_set_updated_at on public.profiles;
create trigger profiles_set_updated_at
  before update on public.profiles
  for each row execute function private.set_updated_at();

create table if not exists public.profile_facts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  profile_id uuid references public.profiles (id) on delete cascade,
  kind text not null check (kind in ('skill', 'experience', 'education', 'language', 'certification', 'link')),
  label text not null check (length(label) between 1 and 200),
  detail text,
  source text not null check (source in ('cv', 'link', 'manual', 'llm_inferred')),
  confidence numeric(3, 2) check (confidence is null or (confidence >= 0 and confidence <= 1)),
  provenance jsonb not null default '{}'::jsonb,
  is_verified boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- One label per kind per profile, case-insensitive: blocks duplicate facts.
create unique index if not exists profile_facts_profile_kind_label_key
  on public.profile_facts (profile_id, kind, lower(label));
create index if not exists profile_facts_user_id_idx on public.profile_facts (user_id);
create index if not exists profile_facts_profile_id_idx on public.profile_facts (profile_id);
create index if not exists profile_facts_user_kind_idx on public.profile_facts (user_id, kind);

drop trigger if exists profile_facts_set_updated_at on public.profile_facts;
create trigger profile_facts_set_updated_at
  before update on public.profile_facts
  for each row execute function private.set_updated_at();

alter table public.profiles enable row level security;
alter table public.profile_facts enable row level security;

drop policy if exists profiles_owner_all on public.profiles;
create policy profiles_owner_all on public.profiles
  for all
  to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists profile_facts_owner_all on public.profile_facts;
create policy profile_facts_owner_all on public.profile_facts
  for all
  to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);
