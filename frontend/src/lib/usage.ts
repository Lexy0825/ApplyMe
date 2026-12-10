/** Quote d'uso del piano beta, come le restituisce `GET /v1/usage`. */

export const USAGE_KINDS = ["profile", "search", "tailoring", "letter", "send"] as const;

export type UsageKind = (typeof USAGE_KINDS)[number];

export interface UsageItem {
  kind: UsageKind;
  used: number;
  limit: number;
  daily_used: number;
  daily_limit: number;
}

export interface UsagePeriod {
  month: string;
  resets_at: string;
}

/** Pool mensile di crediti AI condiviso da tailoring e lettera. */
export interface UsageCredits {
  used: number;
  limit: number;
  resets_at: string;
}

export interface UsageResponse {
  plan: string;
  period: UsagePeriod;
  /** Assente solo con un backend precedente ai crediti: in quel caso non blocca. */
  credits?: UsageCredits;
  items: UsageItem[];
}

/** Etichette allineate ai passi reali del prodotto. */
export const USAGE_LABELS: Record<UsageKind, string> = {
  profile: "Profili importati dal CV",
  search: "Ricerche di annunci",
  tailoring: "Adattamenti del CV",
  letter: "Lettere di presentazione",
  send: "Invii di candidature",
};

/** Testo per il pulsante disabilitato: "3 adattamenti del CV". */
export function usageNoun(kind: UsageKind, count: number): string {
  const one = count === 1;
  switch (kind) {
    case "profile":
      return one ? "profilo importato" : "profili importati";
    case "search":
      return one ? "ricerca" : "ricerche";
    case "tailoring":
      return one ? "adattamento del CV" : "adattamenti del CV";
    case "letter":
      return one ? "lettera" : "lettere";
    case "send":
      return one ? "invio" : "invii";
  }
}

export function findUsage(
  usage: UsageResponse | null | undefined,
  kind: UsageKind,
): UsageItem | null {
  return usage?.items.find((item) => item.kind === kind) ?? null;
}

export function remaining(item: UsageItem): number {
  return Math.max(0, item.limit - item.used);
}

/**
 * Ricerca e invio sono gratuiti: non hanno un tetto mensile legato al piano,
 * solo il tetto giornaliero anti-abuso. Il resto usa i crediti/quote mensili.
 */
export function isDailyLimited(kind: UsageKind): boolean {
  return kind === "search" || kind === "send";
}

export function dailyRemaining(item: UsageItem): number {
  return Math.max(0, item.daily_limit - item.daily_used);
}

/** Tailoring e lettera consumano lo stesso pool di crediti AI. */
export function isCreditKind(kind: UsageKind): boolean {
  return kind === "tailoring" || kind === "letter";
}

/**
 * Il piano include un pool di crediti?
 *
 * `false` significa che il piano non prevede crediti (Free): non è un pool
 * esaurito, quindi non ha senso dire "si azzerano il primo del mese". `null`
 * arriva da un backend che non espone ancora i crediti.
 */
export function creditsIncluded(
  usage: UsageResponse | null | undefined,
): boolean | null {
  const credits = usage?.credits;
  if (!credits) return null;
  return credits.limit > 0;
}

/** Crediti residui, o null se il backend non li espone ancora. */
export function creditsRemaining(
  usage: UsageResponse | null | undefined,
): number | null {
  const credits = usage?.credits;
  if (!credits) return null;
  return Math.max(0, credits.limit - credits.used);
}

/** true/false: se l'operazione può partire secondo i limiti correnti. */
export function usageAllowsKind(
  usage: UsageResponse | null | undefined,
  kind: UsageKind,
): boolean {
  const item = findUsage(usage, kind);
  if (!item) return true;
  if (isCreditKind(kind)) {
    const left = creditsRemaining(usage);
    return left === null || left > 0;
  }
  if (isDailyLimited(kind)) {
    return item.daily_limit <= 0 || dailyRemaining(item) > 0;
  }
  return remaining(item) > 0;
}

const dateFormat = new Intl.DateTimeFormat("it-IT", {
  day: "numeric",
  month: "long",
  year: "numeric",
});

/** "1° dicembre 2026" da un ISO; stringa vuota se la data non è valida. */
export function formatResetDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return dateFormat.format(date);
}

/** Riga unica usata nei riquadri: "12 di 20 usati, si azzera il 1° dicembre". */
export function usageSummary(item: UsageItem, resetsAt?: string): string {
  const reset = formatResetDate(resetsAt);
  const base = `${item.used} di ${item.limit} usati`;
  return reset ? `${base} · si azzera il ${reset}` : base;
}

/** Messaggio quando il limite è raggiunto: spiega perché e quando riparte. */
export function limitReachedMessage(
  kind: UsageKind,
  item: UsageItem,
  resetsAt?: string,
  credits?: UsageCredits,
): string {
  if (isCreditKind(kind)) {
    // Tailoring e lettera non hanno una quota mensile propria: il tetto è il
    // pool di crediti AI, non `item.limit` (che vale 0).
    const creditLimit = credits?.limit ?? item.limit;
    if (creditLimit <= 0) {
      return `Il tuo piano non include crediti AI: ${usageNoun(
        kind,
        1,
      )} richiede un piano a pagamento. Ricerca e invio restano gratuiti.`;
    }
    const reset = formatResetDate(resetsAt);
    return `Hai finito i crediti AI di questo mese. Si azzerano il 1° del mese${
      reset ? ` (${reset})` : ""
    }. Ricerca e invio restano gratuiti.`;
  }
  if (isDailyLimited(kind)) {
    return `Hai raggiunto il limite giornaliero di ${item.daily_limit} ${usageNoun(
      kind,
      item.daily_limit,
    )}. Il contatore riparte domani: ricerca e invio restano gratuiti.`;
  }
  const reset = formatResetDate(resetsAt);
  const when = reset ? ` Il contatore si azzera il ${reset}.` : "";
  return `Hai raggiunto il limite di ${item.limit} ${usageNoun(kind, item.limit)} previsto per la beta gratuita.${when}`;
}
