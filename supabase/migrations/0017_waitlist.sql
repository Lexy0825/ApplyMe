-- 0017 · Public waitlist
--
-- Only the minimum data needed to contact the person later: the email, the
-- consent flag, the terms version they accepted and the timestamp. No IP, no
-- user agent, no job data. RLS is enabled with no policy at all: the browser can
-- neither read nor write this table, only the service role (the API) can.

create table if not exists public.waitlist (
  id uuid primary key default gen_random_uuid(),
  email text not null check (length(email) between 5 and 254),
  consent boolean not null check (consent),
  terms_version text not null check (length(terms_version) between 1 and 40),
  source text not null default 'waitlist' check (length(source) <= 40),
  created_at timestamptz not null default now(),
  constraint waitlist_email_key unique (email)
);

create index if not exists waitlist_created_idx on public.waitlist (created_at desc);

alter table public.waitlist enable row level security;
revoke all on table public.waitlist from anon, authenticated;
