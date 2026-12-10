-- 0025 · Questionari per i candidati
--
-- Un'azienda verificata crea un questionario su un annuncio (o libero) e su un
-- candidato scelto dalla shortlist. Le due domande a risposta multipla le
-- scrive l'HR; le due domande aperte le genera il modello dal CV del candidato.
-- Il candidato risponde da un link con token, senza account.
--
-- Lettura e scrittura passano dal backend con la service role: le tabelle non
-- hanno policy per anon e authenticated, così il token non apre PostgREST.

create table if not exists public.questionnaires (
  id uuid primary key default gen_random_uuid(),
  business_id uuid not null references public.business_accounts (id) on delete cascade,
  job_id uuid references public.business_job_drafts (id) on delete set null,
  -- Profilo del candidato scelto dalla shortlist (candidate_search_profiles).
  candidate_profile_id uuid references public.candidate_search_profiles (id) on delete set null,
  token text not null unique,
  status text not null default 'sent'
    check (status in ('sent', 'submitted', 'expired')),
  questions jsonb not null default '[]'::jsonb,
  created_by uuid references auth.users (id) on delete set null,
  created_at timestamptz not null default now(),
  expires_at timestamptz not null default now() + interval '14 days',
  submitted_at timestamptz,
  score integer check (score is null or (score >= 0 and score <= 100)),
  feedback jsonb not null default '{}'::jsonb
);

create index if not exists questionnaires_business_created_idx
  on public.questionnaires (business_id, created_at desc);
create index if not exists questionnaires_job_idx
  on public.questionnaires (job_id);
create index if not exists questionnaires_token_idx
  on public.questionnaires (token);

create table if not exists public.questionnaire_answers (
  questionnaire_id uuid primary key references public.questionnaires (id) on delete cascade,
  answers jsonb not null default '[]'::jsonb,
  score integer check (score >= 0 and score <= 100),
  feedback jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

alter table public.questionnaires enable row level security;
alter table public.questionnaire_answers enable row level security;

-- Nessuna policy: solo la service role del backend legge e scrive.
revoke all on table public.questionnaires from anon, authenticated;
revoke all on table public.questionnaire_answers from anon, authenticated;

-- I nuovi consumi entrano nello stesso registro dei crediti AI.
alter table public.usage_events
  drop constraint if exists usage_events_kind_check;
alter table public.usage_events
  add constraint usage_events_kind_check
  check (
    kind in (
      'profile', 'search', 'tailoring', 'letter', 'send', 'credit_grant',
      'interview', 'questionnaire'
    )
  );

-- `consume_ai_credits` accettava solo tailoring e lettera: ora accetta anche
-- l'esercitazione del colloquio e il questionario generato.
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
  v_month date := date_trunc('month', now())::date;
  v_resets timestamptz := (date_trunc('month', now()) + interval '1 month');
  v_used integer;
  v_event uuid;
begin
  if p_kind is null or p_kind not in ('tailoring', 'letter', 'interview', 'questionnaire') then
    raise exception 'consume_ai_credits: unknown kind %', p_kind;
  end if;

  perform pg_advisory_xact_lock(hashtext(p_user_id::text || ':' || p_kind));

  if p_idempotency_key is not null then
    select e.id into v_event
    from public.usage_events e
    where e.user_id = p_user_id
      and e.kind = p_kind
      and e.idempotency_key = p_idempotency_key
    limit 1;
    if v_event is not null then
      select coalesce(sum(e.credits), 0) into v_used
      from public.usage_events e
      where e.user_id = p_user_id
        and e.kind in ('tailoring', 'letter', 'interview', 'questionnaire')
        and e.created_at >= v_month;
      return query select true, v_used, p_limit, v_resets, v_event;
      return;
    end if;
  end if;

  select coalesce(sum(e.credits), 0) into v_used
  from public.usage_events e
  where e.user_id = p_user_id
    and e.kind in ('tailoring', 'letter', 'interview', 'questionnaire')
    and e.created_at >= v_month;

  if v_used + p_cost > p_limit then
    return query select false, v_used, p_limit, v_resets, null::uuid;
    return;
  end if;

  insert into public.usage_events (user_id, kind, credits, source, idempotency_key)
  values (p_user_id, p_kind, p_cost, 'ai_credits', p_idempotency_key)
  returning id into v_event;

  return query select true, v_used + p_cost, p_limit, v_resets, v_event;
end;
$$;

revoke all on function public.consume_ai_credits(uuid, text, integer, integer, text) from anon, authenticated;
