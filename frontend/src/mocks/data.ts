import type {
  Application,
  CvChange,
  CvVersion,
  Job,
  LetterView,
  Profile,
  SavedFilter,
  SourceOption,
} from "../types";

export const profile: Profile = {
  id: "profile-demo-giulia",
  headline: "Product Designer",
  summary:
    "Otto anni tra studio e prodotto digitale. Lavoro su discovery, design system e prototipi testabili, con attenzione all'accessibilità.",
  location: "Milano",
  seniority: "Senior",
  yearsExperience: 8,
  updatedAt: "2026-11-12T09:20:00+01:00",
  links: [
    { label: "Portfolio", url: "https://giuliaferrari.design", source: "link" },
    { label: "LinkedIn", url: "https://www.linkedin.com/in/giulia-ferrari-demo", source: "link" },
  ],
  preferences: {
    targetRoles: ["Senior Product Designer", "Design System Lead"],
    locations: ["Milano", "Remoto"],
    remoteOnly: false,
    salaryTarget: 52000,
  },
  facts: [
    { id: "fact-role", kind: "experience", label: "Senior Product Designer", detail: "Aurora Labs, 2021–oggi", source: "cv", isVerified: true },
    { id: "fact-prev", kind: "experience", label: "Product Designer", detail: "Northwind Studio, 2018–2021", source: "cv", isVerified: true },
    { id: "fact-skill-1", kind: "skill", label: "Design system", detail: "Adottato da 4 prodotti", source: "cv", isVerified: true },
    { id: "fact-skill-2", kind: "skill", label: "Ricerca utente", detail: "Interviste e test di usabilità", source: "cv", isVerified: true },
    { id: "fact-skill-3", kind: "skill", label: "Accessibilità WCAG 2.2", source: "llm_inferred", confidence: 0.62, isVerified: false },
    { id: "fact-lang-1", kind: "language", label: "Italiano", detail: "Madrelingua", source: "cv", isVerified: true },
    { id: "fact-lang-2", kind: "language", label: "Inglese", detail: "C1", source: "cv", isVerified: true },
    { id: "fact-edu", kind: "education", label: "Design della comunicazione", detail: "Politecnico di Milano, 2016", source: "cv", isVerified: true },
  ],
};

const originalContent = {
  fullName: "Giulia Ferrari",
  headline: "Product Designer",
  location: "Milano",
  email: "giulia.ferrari@example.com",
  phone: "+39 333 123 4567",
  links: ["giuliaferrari.design", "linkedin.com/in/giulia-ferrari-demo"],
  summary: {
    text: "Product designer con 8 anni di esperienza tra studio e prodotto digitale. Lavoro su discovery, design system e prototipi testabili.",
  },
  experience: [
    {
      role: "Senior Product Designer",
      company: "Aurora Labs",
      period: "2021–oggi",
      lines: [
        { text: "Guidato il redesign dell'area clienti, con ricerca utente e test di usabilità." },
        { text: "Definito e mantenuto il design system, adottato da 4 prodotti." },
        { text: "Mentor di due designer junior." },
      ],
    },
    {
      role: "Product Designer",
      company: "Northwind Studio",
      period: "2018–2021",
      lines: [
        { text: "Progettato siti e identità per clienti locali." },
        { text: "Collaborato con sviluppo su componenti riutilizzabili." },
      ],
    },
  ],
  skills: ["Figma", "Design system", "Ricerca utente", "Prototipazione"],
  highlightedSkills: [],
  education: [
    "Politecnico di Milano, Design della comunicazione, 2016",
    "Interaction Design Foundation, UX, 2019",
  ],
  languages: [
    { language: "Italiano", level: "Madrelingua" },
    { language: "Inglese", level: "C1" },
  ],
  sections: [
    {
      title: "Certificazioni",
      lines: ["Interaction Design Foundation — UX, 2019"],
    },
  ],
};

const auroraContent = {
  ...originalContent,
  summary: {
    text: "Product designer con 8 anni di esperienza in prodotti B2B SaaS e team distribuiti. Discovery, design system e prototipi testabili con clienti enterprise.",
    highlighted: true,
  },
  experience: [
    {
      role: "Senior Product Designer",
      company: "Aurora Labs",
      period: "2021–oggi",
      lines: [
        {
          text: "Guidato il redesign dell'area clienti B2B, con ricerca utente, test di usabilità e allineamento con 3 team di prodotto.",
          highlighted: true,
        },
        {
          text: "Definito e mantenuto il design system, adottato da 4 prodotti.",
        },
        {
          text: "Mentor di due designer junior.",
        },
      ],
    },
    {
      role: "Product Designer",
      company: "Northwind Studio",
      period: "2018–2021",
      lines: [
        {
          text: "Progettato piattaforme self-service e identità per clienti PMI.",
          highlighted: true,
        },
        { text: "Collaborato con sviluppo su componenti riutilizzabili." },
      ],
    },
  ],
  skills: ["Figma", "Design system", "Ricerca utente", "Prototipazione", "Accessibilità WCAG 2.2"],
  highlightedSkills: ["Accessibilità WCAG 2.2", "Design system"],
};

