-- 0018 · Quotas: 0 means "no cap"
--
-- Search and send are not paid operations: they keep an anti-abuse daily cap
-- and no monthly ceiling. Passing 0 used to mean "nothing allowed" (the counter
-- is always >= 0), so the function is replaced with one where 0 disables that
-- specific limit. Any positive value keeps the old behaviour.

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
    raise exception 'consume_quota: limits must not be negative';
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

  if (p_monthly_limit > 0 and v_monthly >= p_monthly_limit)
     or (p_daily_limit > 0 and v_daily >= p_daily_limit) then
    return query select false, v_monthly, v_daily, p_monthly_limit, p_daily_limit, v_resets_at, null::uuid;
    return;
  end if;

  insert into public.usage_events (user_id, kind, idempotency_key)
  values (p_user_id, p_kind, p_idempotency_key)
  returning id into v_event;

  return query select true, v_monthly + 1, v_daily + 1, p_monthly_limit, p_daily_limit, v_resets_at, v_event;
end;
$$;

revoke all on function public.consume_quota(uuid, text, integer, integer, text)
  from public, anon, authenticated;
grant execute on function public.consume_quota(uuid, text, integer, integer, text) to service_role;
