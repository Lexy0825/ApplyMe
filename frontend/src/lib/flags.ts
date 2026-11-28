/**
 * Funzioni ancora incomplete: restano spente salvo richiesta esplicita in build
 * (`VITE_BILLING_ENABLED=true`, `VITE_REVIEW_ENABLED=true`). Un valore diverso
 * da "true" è spento: nessuna sorpresa con variabili vuote o scritte male.
 */
function enabled(value: unknown): boolean {
  return value === "true";
}

/** Piani a pagamento: non esistono ancora, quindi non vanno promessi. */
export const BILLING_ENABLED = enabled(import.meta.env.VITE_BILLING_ENABLED);

/** Revisione finale manuale di un revisore umano. */
export const REVIEW_ENABLED = enabled(import.meta.env.VITE_REVIEW_ENABLED);
