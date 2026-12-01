/**
 * Fonte unica dei prezzi e dei contenuti commerciali.
 *
 * Regole: qui non ci sono pulsanti di acquisto e nessun prezzo dipende dal
 * numero di candidati raggiunti. I piani a pagamento sono indicativi: valgono
 * dal lancio e possono cambiare, come dice il banner della beta.
 */

export interface CandidatePlan {
  id: "free" | "pack" | "pass";
  name: string;
  priceLabel: string;
  priceEur: number;
  period: string;
  credits: number;
  tagline: string;
  features: string[];
  highlighted?: boolean;
}

export interface CreditTool {
  tool: string;
  credits: number;
  outcome: string;
}

export interface CoachingOffer {
  id: string;
  name: string;
  priceLabel: string;
  priceEur: number;
  description: string;
  status: "in arrivo";
}

export interface BusinessTier {
  users: string;
  priceLabel: string;
  priceEur: number | null;
  note: string;
}

export const BETA_BANNER =
  "Beta gratuita: oggi tutto è incluso nei limiti. I prezzi qui sotto valgono dal lancio e possono cambiare.";

/** Cosa resta gratis anche dopo il lancio: nessun credito, nessun piano. */
export const ALWAYS_FREE = [
  "Registrazione e accesso con email confermata",
  "Caricamento del CV in PDF e profilo modificabile",
  "Ricerca annunci dalle fonti pubbliche e ordinamento per affinità, con il punteggio spiegato",
  "Dettaglio dell'annuncio e tracciamento delle candidature",
  "Invio della candidatura (mittente ApplyMe, Reply-To è la tua email) oppure download dei PDF per inviare tu",
  "Esportazione e cancellazione completa dei dati dalle impostazioni",
];

/** Ricerca e invio hanno solo limiti anti-abuso, mai un tetto di piano. */
export const ANTI_ABUSE_NOTE =
  "Ricerca e invio non consumano crediti: hanno solo un limite giornaliero anti-abuso, uguale per tutti i piani.";

export const CREDIT_TOOLS: CreditTool[] = [
  {
    tool: "Adattamento del CV a un annuncio",
    credits: 1,
    outcome:
      "Proposte di modifica su misura, una per una, con diff: accetti o rifiuti ogni riga.",
  },
  {
    tool: "Lettera di presentazione",
    credits: 1,
    outcome: "Bozza modificabile, approvazione esplicita e PDF pronto da inviare.",
  },
];

export const CANDIDATE_PLANS: CandidatePlan[] = [
  {
    id: "free",
    name: "Gratis",
    priceLabel: "0 €",
    priceEur: 0,
    period: "al mese",
    credits: 3,
    tagline: "Per provare il flusso completo senza pagare.",
    features: [
      "Tutto ciò che è sempre gratis",
      "3 crediti AI al mese",
      "Nessuna carta richiesta",
    ],
  },
  {
    id: "pack",
    name: "Pacchetto",
    priceLabel: "4,90 €",
    priceEur: 4.9,
    period: "una volta",
    credits: 5,
    tagline: "Per una ricerca breve, senza abbonamento.",
    features: [
      "Tutto ciò che è sempre gratis",
      "5 crediti AI",
      "I crediti restano finché non li usi",
    ],
  },
  {
    id: "pass",
    name: "Pass 30 giorni",
    priceLabel: "12,90 €",
    priceEur: 12.9,
    period: "per 30 giorni",
    credits: 40,
    tagline: "Per chi cerca lavoro ogni giorno.",
    features: [
      "Tutto ciò che è sempre gratis",
      "40 crediti AI",
      "Validità 30 giorni dall'attivazione",
    ],
    highlighted: true,
  },
];

export interface CandidateComparisonRow {
  label: string;
  free: string | boolean;
  pack: string | boolean;
  pass: string | boolean;
}

/** Confronto numerico dei tre piani consumer: una riga per differenza reale. */
export const CANDIDATE_COMPARISON: CandidateComparisonRow[] = [
  { label: "Prezzo", free: "0 €", pack: "4,90 €", pass: "12,90 €" },
  { label: "Crediti AI inclusi", free: "3 al mese", pack: "5 in totale", pass: "40 in 30 giorni" },
  { label: "Quando scadono", free: "fine del mese", pack: "non scadono", pass: "dopo 30 giorni" },
  { label: "Ricerca annunci e dettaglio", free: true, pack: true, pass: true },
  { label: "Punteggio di affinità spiegato", free: true, pack: true, pass: true },
  { label: "Invio candidature dall'app", free: true, pack: true, pass: true },
  { label: "Esportazione e cancellazione dei dati", free: true, pack: true, pass: true },
  { label: "Adattamento CV (costo per annuncio)", free: "1 credito", pack: "1 credito", pass: "1 credito" },
  { label: "Lettera di presentazione (costo)", free: "1 credito", pack: "1 credito", pass: "1 credito" },
  { label: "Acquisto di altri crediti nell'app", free: false, pack: false, pass: false },
  { label: "Assistenza prioritaria", free: false, pack: false, pass: false },
];

