/**
 * Canonical identity contract for the 3D office roster.
 * Names and cultural labels are synchronized from the existing private CEO
 * dashboard roster (private/ceo-dashboard.html). These are the project's
 * fictional AI-team character identities, not personal employee records.
 *
 * gender is a visual character-presentation setting for the generated avatar,
 * provisionally mapped from the dashboard's existing character naming/role
 * convention. It is not a verified attribute of a real person and can be
 * overridden by an explicit profile field.
 */
export const EMPLOYEE_ROSTER = Object.freeze([
  { id: "manajer", role: "Koordinasi", displayName: "Fadli Mokodompit", culturalBackground: "Bolaang Mongondow", gender: "male", profileId: null },
  { id: "peneliti", role: "Riset", displayName: "Baiq Nurhayati", culturalBackground: "Sasak", gender: "female", profileId: null },
  { id: "penulis", role: "Penulis", displayName: "Cut Rahmi", culturalBackground: "Aceh", gender: "female", profileId: null },
  { id: "penjaga", role: "Quality & Fakta", displayName: "Daeng Rusdi", culturalBackground: "Bugis-Makassar", gender: "male", profileId: null },
  { id: "sutradara", role: "Visual", displayName: "Rizky Chaniago", culturalBackground: "Minangkabau", gender: "male", profileId: null },
  { id: "lisensi", role: "Lisensi", displayName: "Moh. Hosnan", culturalBackground: "Madura", gender: "male", profileId: null },
  { id: "pengisi_suara", role: "Audio", displayName: "Sri Wulandari", culturalBackground: "Jawa", gender: "female", profileId: null },
  { id: "editor", role: "Editor", displayName: "Asep Suryana", culturalBackground: "Sunda", gender: "male", profileId: null },
  { id: "arsip", role: "Arsip & Review", displayName: "Halima Iha", culturalBackground: "Papua (Fakfak)", gender: "female", profileId: null },
  { id: "ceo", role: "CEO", displayName: "Caca Sopandi", culturalBackground: "Betawi", gender: "male", profileId: null },
  { id: "publisher", role: "Publikasi", displayName: "Hasan Siregar", culturalBackground: "Batak Mandailing", gender: "male", profileId: null },
  { id: "analis", role: "Analitik", displayName: "Noor Aini", culturalBackground: "Banjar", gender: "female", profileId: null },
]);

const VALID_GENDERS = new Set(["female", "male", "unspecified"]);

/** Resolve explicit profile fields first, then the configured AI-character roster. */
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
    culturalBackground: role.culturalBackground,
    profileId: profile?.id ?? role.profileId,
    identitySource: profile?.displayName ? "profile" : "ceo-dashboard-roster",
  });
}
