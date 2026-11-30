-- 0020 · Business demo requests
--
-- Universities, ITS, schools, career services, non-profits and authorised
-- employment agencies ask for a demo. The table is written only by the service
-- role: no client policy, so the browser can never read other organisations'
-- requests.

create table if not exists public.business_leads (
  id uuid primary key default gen_random_uuid(),
  organization text not null check (length(organization) between 2 and 200),
  organization_type text not null check (
    organization_type in ('university', 'its', 'school', 'career_service', 'nonprofit', 'agency', 'other')
  ),
  role text not null check (length(role) between 2 and 120),
  email text not null check (length(email) between 5 and 320 and position('@' in email) > 1),
  users_count integer not null check (users_count between 1 and 1000000),
  authorization_number text check (
    authorization_number is null or length(authorization_number) between 1 and 120
  ),
  message text not null check (length(message) between 10 and 2000),
  consent boolean not null check (consent),
  created_at timestamptz not null default now()
);

create index if not exists business_leads_created_idx
  on public.business_leads (created_at desc);
create index if not exists business_leads_email_idx
  on public.business_leads (lower(email));

alter table public.business_leads enable row level security;
-- No policy at all: `anon` and `authenticated` can neither read nor write.
revoke all on table public.business_leads from anon, authenticated;
