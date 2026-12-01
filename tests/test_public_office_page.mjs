import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

const html = fs.readFileSync(new URL("../public/office.html", import.meta.url), "utf8");

test("public office renders isometric department zones", () => {
  assert.match(html, /class="isometric-scene"/);
  assert.match(html, /RISET &amp; STRATEGI|RISET & STRATEGI/);
  assert.match(html, /STUDIO PRODUKSI/);
  assert.match(html, /QUALITY CONTROL/);
  assert.match(html, /CEO · EDITORIAL/);
});

test("public office keeps live activity connected to sanitized endpoint", () => {
  assert.match(html, /fetch\("\/api\/public-office",\{cache:"no-store"\}\)/);
  assert.match(html, /setInterval\(refresh,10000\)/);
  assert.match(html, /Informasi pribadi dan detail internal tetap terlindungi/);
});

test("public office supports reduced motion and does not expose staff identities", () => {
  assert.match(html, /prefers-reduced-motion:reduce/);
  for (const privateName of ["Fadli Mokodompit", "Baiq Nurhayati", "Cut Rahmi", "Daeng Rusdi"]) {
    assert.equal(html.includes(privateName), false);
  }
});
