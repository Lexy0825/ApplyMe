-- 0019 · AI credits and the user's plan
--
-- Tailoring and letter generation stop being counted by the old monthly quota
-- and share one monthly pool of AI credits per plan. Credit grants are written
-- by an admin script with a negative amount, so there is no purchase flow in
-- the database: only `service_role` can insert them.

alter table public.profiles
  add column if not exists plan text not null default 'free';

alter table public.profiles
  drop constraint if exists profiles_plan_check;
alter table public.profiles
  add constraint profiles_plan_check check (plan in ('free', 'pack', 'pass', 'business'));

alter table public.usage_events
  add column if not exists credits integer not null default 0;
alter table public.usage_events
  add column if not exists source text;

-- `credit_grant` rows carry a negative `credits` value (an admin grant).
alter table public.usage_events
  drop constraint if exists usage_events_kind_check;
alter table public.usage_events
  add constraint usage_events_kind_check
  check (kind in ('profile', 'search', 'tailoring', 'letter', 'send', 'credit_grant'));

create or replace function public.consume_ai_credits(
  p_user_id uuid,
  p_kind text,
  p_cost integer,
  p_limit integer,
  p_idempotency_key text default null
)
returns table (
  allowed boolean,
  used integer,
  max_credits integer,
  resets_at timestamptz,
  event_id uuid
)
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_month_start timestamptz := date_trunc('month', (now() at time zone 'utc')) at time zone 'utc';
  v_resets_at timestamptz := date_trunc('month', (now() at time zone 'utc')) at time zone 'utc' + interval '1 month';
  v_used integer := 0;
  v_event uuid;
  v_replay boolean := false;
begin
  if p_user_id is null then
    raise exception 'consume_ai_credits: p_user_id is required';
  end if;
  if p_kind is null or p_kind not in ('tailoring', 'letter') then
    raise exception 'consume_ai_credits: unknown kind %', p_kind;
  end if;
  if p_cost is null or p_cost <= 0 or p_limit is null or p_limit < 0 then
    raise exception 'consume_ai_credits: invalid cost or limit';
  end if;

  -- One lock per user: the shared pool must not be overdrawn by two tools.
  perform pg_advisory_xact_lock(hashtextextended(p_user_id::text || ':ai_credits', 0));

  select greatest(0, coalesce(sum(credits), 0))::int into v_used
    from public.usage_events
   where user_id = p_user_id and created_at >= v_month_start;

  if p_idempotency_key is not null then
    select true, e.id into v_replay, v_event
      from public.usage_events e
     where e.user_id = p_user_id
       and e.kind = p_kind
       and e.idempotency_key = p_idempotency_key
     limit 1;
    if v_replay then
      return query select true, v_used, p_limit, v_resets_at, v_event;
      return;
    end if;
  end if;

  if v_used + p_cost > p_limit then
    return query select false, v_used, p_limit, v_resets_at, null::uuid;
    return;
  end if;

  insert into public.usage_events (user_id, kind, credits, source, idempotency_key)
  values (p_user_id, p_kind, p_cost, 'ai_credits', p_idempotency_key)
  returning id into v_event;

  return query select true, v_used + p_cost, p_limit, v_resets_at, v_event;
end;
$$;

create or replace function public.ai_credits_summary(p_user_id uuid)
returns table (plan text, used integer)
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_month_start timestamptz := date_trunc('month', (now() at time zone 'utc')) at time zone 'utc';
begin
  return query
    select coalesce((select p.plan from public.profiles p where p.id = p_user_id), 'free') as plan,
           greatest(0, coalesce(
             (select sum(e.credits) from public.usage_events e
               where e.user_id = p_user_id and e.created_at >= v_month_start), 0
           ))::int as used;
end;
$$;

revoke all on function public.consume_ai_credits(uuid, text, integer, integer, text)
  from public, anon, authenticated;
revoke all on function public.ai_credits_summary(uuid) from public, anon, authenticated;
grant execute on function public.consume_ai_credits(uuid, text, integer, integer, text) to service_role;
grant execute on function public.ai_credits_summary(uuid) to service_role;
