-- 0008 · A2A2U orchestration: runs, steps, messages, idempotency and the claim function

create table if not exists public.agent_runs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  kind text not null
    check (kind in ('profile', 'search', 'ranking', 'tailoring', 'letter', 'full')),
  state text not null default 'created'
    check (state in (
      'created', 'profiling', 'searching', 'ranking', 'awaiting_selection',
      'tailoring', 'awaiting_review', 'letter', 'awaiting_approval',
      'completed', 'failed', 'cancelled'
    )),
  intent jsonb not null default '{}'::jsonb,
  error_code text,
  error_message text,
  steps_total integer not null default 0 check (steps_total >= 0),
  steps_done integer not null default 0 check (steps_done >= 0),
  idempotency_key text,
  claimed_at timestamptz,
  started_at timestamptz,
  finished_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- One run per (user, Idempotency-Key): a retried request cannot create a second run.
create unique index if not exists agent_runs_user_idempotency_key
  on public.agent_runs (user_id, idempotency_key)
  where idempotency_key is not null;
create index if not exists agent_runs_user_created_idx
  on public.agent_runs (user_id, created_at desc);
create index if not exists agent_runs_user_state_idx
  on public.agent_runs (user_id, state);
create index if not exists agent_runs_active_idx
  on public.agent_runs (state, created_at)
  where state in ('created', 'profiling', 'searching', 'ranking', 'tailoring', 'letter');

drop trigger if exists agent_runs_set_updated_at on public.agent_runs;
create trigger agent_runs_set_updated_at
  before update on public.agent_runs
  for each row execute function private.set_updated_at();

create table if not exists public.agent_steps (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  run_id uuid not null references public.agent_runs (id) on delete cascade,
  step_key text not null,
  agent text not null,
  status text not null default 'pending'
    check (status in ('pending', 'running', 'succeeded', 'failed', 'skipped')),
  attempt integer not null default 0 check (attempt >= 0),
  max_attempts integer not null default 3 check (max_attempts >= 1),
  input jsonb,
  output jsonb,
  error_code text,
  error_message text,
  started_at timestamptz,
  finished_at timestamptz,
  duration_ms integer check (duration_ms is null or duration_ms >= 0),
  created_at timestamptz not null default now(),
  -- Idempotency: a step exists at most once per run.
  constraint agent_steps_run_step_key unique (run_id, step_key)
);

create index if not exists agent_steps_run_created_idx
  on public.agent_steps (run_id, created_at);
create index if not exists agent_steps_user_id_idx on public.agent_steps (user_id);
create index if not exists agent_steps_failed_idx
  on public.agent_steps (status) where status = 'failed';

create table if not exists public.agent_messages (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  run_id uuid not null references public.agent_runs (id) on delete cascade,
  from_agent text not null,
  to_agent text not null,
  type text not null
    check (type in ('handoff', 'result', 'error', 'approval_request', 'approval_decision')),
  payload jsonb not null default '{}'::jsonb,
  provenance jsonb not null default '[]'::jsonb,
  confidence numeric(3, 2) check (confidence is null or (confidence >= 0 and confidence <= 1)),
  attempt integer not null default 0 check (attempt >= 0),
  created_at timestamptz not null default now()
);

create index if not exists agent_messages_run_created_idx
  on public.agent_messages (run_id, created_at);
create index if not exists agent_messages_user_id_idx on public.agent_messages (user_id);

create table if not exists public.idempotency_keys (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  key text not null,
  endpoint text not null,
  request_hash text not null,
  status_code integer not null default 0,
  response jsonb,
  created_at timestamptz not null default now(),
  expires_at timestamptz not null,
  constraint idempotency_keys_user_key unique (user_id, key)
);

create index if not exists idempotency_keys_expires_idx
  on public.idempotency_keys (expires_at);

alter table public.agent_runs enable row level security;
alter table public.agent_steps enable row level security;
alter table public.agent_messages enable row level security;
alter table public.idempotency_keys enable row level security;

-- Users may observe their own runs; writes go through the service role.
drop policy if exists agent_runs_owner_select on public.agent_runs;
create policy agent_runs_owner_select on public.agent_runs
  for select to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists agent_steps_owner_select on public.agent_steps;
create policy agent_steps_owner_select on public.agent_steps
  for select to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists agent_messages_owner_select on public.agent_messages;
create policy agent_messages_owner_select on public.agent_messages
  for select to authenticated
  using ((select auth.uid()) = user_id);

-- No policy for idempotency_keys: only the service role reads or writes them.

-- Atomic claim of pending runs for the background worker.
-- SKIP LOCKED lets several workers run in parallel without touching the same row;
-- the claimed_at lease avoids re-processing a run whose worker died.
create or replace function public.claim_agent_runs(p_limit integer default 5)
returns setof public.agent_runs
language sql
security definer
set search_path = ''
as $$
  with claimed as (
    select r.id
    from public.agent_runs r
    where r.state in ('created', 'profiling', 'searching', 'ranking', 'tailoring', 'letter')
      and (r.claimed_at is null or r.claimed_at < now() - interval '10 minutes')
    order by r.created_at
    limit least(greatest(p_limit, 1), 50)
    for update skip locked
  )
  update public.agent_runs r
  set claimed_at = now(), updated_at = now()
  from claimed c
  where r.id = c.id
  returning r.*;
$$;

revoke all on function public.claim_agent_runs(integer) from public;
revoke all on function public.claim_agent_runs(integer) from anon, authenticated;
grant execute on function public.claim_agent_runs(integer) to service_role;
