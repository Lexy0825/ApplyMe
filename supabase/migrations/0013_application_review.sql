-- 0013_application_review.sql
-- Richiesta di revisione finale prima dell'invio della candidatura.
--
-- Idempotente: si puo riapplicare senza errori (drop + add della regola,
-- add column if not exists). Nessun dato personale nuovo: si conserva solo
-- l'indirizzo a cui l'utente ha chiesto la revisione.

alter table public.applications
  add column if not exists review_status text not null default 'not_requested',
  add column if not exists review_requested_at timestamptz,
  add column if not exists reviewer_email text;

alter table public.applications
  drop constraint if exists applications_review_status_check;

alter table public.applications
  add constraint applications_review_status_check
  check (review_status in ('not_requested', 'requested', 'reviewed'));

create index if not exists applications_review_status_idx
  on public.applications (user_id, review_status);

comment on column public.applications.review_status is
  'not_requested | requested | reviewed: revisione finale chiesta dall''utente.';
comment on column public.applications.review_requested_at is
  'Quando l''utente ha chiesto la revisione finale.';
comment on column public.applications.reviewer_email is
  'Destinatario della richiesta di revisione; non e'' il datore di lavoro.';
