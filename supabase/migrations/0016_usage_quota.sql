-- 0016 · Usage quotas enforced on the server
--
-- Every expensive step (profile extraction, search, tailoring, letter, send)
-- writes one row here before it starts. The counters are checked atomically by
-- `consume_quota`, which serialises concurrent requests for the same
-- (user, kind) pair with an advisory transaction lock: two parallel requests
-- cannot both pass the last slot.
--
-- The table is read-only for the browser: `authenticated` may select its own
-- rows (the usage page) and has no insert/update/delete policy. Writes happen
-- only through the SECURITY DEFINER function called by the service role.

create table if not exists public.usage_events (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  kind text not null check (kind in ('profile', 'search', 'tailoring', 'letter', 'send')),
  tokens_in integer not null default 0 check (tokens_in >= 0),
  tokens_out integer not null default 0 check (tokens_out >= 0),
  model text,
  idempotency_key text,
  created_at timestamptz not null default now()
);

create index if not exists usage_events_user_kind_created_idx
  on public.usage_events (user_id, kind, created_at desc);

-- A retried request carries the same Idempotency-Key: it must not create a
-- second event, so the same (user, kind, key) can exist only once.
create unique index if not exists usage_events_idempotency_idx
  on public.usage_events (user_id, kind, idempotency_key)
  where idempotency_key is not null;

alter table public.usage_events enable row level security;

drop policy if exists usage_events_owner_select on public.usage_events;
create policy usage_events_owner_select on public.usage_events
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

revoke insert, update, delete on public.usage_events from anon, authenticated;

-- Token usage of each model call, kept next to the step it belongs to.
alter table public.agent_steps
  add column if not exists tokens_in integer check (tokens_in is null or tokens_in >= 0),
  add column if not exists tokens_out integer check (tokens_out is null or tokens_out >= 0),
  add column if not exists model text;

create or replace function public.consume_quota(
  p_user_id uuid,
  p_kind text,
  p_monthly_limit integer,
  p_daily_limit integer,
  p_idempotency_key text default null
)
returns table (
  allowed boolean,
  used integer,
  daily_used integer,
  max_monthly integer,
  max_daily integer,
  resets_at timestamptz,
  event_id uuid
)
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_month_start timestamptz := date_trunc('month', (now() at time zone 'utc')) at time zone 'utc';
  v_day_start timestamptz := date_trunc('day', (now() at time zone 'utc')) at time zone 'utc';
  v_resets_at timestamptz := date_trunc('day', (now() at time zone 'utc')) at time zone 'utc' + interval '1 day';
  v_monthly integer := 0;
  v_daily integer := 0;
  v_event uuid;
  v_replay boolean := false;
begin
  if p_user_id is null then
    raise exception 'consume_quota: p_user_id is required';
  end if;
  if p_kind is null or p_kind not in ('profile', 'search', 'tailoring', 'letter', 'send') then
    raise exception 'consume_quota: unknown kind %', p_kind;
  end if;
  if p_monthly_limit < 0 or p_daily_limit < 0 then
    raise exception 'consume_quota: limits must be positive';
  end if;

  -- One lock per (user, kind): two parallel requests read the same counters,
  -- then the second one waits and sees the row the first one inserted.
  perform pg_advisory_xact_lock(hashtextextended(p_user_id::text || ':' || p_kind, 0));

  select count(*) into v_monthly
    from public.usage_events
   where user_id = p_user_id and kind = p_kind and created_at >= v_month_start;
  select count(*) into v_daily
    from public.usage_events
   where user_id = p_user_id and kind = p_kind and created_at >= v_day_start;

  if p_idempotency_key is not null then
    select true, e.id into v_replay, v_event
      from public.usage_events e
     where e.user_id = p_user_id
       and e.kind = p_kind
       and e.idempotency_key = p_idempotency_key
     limit 1;
    if v_replay then
      return query select true, v_monthly, v_daily, p_monthly_limit, p_daily_limit, v_resets_at, v_event;
      return;
    end if;
  end if;

  if v_monthly >= p_monthly_limit or v_daily >= p_daily_limit then
    return query select false, v_monthly, v_daily, p_monthly_limit, p_daily_limit, v_resets_at, null::uuid;
    return;
  end if;

  insert into public.usage_events (user_id, kind, idempotency_key)
  values (p_user_id, p_kind, p_idempotency_key)
  returning id into v_event;

  return query select true, v_monthly + 1, v_daily + 1, p_monthly_limit, p_daily_limit, v_resets_at, v_event;
end;
$$;

create or replace function public.usage_counts(p_user_id uuid)
returns table (kind text, used integer, daily_used integer)
language sql
security definer
set search_path = public, pg_temp
as $$
  select k.kind,
         count(e.id) filter (
           where e.created_at >= date_trunc('month', (now() at time zone 'utc')) at time zone 'utc'
         )::int as used,
         count(e.id) filter (
           where e.created_at >= date_trunc('day', (now() at time zone 'utc')) at time zone 'utc'
         )::int as daily_used
    from (values ('profile'), ('search'), ('tailoring'), ('letter'), ('send')) as k(kind)
    left join public.usage_events e
      on e.user_id = p_user_id and e.kind = k.kind
   group by k.kind;
$$;

revoke all on function public.consume_quota(uuid, text, integer, integer, text)
  from public, anon, authenticated;
revoke all on function public.usage_counts(uuid) from public, anon, authenticated;
grant execute on function public.consume_quota(uuid, text, integer, integer, text) to service_role;
grant execute on function public.usage_counts(uuid) to service_role;
