-- idempotency_keys is used only by the backend service role.
-- RLS already denies everyone else because there is no policy; this migration
-- makes the intent explicit and also removes table grants from browser roles.
revoke all on table public.idempotency_keys from anon, authenticated;

drop policy if exists idempotency_keys_deny_all on public.idempotency_keys;
create policy idempotency_keys_deny_all
  on public.idempotency_keys
  as restrictive
  for all
  to anon, authenticated
  using (false)
  with check (false);
