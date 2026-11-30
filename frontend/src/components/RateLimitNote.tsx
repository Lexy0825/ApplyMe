import { Note } from "./Note";
import { isRateLimited, isRateLimitMessage, RATE_LIMIT_MESSAGE } from "../lib/errors";

/**
 * Errore 429 riutilizzabile: ricerca, generazione AI e invio passano da qui,
 * così il messaggio è identico ovunque. Non renderizza nulla per altri errori.
 * Accetta l'eccezione (con lo stato HTTP) oppure il messaggio già normalizzato.
 */
export function RateLimitNote({
  cause,
  message,
}: {
  cause?: unknown;
  message?: string | null;
}) {
  if (!isRateLimited(cause) && !isRateLimitMessage(message)) return null;
  return (
    <Note tone="info" title="Limite raggiunto">
      {RATE_LIMIT_MESSAGE}
    </Note>
  );
}
