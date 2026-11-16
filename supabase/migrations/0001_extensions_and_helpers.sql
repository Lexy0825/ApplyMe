-- 0001 · Extensions, private schema and shared helpers
-- Idempotent: safe to re-run on an existing project.

create extension if not exists pgcrypto with schema extensions;

create schema if not exists private;

-- Helper functions live in a non-exposed schema.
revoke all on schema private from public;
revoke all on schema private from anon, authenticated;

-- Single trigger function for every updated_at column.
create or replace function private.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

revoke execute on function private.set_updated_at() from public;
revoke execute on function private.set_updated_at() from anon, authenticated;

-- Approved CV versions are immutable; only their status may change.
create or replace function private.protect_approved_cv_version()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if old.status in ('approved', 'superseded')
     and new.content is distinct from old.content then
    raise exception 'approved CV versions are immutable' using errcode = '23514';
  end if;
  return new;
end;
$$;

revoke execute on function private.protect_approved_cv_version() from public;
revoke execute on function private.protect_approved_cv_version() from anon, authenticated;
