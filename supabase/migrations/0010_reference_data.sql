-- 0010 · Source catalogue (reference data, no personal data)
--
-- Live sources are key-less public JSON APIs. The two fixture sources are
-- registered but disabled by default: they exist for UI development and are
-- flagged as demo data everywhere they are returned.

insert into public.sources (id, display_name, kind, requires_auth, is_enabled_default, terms_url, notes)
values
  (
    'arbeitnow',
    'Arbeitnow',
    'public_api',
    false,
    true,
    'https://www.arbeitnow.com/',
    'API JSON pubblica senza chiave. Uso in sola lettura con limite di pagine.'
  ),
  (
    'remotive',
    'Remotive',
    'public_api',
    false,
    true,
    'https://remotive.com/api-documentation',
    'API pubblica per annunci remoti. Attribuzione e link all''annuncio originale conservati.'
  ),
  (
    'indeed',
    'Indeed (demo)',
    'fixture_only',
    false,
    false,
    'https://www.indeed.com/legal',
    'Solo fixture: i termini di Indeed vietano la raccolta automatizzata; nessuno scraping live.'
  ),
  (
    'linkedin',
    'LinkedIn (demo)',
    'fixture_only',
    true,
    false,
    'https://www.linkedin.com/legal/user-agreement',
    'Solo fixture: nessuna automazione di sessione. Licenza del repo valutato non compatibile (GPL-3.0).'
  )
on conflict (id) do update
  set display_name = excluded.display_name,
      kind = excluded.kind,
      requires_auth = excluded.requires_auth,
      is_enabled_default = excluded.is_enabled_default,
      terms_url = excluded.terms_url,
      notes = excluded.notes;

-- Cheap sanity check used by the backend health endpoint and docs.
comment on table public.job_estimates is
  'Cache di valori stimati (es. stipendio). Non sono fatti verificati: usare sempre provenance, confidence ed expires_at.';
comment on table public.jobs is
  'Catalogo annunci condiviso. salary_* contiene solo valori dichiarati dalla fonte; le stime stanno in job_estimates.';
comment on table public.agent_steps is
  'Passi di orchestrazione; unique (run_id, step_key) rende ogni passo idempotente.';
