#!/usr/bin/env node
/**
 * Validate local GLB avatar assets before enabling them in the 3D office.
 *
 * Usage:
 *   node scripts/validate-avatar-assets.mjs
 *   node scripts/validate-avatar-assets.mjs --strict
 *
 * The default mode checks GLB structure and reports rig/animation gaps as
 * warnings. --strict makes missing skinned meshes or animation clips fail.
 */
import { readFile, stat } from "node:fs/promises";
import { basename, resolve } from "node:path";

const ASSETS = [
  "public/assets/avatars/grab3d/business-woman.glb",
  "public/assets/avatars/grab3d/man-in-t-shirt.glb",
];
const WARN_BYTES = 12 * 1024 * 1024;
const MAX_BYTES = 24 * 1024 * 1024;
const STRICT = process.argv.includes("--strict");
const failures = [];
const warnings = [];

function inspectGlb(buffer, file) {
  if (buffer.length < 20) throw new Error("file is too small to be a GLB container");
  if (buffer.toString("ascii", 0, 4) !== "glTF") throw new Error("invalid GLB magic; expected glTF");
  const version = buffer.readUInt32LE(4);
  if (version !== 2) throw new Error(`unsupported GLB version ${version}; expected 2`);
  const declaredLength = buffer.readUInt32LE(8);
  if (declaredLength !== buffer.length) {
    throw new Error(`header length ${declaredLength} does not match file length ${buffer.length}`);
  }

  let offset = 12;
  let document = null;
  let binaryChunkCount = 0;
  while (offset + 8 <= buffer.length) {
    const chunkLength = buffer.readUInt32LE(offset);
    const chunkType = buffer.readUInt32LE(offset + 4);
    offset += 8;
    if (chunkLength % 4 !== 0 || offset + chunkLength > buffer.length) {
      throw new Error("invalid or truncated GLB chunk");
    }
    if (chunkType === 0x4e4f534a && document === null) {
      document = JSON.parse(buffer.toString("utf8", offset, offset + chunkLength).replace(/\\0+$/g, "").trim());
    } else if (chunkType === 0x004e4942) {
      binaryChunkCount += 1;
    }
    offset += chunkLength;
  }
  if (offset !== buffer.length) throw new Error("trailing or incomplete GLB chunk data");
  if (!document || typeof document !== "object") throw new Error("GLB JSON document is missing");

  const meshes = Array.isArray(document.meshes) ? document.meshes.length : 0;
  const nodes = Array.isArray(document.nodes) ? document.nodes : [];
  const skins = Array.isArray(document.skins) ? document.skins.length : 0;
  const animations = Array.isArray(document.animations) ? document.animations : [];
  const skinnedNodes = nodes.filter((node) => Number.isInteger(node.skin) && Number.isInteger(node.mesh)).length;
  const imageCount = Array.isArray(document.images) ? document.images.length : 0;
  const materialCount = Array.isArray(document.materials) ? document.materials.length : 0;

  if (meshes === 0) throw new Error("GLB contains no meshes");
  if (nodes.length === 0) throw new Error("GLB contains no scene nodes");
  if (skins > 0 && skinnedNodes === 0) warnings.push(`${file}: skin definitions exist but no node references both a mesh and a skin`);
  if (skins === 0 || skinnedNodes === 0) {
    const message = `${file}: no skinned mesh found; this asset cannot provide skeletal body animation`;
    (STRICT ? failures : warnings).push(message);
  }
  if (animations.length === 0) {
    const message = `${file}: no animation clips found; locomotion/idle animation must be supplied separately`;
    (STRICT ? failures : warnings).push(message);
  }

  return {
    file,
    version,
    bytes: buffer.length,
    meshes,
    nodes: nodes.length,
    skins,
    skinnedNodes,
    animationClips: animations.length,
    images: imageCount,
    materials: materialCount,
    binaryChunks: binaryChunkCount,
    animationNames: animations.map((clip) => clip.name || "(unnamed)"),
  };
}

const reports = [];
for (const relativePath of ASSETS) {
  const file = resolve(process.cwd(), relativePath);
  try {
    const info = await stat(file);
    if (info.size > MAX_BYTES) {
      failures.push(`${relativePath}: ${(info.size / 1048576).toFixed(1)} MiB exceeds hard limit of 24 MiB`);
    } else if (info.size > WARN_BYTES) {
      warnings.push(`${relativePath}: ${(info.size / 1048576).toFixed(1)} MiB exceeds recommended 12 MiB mobile budget`);
    }
    reports.push(inspectGlb(await readFile(file), basename(relativePath)));
  } catch (error) {
    failures.push(`${relativePath}: ${error.message}`);
  }
}

console.log("GLB avatar asset validation");
for (const report of reports) {
  console.log(JSON.stringify(report, null, 2));
}
for (const warning of warnings) console.warn(`WARN: ${warning}`);
for (const failure of failures) console.error(`FAIL: ${failure}`);

if (failures.length) process.exitCode = 1;
else console.log(STRICT ? "PASS: strict avatar asset checks completed." : "PASS: GLB containers are structurally valid.");
