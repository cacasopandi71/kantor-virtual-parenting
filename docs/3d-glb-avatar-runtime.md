# Local GLB avatar runtime foundation (Three.js r128)

This change vendors the official GLTFLoader and SkeletonUtils browser builds from the same r128 release as the application's local Three.js runtime. They are loaded locally before the office's ES module, avoiding a runtime CDN dependency and preventing a Three.js version mismatch.

## Runtime globals

- THREE.GLTFLoader — glTF 2.0 / GLB loader.
- THREE.SkeletonUtils.clone(object) — safe cloning for skinned humanoid models so each employee can have an independent skeleton.
- engine.loadAvatarModel({ url, loader, height, position, rotationY }) — existing same-origin URL-validated loader and normalizer.

## Safety and rollout

No GLB character is enabled or downloaded by this change. The office continues using procedural avatars until an individual model is reviewed for:
- explicit commercial-use and web-redistribution license;
- humanoid skeleton, named idle animation, neutral pose and forward direction;
- embedded textures / no external texture URLs;
- measured file size and mobile GPU budget;
- correct height, floor alignment, shadows and independent animation mixer.

Do not add a remote model URL or silently fetch a third-party model. Keep the procedural avatar as fallback if a model fails to load. The first candidate should be tested as one visible employee before expanding to all roles.

## Upstream and license

Both vendored utilities are from the official three.js r128 release and are covered by public/vendor/THREE-EXAMPLES-LICENSE.txt.
