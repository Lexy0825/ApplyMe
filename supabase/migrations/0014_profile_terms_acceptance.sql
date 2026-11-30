-- 0014 · Terms and privacy acceptance, stored on the profile
--
-- The documents are published in the app (/termini, /privacy, /cookie). The
-- version string identifies the revision the user accepted; the timestamp is
-- written only after the email confirmation, together with the other consents.

alter table public.profiles
  add column if not exists terms_version text,
  add column if not exists terms_accepted_at timestamptz;

comment on column public.profiles.terms_version is
  'Version of the Terms + Privacy documents accepted at sign-up';
comment on column public.profiles.terms_accepted_at is
  'When the acceptance was recorded, after email confirmation';