export const cvVersions: CvVersion[] = [
  {
    id: "cv-original",
    label: "CV originale",
    versionNo: 1,
    status: "approved",
    createdAt: "2026-11-06T10:00:00+01:00",
    approvedAt: "2026-11-06T10:12:00+01:00",
    content: originalContent,
  },
  {
    id: "cv-northwind",
    label: "Adattata per Northwind",
    versionNo: 2,
    status: "approved",
    jobId: "job-northwind",
    createdAt: "2026-11-10T18:40:00+01:00",
    approvedAt: "2026-11-11T09:05:00+01:00",
    content: {
      ...originalContent,
      summary: {
        text: "Product designer con 8 anni di esperienza in prodotti self-service per PMI, dalla ricerca al design system.",
        highlighted: true,
      },
      experience: [
        auroraContent.experience[0],
        {
          role: "Product Designer",
          company: "Northwind Studio",
          period: "2018–2021",
          lines: [
            {
              text: "Progettato piattaforme self-service e identità per clienti PMI, seguendo onboarding e assistenza.",
              highlighted: true,
            },
            { text: "Collaborato con sviluppo su componenti riutilizzabili." },
          ],
        },
      ],
      skills: ["Figma", "Design system", "Prototipazione", "Onboarding", "Ricerca utente"],
      highlightedSkills: ["Onboarding"],
    },
  },
  {
    id: "cv-aurora",
    label: "Adattata per Aurora Labs",
    versionNo: 3,
    status: "pending_review",
    jobId: "job-aurora",
    createdAt: "2026-11-13T16:25:00+01:00",
    content: auroraContent,
  },
];

