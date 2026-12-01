import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";

const html = fs.readFileSync(new URL("../public/office.html", import.meta.url), "utf8");

test("public office uses an interactive Three.js 3D scene based on the CEO office layout", () => {
  assert.match(html, /three\.js\/r128\/three\.min\.js/);
  assert.match(html, /new THREE\.WebGLRenderer/);
  assert.match(html, /new THREE\.PerspectiveCamera/);
  assert.match(html, /MUSHOLLA/);
  assert.match(html, /RUANG RAPAT/);
  assert.match(html, /RUANG SERVER/);
  assert.match(html, /KAFE & TAMAN/);
  assert.match(html, /Seret untuk memutar/);
});

test("public office maps sanitized live activity to role-level 3D avatars", () => {
  assert.match(html, /fetch\("\/api\/public-office",\{cache:"no-store"\}\)/);
  assert.match(html, /setInterval\(refresh,10000\)/);
  assert.match(html, /roles\.some\(r=>r\[0\]===a\.id\)/);
  assert.match(html, /indicator\.material\.color\.setHex/);
  assert.match(html, /Seret untuk memutar/);
});

test("public office keeps employee identities and private controls out of the public page", () => {
  for (const privateName of ["Fadli Mokodompit", "Baiq Nurhayati", "Cut Rahmi", "Daeng Rusdi"]) {
    assert.equal(html.includes(privateName), false);
  }
  for (const privateField of ["provider_usage", "api_key", "drive.google.com", "review_folder", "employee_email"]) {
    assert.equal(html.includes(privateField), false);
  }
  assert.doesNotMatch(html, /Buka antrean Menunggu-Review/);
});

test("public office supports reduced motion and freshness states", () => {
  assert.match(html, /prefers-reduced-motion:reduce/);
  assert.match(html, /data-state=stale/);
  assert.match(html, /DATA LAMA/);
  assert.match(html, /DATA BELUM TERSEDIA/);
});

test("public 3D renderer JavaScript parses successfully", () => {
  const scripts = [...html.matchAll(/<script(?:\\s[^>]*)?>([\\s\\S]*?)<\\/script>/g)];
  const inline = scripts.map(match => match[1]).find(source => source.includes('"use strict"'));
  const executable = inline?.replace(/^\\s*import\\s+\\{[^}]+\\}\\s+from\\s+["\'][^"\']+["\'];?\\s*/m, "");
  assert.ok(inline, "inline 3D renderer script exists");
  assert.doesNotThrow(() => new vm.Script(executable));
});

test("CEO and public office load the same shared 3D engine", () => {
  const ceo = fs.readFileSync(new URL("../private/ceo-dashboard.html", import.meta.url), "utf8");
  const engine = fs.readFileSync(new URL("../public/js/virtual-office-engine.js", import.meta.url), "utf8");
  assert.match(ceo, /createVirtualOfficeEngine/);
  assert.match(ceo, /\/js\/virtual-office-engine\.js/);
  assert.match(html, /createVirtualOfficeEngine/);
  assert.match(html, /\/js\/virtual-office-engine\.js/);
  assert.match(engine, /export function createVirtualOfficeEngine/);
  assert.match(engine, /function createAvatar/);
  assert.doesNotMatch(engine, /Fadli Mokodompit|Baiq Nurhayati|caca\.sopandi@gmail\.com|api_key|provider_usage/);
});
