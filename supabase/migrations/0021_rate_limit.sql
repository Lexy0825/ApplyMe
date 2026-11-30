-- 0021 · Shared rate limiter
--
-- The in-process limiter stopped protecting anything as soon as Vercel ran more
-- than one function instance. Every window now lives in one table and is read
-- and written by a SECURITY DEFINER function under an advisory lock, so two
-- parallel requests cannot both take the last slot.

create table if not exists public.rate_limit_hits (
  key text not null,
  hit_at timestamptz not null default now()
);

create index if not exists rate_limit_hits_key_time_idx
  on public.rate_limit_hits (key, hit_at desc);

alter table public.rate_limit_hits enable row level security;
revoke all on table public.rate_limit_hits from anon, authenticated;

create or replace function public.rate_limit_hit(
  p_key text,
  p_limit integer,
  p_window_seconds integer
)
returns integer
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_cutoff timestamptz;
  v_count integer := 0;
  v_retry integer := 0;
begin
  if p_key is null or length(p_key) = 0 then
    raise exception 'rate_limit_hit: p_key is required';
  end if;
  if p_limit is null or p_limit <= 0 then
    raise exception 'rate_limit_hit: p_limit must be positive';
  end if;
  if p_window_seconds is null or p_window_seconds <= 0 then
    raise exception 'rate_limit_hit: p_window_seconds must be positive';
  end if;

  perform pg_advisory_xact_lock(hashtextextended(p_key, 0));

  v_cutoff := now() - make_interval(secs => p_window_seconds);
  delete from public.rate_limit_hits
   where key = p_key and hit_at < v_cutoff;

  select count(*) into v_count
    from public.rate_limit_hits
   where key = p_key;

  if v_count >= p_limit then
    select greatest(
             1,
             ceil(extract(epoch from (min(hit_at) + make_interval(secs => p_window_seconds) - now())))
           )::int
      into v_retry
      from public.rate_limit_hits
     where key = p_key;
    return coalesce(v_retry, 1);
  end if;

  insert into public.rate_limit_hits (key) values (p_key);
  return 0;
end;
$$;

revoke all on function public.rate_limit_hit(text, integer, integer)
  from public, anon, authenticated;
grant execute on function public.rate_limit_hit(text, integer, integer) to service_role;
