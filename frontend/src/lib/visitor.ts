/**
 * Anonymous, local-only visitor identity and tour completion.
 *
 * A browser cannot read a MAC address and an IP address is shared, dynamic and
 * personal data. We therefore use a random UUID kept in localStorage only:
 * no request is made, no IP is stored and no cross-site profile exists.
 */

const VISITOR_KEY = "applyme:visitor:v1";
/**
 * Un solo flag locale per il tutorial, `applyme:tour:v1`, con un oggetto che
 * ricorda quali percorsi sono già stati visti (landing e app).
 */
export const TOUR_KEY = "applyme:tour:v1";
export const TOUR_RESTART_EVENT = "applyme:tour-restart";
export const TOUR_SEEN_EVENT = "applyme:tour-seen";

type TourState = Record<string, true>;

function storage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export function getVisitorId(): string {
  const store = storage();
  if (!store) return "anonymous";
  try {
    const current = store.getItem(VISITOR_KEY);
    if (current) return current;
    const next =
      typeof crypto.randomUUID === "function"
        ? crypto.randomUUID()
        : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
    store.setItem(VISITOR_KEY, next);
    return next;
  } catch {
    return "anonymous";
  }
}

function readTourState(): TourState {
  const store = storage();
  if (!store) return {};
  try {
    const raw = store.getItem(TOUR_KEY);
    if (!raw) return {};
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return {};
    const state: TourState = {};
    for (const [name, value] of Object.entries(parsed as Record<string, unknown>)) {
      if (value === true) state[name] = true;
    }
    return state;
  } catch {
    return {};
  }
}

function writeTourState(state: TourState): void {
  const store = storage();
  if (!store) return;
  try {
    if (Object.keys(state).length === 0) store.removeItem(TOUR_KEY);
    else store.setItem(TOUR_KEY, JSON.stringify(state));
  } catch {
    /* Storage bloccato: il tour può riapparire, ma l'app non deve rompersi. */
  }
}

export function hasSeenTour(name: string): boolean {
  return readTourState()[name] === true;
}

export function markTourSeen(name: string): void {
  const state = readTourState();
  state[name] = true;
  writeTourState(state);
  window.dispatchEvent(new Event(TOUR_SEEN_EVENT));
}

/** Senza `name` cancella tutto lo stato; con `name` solo quel percorso. */
export function resetTour(name?: string): void {
  if (!name) {
    writeTourState({});
    return;
  }
  const state = readTourState();
  delete state[name];
  writeTourState(state);
}
