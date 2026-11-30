/**
 * Contract tests for the usage helpers: search and send are limited per day,
 * tailoring and letter per month, and a missing response never blocks the UI.
 */

import assert from "node:assert/strict";
import test from "node:test";

import {
  dailyRemaining,
  isDailyLimited,
  remaining,
  usageAllowsKind,
} from "../src/lib/usage.ts";

const usage = {
  plan: "free",
  period: { month: "2026-11", resets_at: "2026-12-01T00:00:00Z" },
  credits: { used: 1, limit: 3, resets_at: "2026-12-01T00:00:00Z" },
  items: [
    { kind: "search", used: 500, limit: 0, daily_used: 199, daily_limit: 200 },
    { kind: "send", used: 3, limit: 0, daily_used: 10, daily_limit: 10 },
    { kind: "tailoring", used: 20, limit: 20, daily_used: 5, daily_limit: 10 },
    { kind: "letter", used: 0, limit: 20, daily_used: 0, daily_limit: 10 },
  ],
};

test("search and send are daily-limited, tailoring and letter are not", () => {
  assert.equal(isDailyLimited("search"), true);
  assert.equal(isDailyLimited("send"), true);
  assert.equal(isDailyLimited("tailoring"), false);
  assert.equal(isDailyLimited("letter"), false);
});

test("a monthly limit of 0 does not count as exhausted", () => {
  const search = usage.items[0];
  assert.equal(remaining(search), 0);
  assert.equal(dailyRemaining(search), 1);
  assert.equal(usageAllowsKind(usage, "search"), true);
});

test("exhausted daily cap blocks send even with no monthly limit", () => {
  assert.equal(usageAllowsKind(usage, "send"), false);
});

test("exhausted monthly quota blocks tailoring but not letter", () => {
  assert.equal(usageAllowsKind(usage, "tailoring"), false);
  assert.equal(usageAllowsKind(usage, "letter"), true);
});

test("a missing usage payload never blocks the action", () => {
  assert.equal(usageAllowsKind(null, "search"), true);
  assert.equal(usageAllowsKind(undefined, "tailoring"), true);
});
