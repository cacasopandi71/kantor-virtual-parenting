import test from "node:test";
import assert from "node:assert/strict";
import { EMPLOYEE_ROSTER, resolveEmployeeIdentity } from "../public/js/employee-identity-roster.mjs";

test("roster contains twelve unique office roles", () => {
  assert.equal(EMPLOYEE_ROSTER.length, 12);
  assert.equal(new Set(EMPLOYEE_ROSTER.map((entry) => entry.id)).size, 12);
});

test("CEO identity is fixed to the requested display name", () => {
  const ceo = resolveEmployeeIdentity("ceo");
  assert.equal(ceo.displayName, "Caca Sopandi");
  assert.equal(ceo.role, "CEO");
  assert.equal(ceo.gender, "male");
});

test("dashboard character names and visual gender are mapped to their roles", () => {
  assert.equal(resolveEmployeeIdentity("manajer").displayName, "Fadli Mokodompit");
  assert.equal(resolveEmployeeIdentity("peneliti").displayName, "Baiq Nurhayati");
  assert.equal(resolveEmployeeIdentity("pengisi_suara").displayName, "Sri Wulandari");
  assert.equal(resolveEmployeeIdentity("editor").displayName, "Asep Suryana");
  assert.equal(resolveEmployeeIdentity("pengisi_suara").gender, "female");
  assert.equal(resolveEmployeeIdentity("editor").gender, "male");
});

test("explicit profile name and gender override the configured non-CEO character", () => {
  const identity = resolveEmployeeIdentity("penulis", [
    { id: "employee-1", roleId: "penulis", displayName: "Nur Aisyah", gender: "female" },
  ]);
  assert.equal(identity.displayName, "Nur Aisyah");
  assert.equal(identity.gender, "female");
  assert.equal(identity.identitySource, "profile");
});

test("CEO display name remains project-owned even if a profile attempts to override it", () => {
  const identity = resolveEmployeeIdentity("ceo", [
    { roleId: "ceo", displayName: "Nama Lain", gender: "female" },
  ]);
  assert.equal(identity.displayName, "Caca Sopandi");
});

test("invalid profile gender falls back to the configured avatar presentation", () => {
  const identity = resolveEmployeeIdentity("analis", [
    { roleId: "analis", displayName: "Noor Aini", gender: "guess" },
  ]);
  assert.equal(identity.displayName, "Noor Aini");
  assert.equal(identity.gender, "female");
});

test("excluded names are not present in the roster", () => {
  const names = EMPLOYEE_ROSTER.map((entry) => entry.displayName).join(" ");
  assert.doesNotMatch(names, /\\b(Lia|Anggita)\\b/i);
});
