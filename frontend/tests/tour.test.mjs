/**
 * The first-visit tour: anonymous identity, the local flag and the trigger.
 *
 * Node has no DOM, so this file installs a minimal `window` (map-backed
 * localStorage + EventTarget-ish dispatch) before importing the modules that
 * read it. The browser flow itself is exercised separately (Esc, Salta,
 * "Rivedi il tutorial") because that needs a real DOM.
 */

import assert from "node:assert/strict";
import test from "node:test";

const cells = new Map();
const events = [];

globalThis.window = {
  localStorage: {
    getItem: (key) => (cells.has(key) ? cells.get(key) : null),
    setItem: (key, value) => cells.set(key, String(value)),
    removeItem: (key) => cells.delete(key),
  },
  dispatchEvent: (event) => {
    events.push(event.type);
    return true;
  },
};

// Fail loudly if the tour ever tries to identify the visitor over the network.
let networkCalls = 0;
globalThis.fetch = () => {
  networkCalls += 1;
  throw new Error("the tour must not make network requests");
};

const { getVisitorId, hasSeenTour, markTourSeen, resetTour, TOUR_KEY } = await import(
  "../src/lib/visitor.ts"
);
const { pendingTourMode, tourToAutoStart } = await import("../src/lib/tour.ts");

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

test("the visitor id is a random UUID kept in localStorage", () => {
  const first = getVisitorId();
  const second = getVisitorId();

  assert.match(first, UUID);
  assert.equal(second, first, "the id must stay stable for the same browser");
  assert.equal(cells.get("applyme:visitor:v1"), first);
  assert.equal(networkCalls, 0, "no request is made to identify the visitor");
});

test("a fresh browser has not seen the tour", () => {
  cells.clear();

  assert.equal(hasSeenTour("landing"), false);
  assert.equal(hasSeenTour("app"), false);
});

test("marking a tour seen persists one flag for that mode only", () => {
  cells.clear();
  events.length = 0;

  markTourSeen("landing");

  assert.equal(hasSeenTour("landing"), true);
  assert.equal(hasSeenTour("app"), false);
  assert.deepEqual(JSON.parse(cells.get(TOUR_KEY)), { landing: true });
  assert.equal(TOUR_KEY, "applyme:tour:v1");
  assert.deepEqual(events, ["applyme:tour-seen"]);
});

test("resetTour clears one mode, or everything without arguments", () => {
  cells.clear();
  markTourSeen("landing");
  markTourSeen("app");

  resetTour("app");
  assert.equal(hasSeenTour("app"), false);
  assert.equal(hasSeenTour("landing"), true);

  resetTour();
  assert.equal(hasSeenTour("landing"), false);
  assert.equal(cells.has(TOUR_KEY), false, "empty state is removed, not left behind");
});

test("an anonymous visitor on the landing page gets the landing tour", () => {
  const mode = pendingTourMode({ hasSession: false, pathname: "/", cookieReady: true });

  assert.equal(mode, "landing");
});

test("the tour waits for the cookie choice and stays off other public pages", () => {
  assert.equal(
    pendingTourMode({ hasSession: false, pathname: "/", cookieReady: false }),
    null,
    "the banner is still open",
  );
  assert.equal(pendingTourMode({ hasSession: false, pathname: "/accedi", cookieReady: true }), null);
  assert.equal(
    pendingTourMode({ hasSession: false, pathname: "/iscriviti", cookieReady: true }),
    null,
  );
});

test("a signed-in visitor gets the app tour, but not over onboarding or login", () => {
  assert.equal(
    pendingTourMode({ hasSession: true, pathname: "/profilo", cookieReady: true }),
    "app",
  );
  assert.equal(pendingTourMode({ hasSession: true, pathname: "/benvenuto", cookieReady: true }), null);
  assert.equal(pendingTourMode({ hasSession: true, pathname: "/accedi", cookieReady: true }), null);
  assert.equal(
    pendingTourMode({ hasSession: true, pathname: "/profilo", cookieReady: false }),
    null,
  );
});

test("the app tour stays off the links opened from outside", () => {
  // Chi apre il questionario o l'esercitazione deve vedere quella pagina, non
  // essere portato su /profilo dal primo passo del tour.
  assert.equal(
    pendingTourMode({ hasSession: true, pathname: "/questionario/abc123", cookieReady: true }),
    null,
  );
  assert.equal(
    pendingTourMode({ hasSession: true, pathname: "/esercitati/job-1", cookieReady: true }),
    null,
  );
  assert.equal(
    pendingTourMode({ hasSession: true, pathname: "/profilo", cookieReady: true }),
    "app",
  );
});

test("the landing tour opens on the first visit and not on the second", () => {
  cells.clear();
  const context = { hasSession: false, pathname: "/", cookieReady: true };

  const firstVisit = tourToAutoStart(context, hasSeenTour);
  assert.equal(firstVisit, "landing");

  // Closing with Esc or "Salta" is exactly `markTourSeen(mode)`.
  markTourSeen(firstVisit);
  assert.equal(tourToAutoStart(context, hasSeenTour), null, "a reload must not reopen it");
});

test("the app tour opens on the first visit after login and not again", () => {
  cells.clear();
  const context = { hasSession: true, pathname: "/profilo", cookieReady: true };

  assert.equal(tourToAutoStart(context, hasSeenTour), "app");
  markTourSeen("app");
  assert.equal(tourToAutoStart(context, hasSeenTour), null);
});

test("two modes are tracked independently", () => {
  cells.clear();

  markTourSeen("landing");

  assert.equal(
    tourToAutoStart({ hasSession: true, pathname: "/ricerca", cookieReady: true }, hasSeenTour),
    "app",
    "seeing the landing tour must not hide the app tour",
  );
});
