import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

const html = fs.readFileSync(new URL("../public/office.html", import.meta.url), "utf8");
const gltfLoader = fs.readFileSync(new URL("../public/vendor/GLTFLoader-r128.js", import.meta.url), "utf8");
const skeletonUtils = fs.readFileSync(new URL("../public/vendor/SkeletonUtils-r128.js", import.meta.url), "utf8");
const license = fs.readFileSync(new URL("../public/vendor/THREE-EXAMPLES-LICENSE.txt", import.meta.url), "utf8");

test("office loads pinned local GLTFLoader and SkeletonUtils after Three.js", () => {
  const three = html.indexOf('/vendor/three-r128.min.js');
  const loader = html.indexOf('/vendor/GLTFLoader-r128.js');
  const skeleton = html.indexOf('/vendor/SkeletonUtils-r128.js');
  const module = html.indexOf('virtual-office-engine.js');
  assert.ok(three >= 0 && loader > three && skeleton > loader && module > skeleton);
  assert.match(gltfLoader, /THREE\.GLTFLoader\s*=\s*GLTFLoader/);
  assert.match(skeletonUtils, /THREE\.SkeletonUtils\s*=\s*SkeletonUtils/);
  assert.match(license, /MIT License/);
  assert.match(license, /three\.js r128/);
});

test("the avatar loader remains a same-origin GLB/GLTF-only path", () => {
  const engine = fs.readFileSync(new URL("../public/js/virtual-office-engine.js", import.meta.url), "utf8");
  assert.match(engine, /validateAvatarAssetUrl/);
  assert.match(engine, /loadAvatarModel/);
  assert.match(engine, /same origin/i);
});
