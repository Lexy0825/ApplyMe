/**
 * Anonymous, local-only visitor identity and tour completion.
 *
 * A browser cannot read a MAC address and an IP address is shared, dynamic and
 * personal data. We therefore use a random UUID kept in localStorage only:
 * no request is made, no IP is stored and no cross-site profile exists.
 */

const VISITOR_KEY = "applyme:visitor:v1";
const TOUR_PREFIX = "applyme:tour:";
export const TOUR_RESTART_EVENT = "applyme:tour-restart";
export const TOUR_SEEN_EVENT = "applyme:tour-seen";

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

export function hasSeenTour(name: string): boolean {
  try {
    return storage()?.getItem(`${TOUR_PREFIX}${name}:v1`) === "1";
  } catch {
    return false;
  }
}

export function markTourSeen(name: string): void {
  try {
    storage()?.setItem(`${TOUR_PREFIX}${name}:v1`, "1");
  } catch {
    /* Storage blocked: the tour may reappear, but the app must not crash. */
  }
  window.dispatchEvent(new Event(TOUR_SEEN_EVENT));
}

export function resetTour(name: string): void {
  try {
    storage()?.removeItem(`${TOUR_PREFIX}${name}:v1`);
  } catch {
    /* Nothing else to do. */
  }
}
