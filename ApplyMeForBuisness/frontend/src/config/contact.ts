/**
 * Indirizzi mostrati sulla home del portale. Si cambiano da variabili
 * d'ambiente (`VITE_SALES_EMAIL`) senza toccare il codice.
 * Restano link `mailto:`: nessuna email parte dal sito.
 */
export const SALES_EMAIL =
  (import.meta.env.VITE_SALES_EMAIL as string | undefined)?.trim() || "business@example.com";

/** Link `mailto:` con oggetto già scritto. */
export function mailto(email: string, subject: string, body?: string): string {
  const query = new URLSearchParams({ subject });
  if (body) query.set("body", body);
  return `mailto:${email}?${query.toString()}`;
}
