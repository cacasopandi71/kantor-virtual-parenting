/**
 * Canonical identity contract for the 3D office roster.
 * Names and gender must come from the authenticated employee profile source.
 * null means "not yet mapped"; render a role label until a profile is resolved.
 * CEO display name is explicitly configured by the project owner.
 */
export const EMPLOYEE_ROSTER = Object.freeze([
  { id: "manajer", role: "Koordinasi", displayName: null, gender: null, profileId: null },
  { id: "peneliti", role: "Riset", displayName: null, gender: null, profileId: null },
  { id: "penulis", role: "Penulis", displayName: null, gender: null, profileId: null },
  { id: "penjaga", role: "Quality & Fakta", displayName: null, gender: null, profileId: null },
  { id: "sutradara", role: "Visual", displayName: null, gender: null, profileId: null },
  { id: "lisensi", role: "Lisensi", displayName: null, gender: null, profileId: null },
  { id: "pengisi_suara", role: "Audio", displayName: null, gender: null, profileId: null },
  { id: "editor", role: "Editor", displayName: null, gender: null, profileId: null },
  { id: "arsip", role: "Arsip & Review", displayName: null, gender: null, profileId: null },
  { id: "ceo", role: "CEO", displayName: "Caca Sopandi", gender: null, profileId: null },
  { id: "publisher", role: "Publikasi", displayName: null, gender: null, profileId: null },
  { id: "analis", role: "Analitik", displayName: null, gender: null, profileId: null },
]);

const VALID_GENDERS = new Set(["female", "male", "unspecified"]);

/** Resolve only explicit profile fields; never infer gender from a person's name. */
export function resolveEmployeeIdentity(roleId, profiles = []) {
  const role = EMPLOYEE_ROSTER.find((entry) => entry.id === roleId);
  if (!role) return null;
  const profile = profiles.find((entry) =>
    entry && (entry.roleId === roleId || entry.id === role.profileId)
  );
  const displayName = role.id === "ceo"
    ? role.displayName
    : (typeof profile?.displayName === "string" && profile.displayName.trim()
      ? profile.displayName.trim()
      : role.displayName);
  const gender = VALID_GENDERS.has(profile?.gender)
    ? profile.gender
    : (VALID_GENDERS.has(role.gender) ? role.gender : "unspecified");
  return Object.freeze({
    id: role.id,
    role: role.role,
    displayName,
    gender,
    profileId: profile?.id ?? role.profileId,
    identitySource: displayName ? "profile-or-project-config" : "role-fallback",
  });
}