export const jobs: Job[] = [
  {
    id: "job-aurora",
    title: "Senior Product Designer",
    company: "Aurora Labs",
    location: "Milano",
    workMode: "hybrid",
    source: "LinkedIn",
    sourceUrl: "https://www.linkedin.com/jobs/view/0000000001",
    postedAt: "2026-11-11T08:00:00+01:00",
    savedAt: "2026-11-12T19:10:00+01:00",
    matchScore: 92,
    matchReasons: [
      "Otto anni su prodotti B2B SaaS, come richiesto nell'annuncio",
      "Esperienza con design system adottati da più team",
      "Portfolio con casi di ricerca utente e test di usabilità",
    ],
    salary: {
      min: 48000,
      max: 56000,
      currency: "EUR",
      period: "year",
    },
    tags: ["B2B SaaS", "Design system", "Ricerca utente", "Ibrido"],
    description:
      "Aurora Labs costruisce strumenti per team finance in aziende europee. Cerchiamo una persona senior per guidare il design dell'area clienti, in un team di prodotto distribuito tra Milano e Berlino.\n\nLavorerai con product manager e sviluppo su discovery continua, con responsabilità sul design system condiviso da quattro prodotti. Ti aspettiamo in ufficio due giorni a settimana.",
    requirements: [
      "Almeno 6 anni come product designer, di cui 3 su prodotti B2B",
      "Esperienza nella gestione di un design system",
      "Ricerca utente e test di usabilità condotti in autonomia",
      "Italiano e inglese a livello professionale",
    ],
  },
  {
    id: "job-northwind",
    title: "Product Designer",
    company: "Northwind",
    location: "Milano",
    workMode: "hybrid",
    source: "Indeed",
    sourceUrl: "https://it.indeed.com/viewjob?jk=0000000002",
    postedAt: "2026-11-09T09:30:00+01:00",
    savedAt: "2026-11-10T12:00:00+01:00",
    matchScore: 84,
    matchReasons: [
      "Esperienza su piattaforme self-service per PMI",
      "Prototipazione e collaborazione con sviluppo",
      "Località compatibile con due giorni in ufficio",
    ],
    salary: {
      min: 42000,
      max: 50000,
      currency: "EUR",
      period: "year",
    },
    tags: ["Self-service", "PMI", "Onboarding"],
    description:
      "Northwind aiuta piccole aziende a gestire fatture e pagamenti. Il team di prodotto sta ridisegnando l'onboarding e cerca una persona che lavori a stretto contatto con il supporto clienti.\n\nIl ruolo è ibrido, con base a Milano. Sono previsti incontri periodici con clienti per osservare i flussi reali.",
    requirements: [
      "3–5 anni di esperienza su prodotti digitali",
      "Portfolio con flussi di onboarding o attivazione",
      "Buona capacità di scrittura di microcopy",
      "Familiarità con Figma e prototipi interattivi",
    ],
  },
  {
    id: "job-cobalt",
    title: "Design System Lead",
    company: "Cobalt",
    location: "Remoto",
    workMode: "remote",
    source: "LinkedIn",
    sourceUrl: "https://www.linkedin.com/jobs/view/0000000003",
    postedAt: "2026-11-07T11:15:00+01:00",
    matchScore: 79,
    matchReasons: [
      "Design system mantenuto su quattro prodotti",
      "Esperienza di mentorship",
      "Ruolo completamente da remoto",
    ],
    salary: {
      min: 55000,
      max: 65000,
      currency: "EUR",
      period: "year",
    },
    tags: ["Design system", "Leadership", "Remoto"],
    description:
      "Cobalt sviluppa una piattaforma di analytics per team di marketing. La persona selezionata guiderà il design system e il presidio qualità dell'interfaccia.\n\nIl team è distribuito su tre fusi orari; sono previsti due incontri settimanali sincroni.",
    requirements: [
      "Esperienza nella governance di un design system",
      "Conoscenza di token e componenti accessibili",
      "Capacità di lavorare con team distribuiti",
    ],
  },
  {
    id: "job-meridiana",
    title: "UX Researcher",
    company: "Meridiana",
    location: "Torino",
    workMode: "hybrid",
    source: "Indeed",
    sourceUrl: "https://it.indeed.com/viewjob?jk=0000000004",
    postedAt: "2026-11-05T14:45:00+01:00",
    savedAt: "2026-11-06T08:10:00+01:00",
    matchScore: 74,
    matchReasons: [
      "Ricerca utente e test di usabilità già condotti",
      "Esperienza in team di prodotto strutturati",
    ],
    salary: {
      min: 36000,
      max: 42000,
      currency: "EUR",
      period: "year",
    },
    tags: ["Ricerca", "Test di usabilità", "Servizi pubblici"],
    description:
      "Meridiana progetta servizi digitali per la pubblica amministrazione. Cerchiamo una persona per pianificare e condurre ricerca qualitativa su servizi ad alto impatto.\n\nIl ruolo richiede presenza in sede a Torino per le sessioni con cittadini e stakeholder.",
    requirements: [
      "Esperienza con interviste e test moderati",
      "Capacità di sintesi e restituzione ai team",
      "Conoscenza di base dell'accessibilità",
    ],
  },
  {
    id: "job-lumen",
    title: "Product Designer",
    company: "Studio Lumen",
    location: "Bologna",
    workMode: "on-site",
    source: "LinkedIn",
    sourceUrl: "https://www.linkedin.com/jobs/view/0000000005",
    postedAt: "2026-10-30T10:00:00+01:00",
    matchScore: 68,
    matchReasons: [
      "Esperienza tra studio e prodotto",
      "Competenze di prototipazione e UI",
    ],
    salary: null,
    tags: ["Agenzia", "Brand", "UI"],
    description:
      "Studio Lumen segue identità e prodotti digitali per aziende italiane. La persona selezionata lavorerà su due progetti contemporaneamente, dal concept alla consegna.\n\nÈ un ruolo in presenza, con orario flessibile e studio in centro a Bologna.",
    requirements: [
      "Portfolio con progetti di identità e prodotto",
      "Capacità di presentare il lavoro ai clienti",
      "Autonomia su Figma",
    ],
  },
  {
    id: "job-helios",
    title: "Interaction Designer",
    company: "Helios Health",
    location: "Remoto",
    workMode: "remote",
    source: "Indeed",
    sourceUrl: "https://it.indeed.com/viewjob?jk=0000000006",
    postedAt: "2026-10-28T16:20:00+01:00",
    matchScore: 63,
    matchReasons: [
      "Accessibilità come competenza trasversale",
      "Esperienza su prototipi testabili",
    ],
    salary: {
      min: 45000,
      max: 52000,
      currency: "EUR",
      period: "year",
    },
    tags: ["Health", "Accessibilità", "Remoto"],
    description:
      "Helios Health sviluppa servizi di telemedicina per cliniche private. Il ruolo si concentra sull'interazione nei flussi di prenotazione e follow-up.\n\nIl prodotto è soggetto a requisiti di accessibilità stringenti; il team lavora interamente da remoto.",
    requirements: [
      "Esperienza con interfacce accessibili",
      "Capacità di documentare stati e casi limite",
      "Collaborazione con team di sviluppo",
    ],
  },
];

