-- ApplyMe for Business · 0001
-- Company accounts, members, notification outbox and admin audit.
-- Apply after the consumer migrations in supabase/migrations.

create table if not exists public.business_accounts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  company_name text not null check (length(company_name) between 2 and 160),
  legal_name text check (legal_name is null or length(legal_name) <= 200),
  vat_number text check (vat_number is null or length(vat_number) <= 32),
  website text check (website is null or length(website) <= 300),
  work_email text not null check (length(work_email) between 3 and 320),
  contact_name text not null check (length(contact_name) between 2 and 120),
  status text not null default 'pending'
    check (status in ('pending', 'verified', 'rejected', 'suspended')),
  status_reason text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  verified_at timestamptz,
  constraint business_accounts_user_id_key unique (user_id)
);

create index if not exists business_accounts_status_created_idx
  on public.business_accounts (status, created_at desc);

drop trigger if exists business_accounts_set_updated_at on public.business_accounts;
create trigger business_accounts_set_updated_at
  before update on public.business_accounts
  for each row execute function private.set_updated_at();

create table if not exists public.business_members (
  id uuid primary key default gen_random_uuid(),
  business_id uuid not null references public.business_accounts (id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  role text not null default 'owner' check (role in ('owner', 'recruiter')),
  created_at timestamptz not null default now(),
  constraint business_members_business_user_key unique (business_id, user_id)
);

create index if not exists business_members_user_idx
  on public.business_members (user_id);

create table if not exists public.business_notifications (
  id uuid primary key default gen_random_uuid(),
  business_id uuid not null references public.business_accounts (id) on delete cascade,
  kind text not null check (kind in (
    'company_pending', 'company_verified', 'company_rejected', 'company_suspended'
  )),
  recipient text,
  status text not null default 'queued'
    check (status in ('queued', 'sent', 'failed')),
  error_code text,
  created_at timestamptz not null default now(),
  sent_at timestamptz
);

create index if not exists business_notifications_status_created_idx
  on public.business_notifications (status, created_at desc);

create table if not exists public.business_admin_audit (
  id uuid primary key default gen_random_uuid(),
  actor_user_id uuid not null references auth.users (id) on delete cascade,
  business_id uuid not null references public.business_accounts (id) on delete cascade,
  action text not null check (action in ('verified', 'rejected', 'suspended')),
  notes text,
  created_at timestamptz not null default now()
);

create index if not exists business_admin_audit_business_created_idx
  on public.business_admin_audit (business_id, created_at desc);

-- A business member is derived from the database, never from user metadata.
create or replace function public.is_business_member(target_business_id uuid)
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select exists (
    select 1
    from public.business_members m
    where m.business_id = target_business_id
      and m.user_id = auth.uid()
  );
$$;

revoke execute on function public.is_business_member(uuid) from public;
revoke execute on function public.is_business_member(uuid) from anon;
grant execute on function public.is_business_member(uuid) to authenticated;

alter table public.business_accounts enable row level security;
alter table public.business_members enable row level security;
alter table public.business_notifications enable row level security;
alter table public.business_admin_audit enable row level security;

drop policy if exists business_accounts_member_select on public.business_accounts;
create policy business_accounts_member_select on public.business_accounts
  for select to authenticated
  using (
    user_id = (select auth.uid())
    or public.is_business_member(id)
  );

drop policy if exists business_members_member_select on public.business_members;
create policy business_members_member_select on public.business_members
  for select to authenticated
  using (
    user_id = (select auth.uid())
    or public.is_business_member(business_id)
  );

-- Notifications and audit are server-only (service role bypasses RLS).
