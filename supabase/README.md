# Supabase — schema, policy e cache

Questa cartella contiene tutto ciò che serve per creare il database di ApplyMe.
Le migrazioni sono SQL puro e idempotenti: si possono riapplicare senza rompere
nulla (`create ... if not exists`, `drop policy if exists` + `create policy`).

## Ordine delle migrazioni

| File | Contenuto |
|---|---|
| `0001_extensions_and_helpers.sql` | `pgcrypto`, schema `private`, trigger `updated_at`, protezione delle versioni CV approvate |
| `0002_profiles.sql` | `profiles`, `profile_facts` + RLS |
| `0003_sources_searches_jobs.sql` | `sources`, `user_sources`, `searches`, `jobs`, `job_snapshots` + RLS |
| `0004_estimates_cache.sql` | `job_estimates`: cache separata per valori stimati |
| `0005_matches_saved_jobs.sql` | `matches`, `saved_jobs` |
| `0006_cv_documents_versions_tailorings_letters.sql` | CV, versioni immutabili, tailoring, lettere + trigger "CV approvato" |
| `0007_applications_audit.sql` | `applications`, `application_events`, `audit_log` |
| `0008_orchestration.sql` | `agent_runs`, `agent_steps`, `agent_messages`, `idempotency_keys`, funzione `claim_agent_runs` |
| `0009_storage_policies.sql` | bucket privato `cv-uploads` e policy per prefisso utente |
| `0010_reference_data.sql` | catalogo fonti + commenti alle tabelle critiche |

## Tre modi per applicarle

Tutti applicano **gli stessi file**, nell'ordine alfabetico.

### 1. SQL Editor (nessun tool locale)

1. Apri il progetto Supabase → **SQL Editor**.
2. Incolla il contenuto di `0001` … `0010`, uno alla volta, nell'ordine.
3. Incolla `seed.sql` se vuoi gli annunci demo (dati fittizi).

### 2. Supabase CLI (`npx`, nessuna installazione globale)

```bash
npx supabase login
npx supabase link --project-ref <project-ref>
npx supabase db push
```

`db push` applica `supabase/migrations/*.sql` in ordine.

### 3. Script Python (psycopg)

```bash
cd backend
uv pip install "psycopg[binary]"
DATABASE_URL="postgresql://postgres:<password>@db.<ref>.supabase.co:5432/postgres" \
  uv run python scripts/apply_migrations.py
```

Lo script tiene traccia dei file applicati in `public.schema_migrations`.

## Verifiche dopo l'applicazione

```sql
-- Nessuna tabella utente senza RLS
select c.relname
from pg_class c
join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public' and c.relkind = 'r'
  and not c.relrowsecurity
  and c.relname in (
    'profiles','profile_facts','user_sources','searches','matches','saved_jobs',
    'cv_documents','cv_versions','cv_tailorings','cover_letters',
    'applications','application_events','audit_log','agent_runs','agent_steps',
    'agent_messages','idempotency_keys'
  );
-- Atteso: 0 righe

-- Ogni foreign key ha un indice
select conrelid::regclass as tabella, a.attname as colonna
from pg_constraint c
join pg_attribute a on a.attrelid = c.conrelid and a.attnum = any (c.conkey)
where c.contype = 'f'
  and not exists (
    select 1 from pg_index i
    where i.indrelid = c.conrelid and a.attnum = any (i.indkey)
  );
-- Atteso: nessuna riga (o solo FK già coperte da unique)

-- Bucket privato
select id, public, file_size_limit from storage.buckets where id = 'cv-uploads';
```

## Scelte da conoscere

- **`jobs`, `job_snapshots`, `sources`, `job_estimates`** sono dati di
  riferimento condivisi: leggibili da qualsiasi utente autenticato, scrivibili
  solo dal service role. Tutto il resto è per-utente con RLS.
- **Le stime non sono fatti**: `job_estimates` è una tabella separata con
  `provenance`, `confidence`, `collected_at`, `expires_at`, `invalidated_at` e
  `method`. `jobs.salary_*` contiene solo valori dichiarati dalla fonte.
- **Versioni CV immutabili**: un trigger blocca la modifica di `content` su una
  versione `approved`/`superseded`; il tailoring produce sempre una nuova bozza.
- **Lettera solo con CV approvato**: un trigger su `cover_letters` rifiuta il
  salvataggio di contenuto non vuoto se `cv_versions.status <> 'approved'`.
- **Idempotenza**: `agent_steps` ha `unique (run_id, step_key)` e `agent_runs`
  un indice unico parziale su `(user_id, idempotency_key)`.
- **RLS performante**: le policy usano `(select auth.uid())` (una valutazione per
  query, non per riga) e ogni colonna filtrata è indicizzata.
- **Storage**: bucket `cv-uploads` privato, percorso `{user_id}/{document_id}/{file}`,
  policy basate su `storage.foldername(name)[1] = auth.uid()::text`.

## Limiti dichiarati

- Le policy non sono state eseguite contro un progetto Supabase reale in questo
  ambiente (nessuna CLI/psql/Docker disponibili): sono state controllate per
  sintassi e coerenza con il codice, non testate a runtime.
- Lo script `seed_demo.py` richiede `SUPABASE_SERVICE_ROLE_KEY` e crea un utente
  auth reale; la password viene stampata una sola volta e non salvata.
