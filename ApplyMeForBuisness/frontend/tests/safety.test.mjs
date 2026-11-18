/**
 * Contract tests for the business portal's URL helpers.
 *
 * Run with `npm test` (Node's built-in runner; Node strips the TypeScript
 * types, so no test dependency is added).
 */

import assert from "node:assert/strict";
import test from "node:test";

import { safeExternalUrl, safeInternalPath } from "../src/lib/safety.ts";

test("safeExternalUrl keeps absolute http(s) links", () => {
  // URL normalization adds the root path: the protocol and host are unchanged.
  assert.equal(safeExternalUrl("https://example.com"), "https://example.com/");
  assert.equal(safeExternalUrl("http://example.com/path"), "http://example.com/path");
});

test("safeExternalUrl rejects executable schemes and credentials", () => {
  for (const value of [
    "javascript:alert(1)",
    "data:text/html,<script>alert(1)</script>",
    "https://user:password@example.com",
    "ftp://example.com",
    "//evil.example",
    "",
    null,
  ]) {
    assert.equal(safeExternalUrl(value), null, `accepted: ${String(value)}`);
  }
});

test("safeInternalPath only allows same-origin paths", () => {
  assert.equal(safeInternalPath("/dashboard"), "/dashboard");
  assert.equal(safeInternalPath("//evil.example"), "/dashboard");
  assert.equal(safeInternalPath("/\\evil.example"), "/dashboard");
  assert.equal(safeInternalPath(undefined), "/dashboard");
});
