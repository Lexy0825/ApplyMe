-- Demo seed · dati non personali (aziende e annunci fittizi)
-- Applicabile dopo le migrazioni, da SQL Editor o con:
--   psql "$DATABASE_URL" -f supabase/seed.sql
--
-- Nessun utente auth viene creato qui: per un account demo usare
-- `backend/scripts/seed_demo.py`, che genera una password casuale.

insert into public.jobs (
  source_id, external_id, dedup_key, title, company, location, remote, url, description,
  salary_min, salary_max, salary_currency, salary_period, salary_is_estimate, is_active
)
values
  (
    'indeed', 'seed-001', 'seed-backend-python-azienda-demo-alfa-milano',
    'Backend Python Engineer (demo)', 'Azienda Demo Alfa', 'Milano, Italia', true,
    'https://example.invalid/demo/001',
    'Annuncio fittizio per sviluppo UI. Python, FastAPI, PostgreSQL, Docker.',
    45000, 60000, 'EUR', 'year', false, true
  ),
  (
    'indeed', 'seed-002', 'seed-data-engineer-azienda-demo-beta-roma',
    'Data Engineer (demo)', 'Azienda Demo Beta', 'Roma, Italia', false,
    'https://example.invalid/demo/002',
    'Annuncio fittizio. Pipeline dati, SQL, Airflow.',
    40000, 52000, 'EUR', 'year', false, true
  ),
  (
    'linkedin', 'seed-003', 'seed-senior-python-impresa-demo-delta-remoto',
    'Senior Python Developer (demo)', 'Impresa Demo Delta', 'Italia (remoto)', true,
    'https://example.invalid/demo/003',
    'Annuncio fittizio. Servizi Python, code di messaggi, mentoring.',
    55000, 70000, 'EUR', 'year', false, true
  )
on conflict (dedup_key) do nothing;

-- Una stima di esempio: sempre etichettata come tale, con scadenza.
insert into public.job_estimates (
  cache_key, attribute, company, role_title, location,
  value_min, value_max, value_point, currency, period,
  provenance, confidence, method, sample_size, expires_at
)
values (
  'salary|azienda-demo-alfa|backend-python-engineer|milano|eur|year',
  'salary', 'Azienda Demo Alfa', 'Backend Python Engineer', 'Milano',
  47000, 58000, 52500, 'EUR', 'year',
  'aggregated_from_demo_listings', 0.45, 'median_of_normalised_demo_ranges', 6,
  now() + interval '30 days'
)
on conflict (cache_key) do nothing;
