/**
 * Fonte unica dei prezzi e dei contenuti commerciali.
 *
 * Regole: qui non ci sono pulsanti di acquisto e nessun prezzo dipende dal
 * numero di candidati raggiunti. I piani a pagamento aprono al lancio: le
 * pagine mostrano il listino, non un carrello.
 */

export interface CandidatePlan {
  id: "free" | "plus" | "premium";
  name: string;
  priceLabel: string;
  priceEur: number;
  period: string;
  tagline: string;
  features: string[];
  highlighted?: boolean;
}

export interface CandidateComparisonRow {
  label: string;
  free: string | boolean;
  plus: string | boolean;
  premium: string | boolean;
  pass: string | boolean;
}

export interface OneOffPass {
  name: string;
  priceLabel: string;
  priceEur: number;
  period: string;
  description: string;
  features: string[];
}

/**
 * Piani consumer con i soli limiti che il backend applica:
 * crediti AI 0/5/40 (ai_credits_free/pack/pass), 5 profilazioni al mese,
 * 200 ricerche e 10 invii al giorno per tutti i piani.
 */
export const CANDIDATE_PLANS: CandidatePlan[] = [
  {
    id: "free",
    name: "Free",
    priceLabel: "0 €",
    priceEur: 0,
    period: "per sempre",
    tagline: "Per creare il profilo e capire se il matching funziona per te.",
    features: [
      "Profilo professionale e CV analizzato",
      "Matching con il punteggio spiegato",
      "5 profilazioni del CV al mese",
      "Ricerca e invio senza tetto mensile",
      "Nessun credito AI: CV adattati e lettere restano a pagamento",
    ],
  },
  {
    id: "plus",
    name: "Plus",
    priceLabel: "9,90 €",
    priceEur: 9.9,
    period: "al mese · IVA inclusa",
    tagline: "Per una ricerca attiva, con CV su misura per ogni annuncio.",
    features: [
      "Tutto ciò che è nel piano Free",
      "5 crediti AI al mese",
      "5 CV adattati o 5 lettere (1 credito ciascuno)",
      "Crediti condivisi tra CV e lettere",
      "I crediti non usati non si riportano al mese dopo",
    ],
    highlighted: true,
  },
  {
    id: "premium",
    name: "Premium",
    priceLabel: "19,90 €",
    priceEur: 19.9,
    period: "al mese · IVA inclusa",
    tagline: "Per chi cerca ogni giorno e adatta il CV a molti annunci.",
    features: [
      "Tutto ciò che è nel piano Plus",
      "40 crediti AI al mese",
      "Fino a 40 CV adattati o 40 lettere",
      "Crediti condivisi tra CV e lettere",
      "Stessi limiti giornalieri anti-abuso degli altri piani",
    ],
  },
];

export const ONE_OFF_PASS: OneOffPass = {
  name: "Pass 30 giorni",
  priceLabel: "19,90 €",
  priceEur: 19.9,
  period: "una volta · nessun rinnovo",
  description:
    "Trenta giorni con i crediti di Premium, pagati una volta sola. Chi cerca lavoro non resta abbonato per mesi: qui non c'è rinnovo automatico e non serve disdire.",
  features: [
    "40 crediti AI come Premium",
    "Accesso di 30 giorni, senza rinnovo",
    "Stessi limiti giornalieri degli altri piani",
    "Si attiva con un pagamento singolo",
  ],
};

/** Confronto numerico dei piani consumer: una riga per differenza reale. */
export const CANDIDATE_COMPARISON: CandidateComparisonRow[] = [
  { label: "Crediti AI al mese", free: "0", plus: "5", premium: "40", pass: "40" },
  {
    label: "CV adattati o lettere (1 credito ciascuno)",
    free: "nessuno",
    plus: "fino a 5",
    premium: "fino a 40",
    pass: "fino a 40",
  },
  { label: "Profilazioni del CV al mese", free: "5", plus: "5", premium: "5", pass: "5" },
  { label: "Ricerche di annunci al giorno", free: "200", plus: "200", premium: "200", pass: "200" },
  { label: "Invii di candidature al giorno", free: "10", plus: "10", premium: "10", pass: "10" },
  { label: "Rinnovo", free: "nessuno", plus: "mensile", premium: "mensile", pass: "30 giorni" },
];

/** Cosa resta gratis in tutti i piani, anche senza credito AI. */
export const ALWAYS_FREE = [
  "Registrazione e accesso con email confermata",
  "Caricamento del CV e profilo professionale modificabile",
  "Ricerca annunci dalle fonti pubbliche e punteggio di affinità spiegato",
  "Dettaglio dell'annuncio e tracciamento delle candidature",
  "Esportazione e cancellazione completa dei dati",
];

export const PRICING_FAQS = [
  {
    q: "Il piano Free richiede una carta?",
    a: "No. Il piano Free non chiede dati di pagamento e non ha scadenze: crei il profilo, carichi il CV e usi il matching con il punteggio spiegato.",
  },
  {
    q: "Perché c'è anche un pass da 30 giorni?",
    a: "Perché una ricerca di lavoro dura poche settimane. Il Pass 30 giorni dà l'equivalente di Premium per un mese con un pagamento singolo: nessun rinnovo automatico, nessuna disdetta da ricordare.",
  },
  {
    q: "Cosa succede quando finisco i crediti?",
    a: "CV adattati e lettere si fermano finché non arrivano nuovi crediti il mese successivo, o finché non passi a un piano superiore. Ricerca e invio restano disponibili entro i limiti giornalieri e nulla viene cancellato.",
  },
  {
    q: "Quante candidature posso inviare?",
    a: "Fino a 10 invii al giorno e 200 ricerche al giorno in tutti i piani: sono limiti anti-abuso, uguali per Free, Plus, Premium e Pass. Non esiste un tetto mensile di piano sulla ricerca o sull'invio.",
  },
  {
    q: "I prezzi sono definitivi?",
    a: "Sono prezzi di lancio. Prima di attivare i piani a pagamento pubblichiamo condizioni e diritto di recesso e comunichiamo eventuali variazioni con almeno 30 giorni di preavviso.",
  },
  {
    q: "I piani si possono disdire?",
    a: "Sì. Plus e Premium sono mensili e si chiudono quando vuoi: restano attivi fino alla fine del mese già pagato. Il Pass 30 giorni scade da solo e non rinnova.",
  },
];

/** Enti, scuole e agenzie: condizioni definite con un preventivo dedicato. */
export const BUSINESS_ELIGIBILITY = [
  "Università e ITS",
  "Scuole superiori e istituti professionali",
  "Career service accreditati",
  "Associazioni senza scopo di lucro",
  "Agenzie per il lavoro autorizzate (chiediamo gli estremi dell'autorizzazione)",
];

export const BUSINESS_INCLUDES = [
  "Licenze del software per i propri studenti o utenti: tailoring, lettera e coaching",
  "Dashboard con soli dati aggregati, senza CV individuali senza consenso",
  "Supporto all'attivazione e materiali per orientare gli utenti",
];

export const BUSINESS_PRICING_NOTE =
  "Per enti, scuole e agenzie non c'è un prezzo a utente pubblicato: le condizioni si definiscono con un preventivo dedicato, in base al numero di persone da attivare e ai moduli richiesti.";

export const BUSINESS_POSITIONING =
  "ApplyMe non fornisce candidati né shortlist alle aziende: le licenze danno accesso al software, non a persone da contattare.";
