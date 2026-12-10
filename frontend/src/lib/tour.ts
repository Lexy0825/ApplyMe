/**
 * When the first-visit tour should start.
 *
 * Pure data, no DOM: `TourHost` calls it, and `tests/tour.test.mjs` covers the
 * first/second visit, the cookie-banner wait and the routes where the tour must
 * stay out of the way. Keeping the rule here means the trigger can be checked
 * without rendering React.
 */

export type TourMode = "landing" | "app";

export interface TourContext {
  hasSession: boolean;
  pathname: string;
  /** The cookie banner has an answer: the tour must never cover the choice. */
  cookieReady: boolean;
}

/** Onboarding and login: a tour here would cover the action it explains. */
const APP_SKIP_PATHS = new Set(["/benvenuto", "/accedi"]);

/**
 * Link aperti da fuori (questionario del candidato, esercitazione): il tour
 * porterebbe altrove e perderebbe la pagina. Chi apre il link deve rispondere.
 */
const APP_SKIP_PREFIXES = ["/questionario/", "/esercitati/"];

export function pendingTourMode({
  hasSession,
  pathname,
  cookieReady,
}: TourContext): TourMode | null {
  if (!cookieReady) return null;
  if (!hasSession) return pathname === "/" ? "landing" : null;
  if (APP_SKIP_PATHS.has(pathname)) return null;
  if (APP_SKIP_PREFIXES.some((prefix) => pathname.startsWith(prefix))) return null;
  return "app";
}

/** The mode to open now, or `null` when it was already seen. */
export function tourToAutoStart(
  context: TourContext,
  hasSeen: (mode: TourMode) => boolean,
): TourMode | null {
  const mode = pendingTourMode(context);
  return mode && !hasSeen(mode) ? mode : null;
}