export const applications: Application[] = [
  {
    id: "app-aurora",
    jobId: "job-aurora",
    company: "Aurora Labs",
    role: "Senior Product Designer",
    status: "draft",
    updatedAt: "2026-11-13T16:25:00+01:00",
    nextAction: "Rivedi 3 modifiche al CV prima di generare la lettera",
    reviewStatus: "not_requested",
    reviewRequestedAt: null,
    reviewerEmail: null,
    events: [
      { at: "2026-11-13T16:25:00+01:00", label: "Proposta di adattamento generata dall'agente CV", actor: "agent" },
      { at: "2026-11-12T19:10:00+01:00", label: "Annuncio salvato dalla ricerca", actor: "user" },
      { at: "2026-11-11T08:05:00+01:00", label: "Annuncio trovato dalla fonte LinkedIn", actor: "agent" },
    ],
  },
  {
    id: "app-northwind",
    jobId: "job-northwind",
    company: "Northwind",
    role: "Product Designer",
    status: "ready",
    updatedAt: "2026-11-11T09:05:00+01:00",
    nextAction: "Rivedi la lettera e invia la candidatura dal sito della fonte",
    reviewStatus: "not_requested",
    reviewRequestedAt: null,
    reviewerEmail: null,
    events: [
      { at: "2026-11-11T09:05:00+01:00", label: "CV adattato approvato", actor: "user" },
      { at: "2026-11-10T18:40:00+01:00", label: "Bozza di lettera generata", actor: "agent" },
      { at: "2026-11-10T18:35:00+01:00", label: "CV adattato creato", actor: "agent" },
    ],
  },
  {
    id: "app-meridiana",
    jobId: "job-meridiana",
    company: "Meridiana",
    role: "UX Researcher",
    status: "submitted_manually",
    updatedAt: "2026-11-06T13:32:00+01:00",
    nextAction: "Nessuna azione: candidatura inviata manualmente il 6 novembre",
    reviewStatus: "requested",
    reviewRequestedAt: "2026-11-06T10:00:00+01:00",
    reviewerEmail: "revisore@applyme.it",
    events: [
      { at: "2026-11-06T13:32:00+01:00", label: "Candidatura segnata come inviata", actor: "user" },
      { at: "2026-11-06T09:15:00+01:00", label: "Lettera approvata", actor: "user" },
      { at: "2026-11-06T08:10:00+01:00", label: "Annuncio salvato dalla ricerca", actor: "user" },
    ],
  },
  {
    id: "app-helios",
    jobId: "job-helios",
    company: "Helios Health",
    role: "Interaction Designer",
    status: "draft",
    updatedAt: "2026-11-09T10:20:00+01:00",
    nextAction: "Decidi se adattare il CV per questo annuncio",
    reviewStatus: "not_requested",
    reviewRequestedAt: null,
    reviewerEmail: null,
    events: [
      { at: "2026-11-09T10:20:00+01:00", label: "Candidatura creata come bozza", actor: "user" },
      { at: "2026-10-28T16:25:00+01:00", label: "Annuncio trovato dalla fonte Indeed", actor: "agent" },
    ],
  },
];

export const changesByJob: Record<string, CvChange[]> = {
  "job-aurora": [
    {
      id: "change-summary",
      section: "Sommario",
      original: "Product designer con 8 anni di esperienza tra studio e prodotto digitale.",
      adapted:
        "Product designer con 8 anni di esperienza in prodotti B2B SaaS e team distribuiti.",
      reason: "L'annuncio chiede esperienza su piattaforme B2B e team tra Milano e Berlino.",
      status: "pending",
    },
    {
      id: "change-aurora",
      section: "Esperienza, Aurora Labs",
      original:
        "Guidato il redesign dell'area clienti, con ricerca utente e test di usabilità.",
      adapted:
        "Guidato il redesign dell'area clienti B2B, con ricerca utente, test di usabilità e allineamento con 3 team di prodotto.",
      reason: "La fonte cita collaborazione cross-team e clienti enterprise.",
      status: "pending",
    },
    {
      id: "change-northwind",
      section: "Esperienza, Northwind Studio",
      original: "Progettato siti e identità per clienti locali.",
      adapted: "Progettato piattaforme self-service e identità per clienti PMI.",
      reason: "Rende visibile l'esperienza su prodotti self-service.",
      status: "pending",
    },
    {
      id: "change-skills",
      section: "Competenze",
      original: "Figma, design system, ricerca utente, prototipazione.",
      adapted: "Figma, design system, ricerca utente, prototipazione, accessibilità WCAG 2.2.",
      reason: "Requisito esplicito nell'annuncio.",
      status: "accepted",
    },
  ],
  "job-northwind": [],
  "job-helios": [],
};

