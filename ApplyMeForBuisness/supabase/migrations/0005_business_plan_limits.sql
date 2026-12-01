-- ApplyMe for Business · 0005
-- Plan entitlements: the caps that keep an unlimited plan from becoming a loss.
-- Written by the admin (service role), read by the business API on every
-- expensive operation. No self-service purchase exists: raising a cap requires
-- a contract change, so the row is the only source of truth.

create table if not exists public.business_entitlements (
  business_id uuid primary key
    references public.business_accounts (id) on delete cascade,
  plan text not null default 'pilot'
    check (plan in ('pilot', 'starter', 'growth', 'agency', 'campus')),
  status text not null default 'active'
    check (status in ('active', 'past_due', 'suspended')),
  max_active_jobs integer not null default 1 check (max_active_jobs >= 0),
  max_users integer not null default 1 check (max_users >= 0),
  max_match_runs_month integer not null default 5 check (max_match_runs_month >= 0),
  max_contacts_month integer not null default 3 check (max_contacts_month >= 0),
  max_candidates_per_run integer not null default 100
    check (max_candidates_per_run between 1 and 500),
  max_tailorings_month integer not null default 0 check (max_tailorings_month >= 0),
  -- Fair-use counters for the current period. They are reset by the billing
  -- job, never by the client.
  period_start date not null default current_date,
  runs_used integer not null default 0 check (runs_used >= 0),
  contacts_used integer not null default 0 check (contacts_used >= 0),
  tailorings_used integer not null default 0 check (tailorings_used >= 0),
  overage_contact_cents integer not null default 800
    check (overage_contact_cents >= 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

drop trigger if exists business_entitlements_set_updated_at
  on public.business_entitlements;
create trigger business_entitlements_set_updated_at
  before update on public.business_entitlements
  for each row execute function private.set_updated_at();

alter table public.business_entitlements enable row level security;

drop policy if exists business_entitlements_member_select
  on public.business_entitlements;
create policy business_entitlements_member_select
  on public.business_entitlements
  for select to authenticated
  using (public.is_business_member(business_id));

-- Writes stay server-side: a client must not be able to raise its own cap.
revoke insert, update, delete on public.business_entitlements from authenticated;
revoke insert, update, delete on public.business_entitlements from anon;

-- Counters move atomically, so two concurrent requests cannot both pass the
-- last slot of a period.
create or replace function public.business_consume_run(target_business_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
  row_record public.business_entitlements;
begin
  select * into row_record
  from public.business_entitlements
  where business_id = target_business_id
  for update;

  if not found then
    return jsonb_build_object('allowed', false, 'reason', 'no_entitlement');
  end if;
  if row_record.status <> 'active' then
    return jsonb_build_object('allowed', false, 'reason', row_record.status);
  end if;
  if row_record.runs_used >= row_record.max_match_runs_month then
    return jsonb_build_object(
      'allowed', false,
      'reason', 'runs_exhausted',
      'limit', row_record.max_match_runs_month,
      'used', row_record.runs_used
    );
  end if;

  update public.business_entitlements
  set runs_used = runs_used + 1
  where business_id = target_business_id;

  return jsonb_build_object(
    'allowed', true,
    'limit', row_record.max_match_runs_month,
    'used', row_record.runs_used + 1
  );
end;
$$;

revoke execute on function public.business_consume_run(uuid) from public;
revoke execute on function public.business_consume_run(uuid) from anon;
revoke execute on function public.business_consume_run(uuid) from authenticated;

-- Default row for every company that already exists: Pilot caps, never
-- unlimited. A new company starts conservative until the contract says more.
insert into public.business_entitlements (business_id, plan)
select id, 'pilot'
from public.business_accounts
on conflict (business_id) do nothing;
