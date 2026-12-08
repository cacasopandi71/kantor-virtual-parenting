/**
 * Human-realistic GLB roster. Keep one unique source asset per employee.
 * null assets intentionally remain on the procedural fallback until a distinct
 * rigged and animated human model is supplied and validated.
 */
export const AVATAR_ROSTER = [
  { id: "manajer", asset: null, mobilePriority: 0 },
  { id: "peneliti", asset: null, mobilePriority: 0 },
  { id: "penulis", asset: "/assets/avatars/grab3d/business-woman.glb", mobilePriority: 1 },
  { id: "penjaga", asset: null, mobilePriority: 0 },
  { id: "sutradara", asset: null, mobilePriority: 0 },
  { id: "lisensi", asset: null, mobilePriority: 0 },
  { id: "pengisi_suara", asset: "/assets/avatars/grab3d/man-in-t-shirt.glb", mobilePriority: 0 },
  { id: "editor", asset: null, mobilePriority: 0 },
  { id: "arsip", asset: null, mobilePriority: 0 },
  { id: "ceo", asset: null, mobilePriority: 0 },
  { id: "publisher", asset: null, mobilePriority: 0 },
  { id: "analis", asset: null, mobilePriority: 0 },
];
