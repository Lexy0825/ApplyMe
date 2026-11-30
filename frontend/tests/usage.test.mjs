/**
 * Contract tests for the usage helpers: search and send are limited per day,
 * tailoring and letter share the monthly AI credit pool, and a missing response
 * never blocks the UI.
 */

import assert from "node:assert/strict";
import test from "node:test";

import {
  creditsRemaining,
  dailyRemaining,
  isCreditKind,
  isDailyLimited,
  remaining,
  usageAllowsKind,
} from "../src/lib/usage.ts";

const base = {
  plan: "free",
  period: { month: "2026-11", resets_at: "2026-12-01T00:00:00Z" },
  items: [
    { kind: "search", used: 500, limit: 0, daily_used: 199, daily_limit: 200 },
    { kind: "send", used: 3, limit: 0, daily_used: 10, daily_limit: 10 },
    { kind: "tailoring", used: 2, limit: 0, daily_used: 2, daily_limit: 0 },
    { kind: "letter", used: 0, limit: 0, daily_used: 0, daily_limit: 0 },
  ],
};

const withCredits = (used) => ({
  ...base,
  credits: { used, limit: 3, resets_at: "2026-12-01T00:00:00Z" },
});

test("search and send are daily-limited, tailoring and letter use credits", () => {
  assert.equal(isDailyLimited("search"), true);
  assert.equal(isDailyLimited("send"), true);
  assert.equal(isCreditKind("tailoring"), true);
  assert.equal(isCreditKind("letter"), true);
  assert.equal(isCreditKind("search"), false);
});

test("a monthly limit of 0 does not count as exhausted", () => {
  const search = base.items[0];
  assert.equal(remaining(search), 0);
  assert.equal(dailyRemaining(search), 1);
  assert.equal(usageAllowsKind(withCredits(0), "search"), true);
});

test("exhausted daily cap blocks send even with no monthly limit", () => {
  assert.equal(usageAllowsKind(withCredits(0), "send"), false);
});

test("tailoring and letter share the same credit pool", () => {
  const usage = withCredits(2);
  assert.equal(creditsRemaining(usage), 1);
  assert.equal(usageAllowsKind(usage, "tailoring"), true);
  assert.equal(usageAllowsKind(usage, "letter"), true);

  const exhausted = withCredits(3);
  assert.equal(creditsRemaining(exhausted), 0);
  assert.equal(usageAllowsKind(exhausted, "tailoring"), false);
  assert.equal(usageAllowsKind(exhausted, "letter"), false);
});

test("without a credits field the credit tools are not blocked", () => {
  assert.equal(creditsRemaining(base), null);
  assert.equal(usageAllowsKind(base, "tailoring"), true);
});

test("a missing usage payload never blocks the action", () => {
  assert.equal(usageAllowsKind(null, "search"), true);
  assert.equal(usageAllowsKind(undefined, "tailoring"), true);
});
