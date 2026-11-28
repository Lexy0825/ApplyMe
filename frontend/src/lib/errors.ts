/** Messaggi d'errore leggibili, condivisi dai flussi ricerca, AI e invio. */

export const RATE_LIMIT_MESSAGE =
  "Hai raggiunto il limite di richieste. Riprova più tardi: i limiti proteggono il servizio e la tua casella email.";

interface StatusLike {
  status?: number;
}

function statusOf(cause: unknown): number | null {
  if (typeof cause !== "object" || cause === null) return null;
  const status = (cause as StatusLike).status;
  return typeof status === "number" ? status : null;
}

export function isRateLimited(cause: unknown): boolean {
  return statusOf(cause) === 429;
}

/**
 * `useAsync` restituisce il messaggio già normalizzato, senza lo stato HTTP:
 * questo riconosce i testi con cui il backend annuncia un limite.
 */
export function isRateLimitMessage(message: string | null | undefined): boolean {
  if (!message) return false;
  return /limite (di|raggiunto)|troppe richieste|troppi tentativi|riprova pi[ùu] tardi/i.test(
    message,
  );
}

/** Messaggio da mostrare: il 429 ha sempre lo stesso testo, ovunque accada. */
export function describeFailure(cause: unknown, fallback: string): string {
  if (isRateLimited(cause)) return RATE_LIMIT_MESSAGE;
  if (cause instanceof Error && cause.message.trim()) return cause.message;
  return fallback;
}

/** Codice stabile dell'errore backend (`quota_exceeded`, `purge_incomplete`, …). */
export function errorCode(cause: unknown): string | null {
  if (typeof cause !== "object" || cause === null) return null;
  const code = (cause as { code?: unknown }).code;
  return typeof code === "string" ? code : null;
}

/** Dettagli strutturati dell'errore backend, quando ci sono. */
export function errorDetails(cause: unknown): Record<string, unknown> | null {
  if (typeof cause !== "object" || cause === null) return null;
  const details = (cause as { details?: unknown }).details;
  return typeof details === "object" && details !== null
    ? (details as Record<string, unknown>)
    : null;
}
