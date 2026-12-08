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
});

test("profile name and explicit gender are resolved without guessing", () => {
  const identity = resolveEmployeeIdentity("penulis", [
    { id: "employee-1", roleId: "penulis", displayName: "Nur Aisyah", gender: "female" },
  ]);
  assert.equal(identity.displayName, "Nur Aisyah");
  assert.equal(identity.gender, "female");
});

test("missing profile data stays unresolved and gender is unspecified", () => {
  const identity = resolveEmployeeIdentity("editor");
  assert.equal(identity.displayName, null);
  assert.equal(identity.gender, "unspecified");
});

test("invalid gender values are not accepted", () => {
  const identity = resolveEmployeeIdentity("analis", [
    { roleId: "analis", displayName: "Fajar", gender: "guess" },
  ]);
  assert.equal(identity.displayName, "Fajar");
  assert.equal(identity.gender, "unspecified");
});
