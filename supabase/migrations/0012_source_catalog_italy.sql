-- 0012 · Fonti annunci italiane nel catalogo di riferimento
--
-- Le fonti con chiave stanno nel catalogo anche senza credenziali: senza chiave
-- rispondono `source_disabled` e non fanno traffico di rete. La tabella serve
-- davvero, non solo alla UI: `jobs.source_id` è una foreign key, quindi una
-- fonte assente qui fa fallire l'intera ricerca con
-- «jobs references a record that does not exist or is not visible».

insert into public.sources (id, display_name, kind, requires_auth, is_enabled_default, terms_url, notes)
values
  (
    'adzuna',
    'Adzuna',
    'public_api',
    true,
    true,
    'https://developer.adzuna.com/',
    'API documentata con chiave gratuita, country=it. Lo stipendio previsto non è trattato come dichiarato.'
  ),
  (
    'careerjet',
    'Careerjet',
    'public_api',
    true,
    true,
    'https://www.careerjet.it/partners/',
    'API partner documentata con locale it_IT; richiede l''affid del conto partner.'
  ),
  (
    'inpa',
    'inPA',
    'public_api',
    false,
    true,
    'https://www.inpa.gov.it/',
    'Concorsi e selezioni della PA: REST pubblica di WordPress, nessuna chiave.'
  ),
  (
    'jobicy',
    'Jobicy',
    'public_api',
    false,
    true,
    'https://jobicy.com/jobs-rss-feed',
    'API JSON pubblica senza chiave; filtro geo=italy lato API.'
  ),
  (
    'jooble',
    'Jooble',
    'public_api',
    true,
    true,
    'https://it.jooble.org/',
    'API REST documentata: una chiave per dominio regionale, l''Italia usa it.jooble.org.'
  )
on conflict (id) do update
  set display_name = excluded.display_name,
      kind = excluded.kind,
      requires_auth = excluded.requires_auth,
      is_enabled_default = excluded.is_enabled_default,
      terms_url = excluded.terms_url,
      notes = excluded.notes;
