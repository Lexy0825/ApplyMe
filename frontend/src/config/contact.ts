/**
 * Indirizzi mostrati sulla home. Si cambiano da variabili d'ambiente
 * (`VITE_SUPPORT_EMAIL`, `VITE_SALES_EMAIL`) senza toccare il codice.
 * Restano link `mailto:`: nessuna email parte dal sito.
 */
export const SUPPORT_EMAIL =
  (import.meta.env.VITE_SUPPORT_EMAIL as string | undefined)?.trim() || "ciao@example.com";

export const SALES_EMAIL =
  (import.meta.env.VITE_SALES_EMAIL as string | undefined)?.trim() || "business@example.com";

/** Link `mailto:` con oggetto già scritto. */
export function mailto(email: string, subject: string): string {
  return `mailto:${email}?subject=${encodeURIComponent(subject)}`;
}
