/**
 * Contract tests for the URL helpers used by rendered links and redirects.
 *
 * Run with `npm test` (Node's built-in runner; Node strips the TypeScript
 * types, so no test dependency is added).
 */

import assert from "node:assert/strict";
import test from "node:test";

import { safeExternalUrl, safeInternalPath } from "../src/lib/safety.ts";

test("safeExternalUrl keeps absolute http(s) links", () => {
  assert.equal(safeExternalUrl("https://example.com/cv"), "https://example.com/cv");
  assert.equal(safeExternalUrl("http://example.com/a?b=1"), "http://example.com/a?b=1");
  assert.equal(safeExternalUrl("  https://example.com/cv  "), "https://example.com/cv");
});

test("safeExternalUrl rejects anything that would execute or leak credentials", () => {
  for (const value of [
    "javascript:alert(1)",
    "JavaScript:alert(document.cookie)",
    "data:text/html;base64,PHNjcmlwdD4=",
    "vbscript:msgbox(1)",
    "file:///etc/passwd",
    "ftp://example.com/cv.pdf",
    "https://user:password@example.com/cv",
    "//evil.example/cv",
    "not a url",
    "",
    null,
    undefined,
  ]) {
    assert.equal(safeExternalUrl(value), null, `accepted: ${String(value)}`);
  }
});

test("safeInternalPath accepts same-origin paths only", () => {
  assert.equal(safeInternalPath("/profilo"), "/profilo");
  assert.equal(safeInternalPath("/ricerca?q=python"), "/ricerca?q=python");
  assert.equal(safeInternalPath("  /impostazioni  "), "/impostazioni");
});

test("safeInternalPath rejects protocol-relative and backslash redirects", () => {
  assert.equal(safeInternalPath("//evil.example"), "/profilo");
  assert.equal(safeInternalPath("/\\evil.example"), "/profilo");
  assert.equal(safeInternalPath("https://evil.example"), "/profilo");
  assert.equal(safeInternalPath("profilo"), "/profilo");
  assert.equal(safeInternalPath(undefined), "/profilo");
  assert.equal(safeInternalPath({ path: "/profilo" }), "/profilo");
});

test("safeInternalPath lets the caller choose the fallback", () => {
  assert.equal(safeInternalPath("//evil.example", "/impostazioni"), "/impostazioni");
});
