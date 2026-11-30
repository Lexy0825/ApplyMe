-- 0015 · In-app feedback (problem reports and suggestions)
--
-- Stores only the text the user writes plus the page and, when relevant, the
-- job listing id. It must never contain CV text, letters or contact details:
-- the API rejects oversized payloads and the UI sends only the context below.

create table if not exists public.user_feedback (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  page text not null check (length(page) between 1 and 120),
  job_id uuid references public.jobs (id) on delete set null,
  message text not null check (length(message) between 1 and 2000),
  created_at timestamptz not null default now()
);

create index if not exists user_feedback_user_id_idx
  on public.user_feedback (user_id, created_at desc);

alter table public.user_feedback enable row level security;

drop policy if exists user_feedback_owner_select on public.user_feedback;
create policy user_feedback_owner_select on public.user_feedback
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists user_feedback_owner_insert on public.user_feedback;
create policy user_feedback_owner_insert on public.user_feedback
  for insert
  to authenticated
  with check ((select auth.uid()) = user_id);

drop policy if exists user_feedback_owner_delete on public.user_feedback;
create policy user_feedback_owner_delete on public.user_feedback
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);
