-- ApplyMe for Business · 0002
-- Consensual candidate projection and the indexed pre-filter RPC.
-- This table is derived data, not a copy of the CV: only opted-in candidates
-- with recruiter_visible = true can enter a business match.

create extension if not exists pg_trgm with schema extensions;
create extension if not exists vector with schema extensions;

-- A generated column requires an immutable expression, but the text -> regconfig
-- cast is stable (it resolves the configuration at run time). Wrapping the
-- conversion in an immutable function is the documented way to keep the
-- generated tsvector: without it Postgres rejects the table with 42P17.
create or replace function public.applyme_simple_tsv(value text)
returns tsvector
language sql
immutable
parallel safe
as $$
  select to_tsvector('simple'::regconfig, coalesce(value, ''));
$$;

create table if not exists public.candidate_search_profiles (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users (id) on delete cascade,
  is_demo boolean not null default false,
  headline text check (headline is null or length(headline) <= 200),
  role_families text[] not null default '{}',
  skills text[] not null default '{}',
  languages text[] not null default '{}',
  locations text[] not null default '{}',
  work_modes text[] not null default '{}',
  seniority_band smallint not null default 3 check (seniority_band between 1 and 5),
  years_experience numeric(4, 1) not null default 0
    check (years_experience >= 0 and years_experience <= 60),
  available_from text,
  last_active_at timestamptz,
  embedding extensions.vector(384),
  recruiter_visible boolean not null default false,
  search_tsv tsvector generated always as (
    public.applyme_simple_tsv(
      coalesce(headline, '') || ' ' ||
      coalesce(array_to_string(role_families, ' '), '') || ' ' ||
      coalesce(array_to_string(skills, ' '), '') || ' ' ||
      coalesce(array_to_string(languages, ' '), '') || ' ' ||
      coalesce(array_to_string(locations, ' '), '')
    )
  ) stored,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint candidate_search_profiles_demo_owner check (
    (is_demo and user_id is null) or (not is_demo and user_id is not null)
  ),
  constraint candidate_search_profiles_user_key unique (user_id),
  constraint candidate_search_profiles_work_modes check (
    work_modes <@ array['on-site', 'hybrid', 'remote']::text[]
  )
);

create index if not exists candidate_search_profiles_visible_roles_idx
  on public.candidate_search_profiles using gin (role_families)
  where recruiter_visible;
create index if not exists candidate_search_profiles_visible_skills_idx
  on public.candidate_search_profiles using gin (skills)
  where recruiter_visible;
create index if not exists candidate_search_profiles_visible_languages_idx
  on public.candidate_search_profiles using gin (languages)
  where recruiter_visible;
create index if not exists candidate_search_profiles_visible_locations_idx
  on public.candidate_search_profiles using gin (locations)
  where recruiter_visible;
create index if not exists candidate_search_profiles_visible_modes_idx
  on public.candidate_search_profiles using gin (work_modes)
  where recruiter_visible;
create index if not exists candidate_search_profiles_visible_seniority_idx
  on public.candidate_search_profiles (seniority_band, years_experience)
  where recruiter_visible;
create index if not exists candidate_search_profiles_visible_active_idx
  on public.candidate_search_profiles (last_active_at desc)
  where recruiter_visible;
create index if not exists candidate_search_profiles_search_tsv_idx
  on public.candidate_search_profiles using gin (search_tsv)
  where recruiter_visible;
create index if not exists candidate_search_profiles_embedding_idx
  on public.candidate_search_profiles
  using hnsw (embedding extensions.vector_cosine_ops)
  where recruiter_visible and embedding is not null;

drop trigger if exists candidate_search_profiles_set_updated_at
  on public.candidate_search_profiles;
create trigger candidate_search_profiles_set_updated_at
  before update on public.candidate_search_profiles
  for each row execute function private.set_updated_at();

alter table public.candidate_search_profiles enable row level security;

drop policy if exists candidate_search_profiles_owner_all
  on public.candidate_search_profiles;
create policy candidate_search_profiles_owner_all on public.candidate_search_profiles
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- No business policy exists. The service role performs the pre-filter after
-- the API has verified the company; candidates keep ownership of their row.

create or replace function public.business_prefilter_candidates(
  p_roles text[] default '{}',
  p_skills text[] default '{}',
  p_languages text[] default '{}',
  p_locations text[] default '{}',
  p_work_modes text[] default '{}',
  p_seniority_min integer default 1,
  p_seniority_max integer default 5,
  p_min_years numeric default 0,
  p_remote_ok boolean default true,
  p_query text default '',
  p_embedding double precision[] default null,
  p_limit integer default 400
)
returns table (
  id uuid,
  headline text,
  role_families text[],
  skills text[],
  languages text[],
  locations text[],
  work_modes text[],
  seniority_band smallint,
  years_experience numeric,
  available_from text,
  last_active_at timestamptz,
  is_demo boolean
)
language sql
stable
security definer
set search_path = public, extensions
as $$
  select
    c.id,
    c.headline,
    c.role_families,
    c.skills,
    c.languages,
    c.locations,
    c.work_modes,
    c.seniority_band,
    c.years_experience,
    c.available_from,
    c.last_active_at,
    c.is_demo
  from public.candidate_search_profiles c
  where c.recruiter_visible
    and (cardinality(p_roles) = 0 or c.role_families && p_roles)
    and (cardinality(p_skills) = 0 or c.skills && p_skills)
    and (cardinality(p_languages) = 0 or c.languages && p_languages)
    and (cardinality(p_work_modes) = 0 or c.work_modes && p_work_modes)
    and c.seniority_band between greatest(coalesce(p_seniority_min, 1), 1)
                              and least(coalesce(p_seniority_max, 5), 5)
    and c.years_experience >= coalesce(p_min_years, 0)
    and (
      cardinality(p_locations) = 0
      or c.locations && p_locations
      or (coalesce(p_remote_ok, true) and 'remote' = any(c.work_modes))
    )
  order by
    case
      when p_embedding is not null and c.embedding is not null
        then c.embedding <=> (p_embedding::extensions.vector(384))
      else 1.0
    end asc,
    ts_rank_cd(c.search_tsv, websearch_to_tsquery('simple'::regconfig, coalesce(p_query, ''))) desc,
    c.last_active_at desc nulls last,
    c.id
  limit least(greatest(coalesce(p_limit, 400), 1), 1000);
$$;

revoke execute on function public.business_prefilter_candidates(
  text[], text[], text[], text[], text[], integer, integer, numeric,
  boolean, text, double precision[], integer
) from public;
revoke execute on function public.business_prefilter_candidates(
  text[], text[], text[], text[], text[], integer, integer, numeric,
  boolean, text, double precision[], integer
) from anon, authenticated;
grant execute on function public.business_prefilter_candidates(
  text[], text[], text[], text[], text[], integer, integer, numeric,
  boolean, text, double precision[], integer
) to service_role;
