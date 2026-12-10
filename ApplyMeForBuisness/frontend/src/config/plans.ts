/**
 * Piani B2B condivisi tra la pagina prezzi e la landing. Le leve sono nello
 * stesso ordine delle colonne di `business_entitlements`: posizioni,
 * candidature per run, run, contatti, reclutatori. Questionari e integrazioni
 * non esistono nel backend.
 */
export const ROW_LABELS = [
  "Posizioni aperte",
  "Candidature per run",
  "Run al mese",
  "Contatti al mese",
  "Recruiter",
] as const;

export interface Plan {
  id: string;
  name: string;
  price: string;
  cadence: string;
  target: string;
  summary: string;
  /** Un valore per ogni voce di ROW_LABELS, nello stesso ordine. */
  limits: string[];
  highlight?: boolean;
  cta: string;
  to: string;
}

export const PLANS: Plan[] = [
  {
    id: "starter",
    name: "Starter",
    price: "49 €",
    cadence: "al mese · IVA esclusa",
    target: "Piccole imprese",
    summary: "Poche posizioni l'anno, gestite da una persona: una shortlist ordinata invece di cento CV.",
    limits: ["3", "50", "20", "40", "2"],
    cta: "Richiedi accesso",
    to: "/iscriviti",
  },
  {
    id: "professional",
    name: "Professional",
    price: "149 €",
    cadence: "al mese · IVA esclusa",
    target: "PMI con recruiting ricorrente",
    summary: "Più ruoli aperti in contemporanea e una selezione che ricomincia ogni mese.",
    limits: ["10", "100", "60", "150", "5"],
    highlight: true,
    cta: "Richiedi accesso",
    to: "/iscriviti",
  },
  {
    id: "business",
    name: "Business",
    price: "299 €",
    cadence: "al mese · IVA esclusa",
    target: "Aziende con più selezioni",
    summary: "Volumi alti, più recruiter sullo stesso portale e molte run ogni mese.",
    limits: ["25", "250", "120", "400", "15"],
    cta: "Richiedi accesso",
    to: "/iscriviti",
  },
  {
    id: "enterprise",
    name: "Enterprise",
    price: "Su preventivo",
    cadence: "contratto annuale",
    target: "Organizzazioni strutturate",
    summary: "Più sedi e più team, con volumi che cambiano mese per mese: i limiti si scrivono nel contratto.",
    limits: ["Su misura", "Su misura", "Su misura", "Su misura", "Su misura"],
    cta: "Parla con noi",
    to: "mailto:business@example.com?subject=Preventivo%20Enterprise%20ApplyMe",
  },
];
