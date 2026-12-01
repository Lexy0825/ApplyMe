-- 0022 · Fonte interna per gli annunci inseriti dall'utente
--
-- Quando l'utente trova un annuncio per conto suo (LinkedIn, sito azienda,
-- bacheca) e vuole adattarci il CV, l'annuncio entra nel catalogo con questa
-- fonte. Non è una fonte di ricerca: `is_enabled_default = false` e lo stato
-- resta `fixture_only`, quindi non compare fra le fonti della ricerca.
-- `jobs.source_id` è una foreign key, quindi la riga deve esistere.

insert into public.sources (id, display_name, kind, requires_auth, is_enabled_default, terms_url, notes)
values (
  'manual',
  'Annuncio inserito da te',
  'fixture_only',
  false,
  false,
  null,
  'Annuncio aggiunto con un link o con il testo trovato dall''utente.'
)
on conflict (id) do nothing;