export const letters: Record<string, LetterView> = {
  "job-northwind": {
    jobId: "job-northwind",
    tone: "professionale",
    status: "draft",
    updatedAt: "2026-11-10T18:40:00+01:00",
    isMock: true,
    content: `Gentile team di Northwind,

mi chiamo Giulia Ferrari e lavoro come product designer da otto anni, tra studio e prodotto digitale. Seguo il vostro lavoro sull'onboarding per le piccole imprese e vorrei portare la mia esperienza sui flussi self-service.

In Northwind Studio ho progettato piattaforme self-service per clienti PMI, occupandomi di onboarding, assistenza e collaborazione con lo sviluppo sui componenti. In Aurora Labs ho poi lavorato su un design system adottato da quattro prodotti, con ricerca utente e test di usabilità.

Credo che il punto di partenza sia osservare come le piccole aziende usano davvero il prodotto: mi piacerebbe contribuire alla scoperta dei bisogni, alla scrittura dei microcopy e alla verifica delle soluzioni con le persone giuste.

Resto a disposizione per un colloquio e per condividere il portfolio.

Un saluto,
Giulia Ferrari`,
  },
  "job-aurora": {
    jobId: "job-aurora",
    tone: "professionale",
    status: "draft",
    updatedAt: "2026-11-13T16:30:00+01:00",
    isMock: true,
    content: `Gentile team di Aurora Labs,

mi chiamo Giulia Ferrari, product designer con otto anni di esperienza. Il ruolo di Senior Product Designer mi interessa per due motivi: l'area clienti B2B e il design system condiviso da quattro prodotti.

In Aurora Labs ho guidato il redesign dell'area clienti con ricerca utente e test di usabilità, lavorando con tre team di prodotto. Ho anche mantenuto il design system e seguito due designer junior.

Prima di candidarmi vorrei capire come misurate l'adozione del design system e quali team partecipano alle decisioni. Sono disponibile per un confronto e posso condividere i casi del portfolio.

Un saluto,
Giulia Ferrari`,
  },
};

export const sourceOptions: SourceOption[] = [
  {
    id: "adzuna",
    name: "Adzuna",
    description: "Motore di ricerca con archivio italiano (country=it).",
    note: "Chiave gratuita self-service, da inserire in ADZUNA_APP_ID e ADZUNA_APP_KEY.",
    enabled: true,
  },
  {
    id: "jooble",
    name: "Jooble",
    description: "Bacheca di annunci italiani con contratto e località.",
    note: "Chiave regionale del dominio it.jooble.org, 100 richieste al giorno.",
    enabled: true,
  },
  {
    id: "careerjet",
    name: "Careerjet",
    description: "Aggregatore con locale it_IT e annunci per città.",
    note: "Richiede l'affid del conto partner (CAREERJET_AFFID).",
    enabled: true,
  },
  {
    id: "jobicy",
    name: "Jobicy",
    description: "Posizioni remote aperte a candidati in Italia.",
    note: "Nessuna chiave: filtro geo=italy lato API.",
    enabled: true,
  },
  {
    id: "remotive",
    name: "Remotive",
    description: "Annunci da remoto da aziende che assumono in Europa.",
    note: "Attribuzione e link all'annuncio originale.",
    enabled: true,
  },
  {
    id: "inpa",
    name: "inPA",
    description: "Concorsi e selezioni della Pubblica Amministrazione.",
    note: "Nessuna chiave: REST pubblica del portale inPA.",
    enabled: true,
  },
];

export const savedFilters: SavedFilter[] = [
  {
    id: "filter-design-system",
    label: "Design system, da remoto",
    filters: { query: "design system", sources: ["LinkedIn", "Indeed"], location: "Tutte", remoteOnly: true },
  },
  {
    id: "filter-product-milano",
    label: "Product designer, Milano",
    filters: { query: "product designer", sources: ["LinkedIn", "Indeed"], location: "Milano", remoteOnly: false },
  },
];