/** Quello che nessun piano compra: serve a togliere aspettative sbagliate. */
export const NOT_INCLUDED = [
  "Visibilità del tuo profilo alle aziende: da qui nessuna azienda può cercarti o contattarti.",
  "Vendita dei tuoi dati o del CV: non esiste un catalogo di profili da cui pescare.",
  "Colloqui o assunzioni garantite: paghi gli strumenti, non un risultato.",
  "Invio automatico delle candidature: serve sempre il tuo clic su ogni invio.",
];

export const COACHING_OFFERS: CoachingOffer[] = [
  {
    id: "worth",
    name: "Quanto valgo?",
    priceLabel: "9 €",
    priceEur: 9,
    description:
      "Una lettura guidata della retribuzione rispetto al ruolo e al mercato italiano.",
    status: "in arrivo",
  },
  {
    id: "negotiation",
    name: "Negotiation Kit",
    priceLabel: "19 €",
    priceEur: 19,
    description: "Preparazione alla trattativa: argomenti, numeri e risposte alle obiezioni.",
    status: "in arrivo",
  },
];

export const PRICING_FAQS = [
  {
    q: "Devo pagare per vedere gli annunci o inviare?",
    a: "No. Ricerca, dettaglio degli annunci e invio delle candidature restano gratuiti: hanno solo un limite giornaliero anti-abuso, uguale per tutti. I crediti AI servono unicamente per adattare il CV e scrivere la lettera.",
  },
  {
    q: "Cosa succede quando finisco i crediti AI?",
    a: "Il pulsante dell'operazione a crediti si disattiva e la pagina dice quando il pool si azzera. Il lavoro già fatto resta nel tuo account: nessun CV, lettera o candidatura viene cancellato.",
  },
  {
    q: "Posso comprare altri crediti adesso?",
    a: "No: durante la beta non c'è alcun pagamento e nessun pulsante di acquisto. I crediti extra vengono assegnati solo manualmente dall'assistenza, per casi specifici.",
  },
  {
    q: "Posso creare più account per avere più crediti?",
    a: "No. I limiti sono per persona: aprire account multipli per aggirarli è vietato dai termini di servizio e possiamo sospendere gli account coinvolti.",
  },
  {
    q: "I prezzi di questa pagina sono definitivi?",
    a: "No. Sono indicativi: valgono dal lancio e possono cambiare. Prima di qualsiasi pagamento pubblicheremo prezzo, condizioni e diritto di recesso di 14 giorni per i consumatori.",
  },
  {
    q: "ApplyMe vende candidati o shortlist alle aziende?",
    a: "No. Non forniamo candidati, contatti o shortlist alle aziende, e non c'è un catalogo di CV. Le licenze per enti e scuole riguardano solo il software per i propri utenti.",
  },
];

/** Enti e scuole: prezzi per utenti attivi con licenza, non per candidati. */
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

export const BUSINESS_IN_DEVELOPMENT = [
  "Report di placement per corso di studi (in sviluppo)",
  "Esportazione aggregata per finanziamenti e bandi (in sviluppo)",
];

export const BUSINESS_TIERS: BusinessTier[] = [
  { users: "Fino a 100 utenti", priceLabel: "290 €/mese", priceEur: 290, note: "licenza annuale" },
  { users: "Fino a 500 utenti", priceLabel: "590 €/mese", priceEur: 590, note: "licenza annuale" },
  {
    users: "Fino a 2.000 utenti",
    priceLabel: "1.190 €/mese",
    priceEur: 1190,
    note: "licenza annuale",
  },
  { users: "Oltre 2.000 utenti", priceLabel: "Contattaci", priceEur: null, note: "preventivo" },
];

export const BUSINESS_POSITIONING =
  "ApplyMe non fornisce candidati né shortlist alle aziende: le licenze danno accesso al software, non a persone da contattare.";
