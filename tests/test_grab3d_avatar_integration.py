from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class Grab3DAvatarIntegrationTests(unittest.TestCase):
    def test_avatar_models_are_present_and_within_import_limit(self):
        assets = ROOT / "public/assets/avatars/grab3d"
        expected = {
            "business-woman.glb": 20 * 1024 * 1024,
            "man-in-t-shirt.glb": 20 * 1024 * 1024,
        }
        for filename, limit in expected.items():
            path = assets / filename
            self.assertTrue(path.is_file(), f"Missing avatar asset: {filename}")
            self.assertGreater(path.stat().st_size, 12, filename)
            self.assertLessEqual(path.stat().st_size, limit, filename)
            with path.open("rb") as stream:
                self.assertEqual(stream.read(4), b"glTF", f"Invalid GLB header: {filename}")

    def test_loader_scripts_precede_office_module(self):
        html = (ROOT / "public/office.html").read_text(encoding="utf-8")
        three = html.index('/vendor/three-r128.min.js')
        loader = html.index('/vendor/GLTFLoader-r128.js')
        skeleton = html.index('/vendor/SkeletonUtils-r128.js')
        module = html.index('type="module"')
        self.assertLess(three, loader)
        self.assertLess(loader, skeleton)
        self.assertLess(skeleton, module)

    def test_seated_work_rigs_replace_static_models_and_keep_walkers(self):
        html = (ROOT / "public/office.html").read_text(encoding="utf-8")
        self.assertIn("installEmployeeWorkAnimations({THREE,employees:chars,reducedMotion:reduce})", html)
        self.assertIn("walker.procedural.visible=false", html)
        self.assertIn("walker.walkAction=walker.mixer.clipAction(walkClip)", html)
        self.assertIn("loadRealAvatars().catch", html)

    def test_vendor_loader_exports_are_available(self):
        loader = (ROOT / "public/vendor/GLTFLoader-r128.js").read_text(encoding="utf-8")
        skeleton = (ROOT / "public/vendor/SkeletonUtils-r128.js").read_text(encoding="utf-8")
        self.assertIn("THREE.GLTFLoader = GLTFLoader", loader)
        self.assertIn("THREE.SkeletonUtils = SkeletonUtils", skeleton)

    def test_mobile_uses_local_seated_rigs_without_avatar_downloads(self):
        html = (ROOT / "public/office.html").read_text(encoding="utf-8")
        self.assertIn('const isMobile=matchMedia("(max-width:700px)").matches', html)
        self.assertIn("if(!isMobile&&!reduce)", html)
        self.assertIn('"Android · "+workAnimations.seatedCount+" rig duduk ringan"', html)
        self.assertNotIn("business-woman-light.glb", html)
        self.assertNotIn("man-in-t-shirt-light.glb", html)

    def test_light_asset_fetcher_requires_official_light_cc0_variants(self):
        script = (ROOT / "scripts/fetch-grab3d-light-avatars.py").read_text(encoding="utf-8")
        self.assertIn('variant", "")).lower() == "light"', script)
        self.assertIn('model.get("license") != "CC0-1.0"', script)
        self.assertIn('MAX_GLB_BYTES = 8 * 1024 * 1024', script)
        self.assertIn('manifest.json', script)

    def test_android_skips_desktop_walk_animation_assets(self):
        html = (ROOT / "public/office.html").read_text(encoding="utf-8")
        self.assertIn("if(!isMobile&&!reduce)", html)
        self.assertIn("business-woman-rigged.glb", html)
        self.assertIn("man-in-t-shirt-rigged.glb", html)

    def test_all_twelve_staff_positions_use_seated_animation_rigs(self):
        html = (ROOT / "public/office.html").read_text(encoding="utf-8")
        self.assertIn("const chars=roles.map((_,i)=>character(i))", html)
        self.assertIn("workAnimations.seatedCount", html)
        self.assertIn("workAnimations.update(dt,t,chars)", html)

    def test_desktop_rigged_walk_demo_is_staged_and_mobile_stays_light(self):
        html = (ROOT / "public/office.html").read_text(encoding="utf-8")
        self.assertIn("business-woman-rigged.glb", html)
        self.assertIn("man-in-t-shirt-rigged.glb", html)
        self.assertIn("clip=>/walk/i.test(clip.name)", html)
        self.assertIn("walker.walkAction=walker.mixer.clipAction(walkClip)", html)
        self.assertIn("Promise.allSettled", html)
        self.assertIn("from:-7.4,to:-1.5,z:3.0,speed:.78,direction:1", html)
        self.assertIn("from:-1.0,to:5.0,z:1.1,speed:.64,direction:-1", html)
        self.assertIn("modelBaseScaleY", html)
        self.assertIn("walker.motionBones", html)
        self.assertIn("const breath=1+Math.sin", html)
        self.assertIn("if(!isMobile&&!reduce)", html)
        self.assertIn("staf berjalan", html)
        self.assertIn('mode:"walk",pauseUntil:0', html)
        self.assertIn('route.mode="pause"', html)
        self.assertIn('route.mode="walk"', html)
        self.assertIn('turnDuration:.7', html)
        self.assertIn('route.pauseUntil=t+(2.2+(route.phase%1)*1.1)', html)
        self.assertIn('turnProgress*turnProgress*(3-2*turnProgress)', html)
        self.assertIn('c.walkAction.fadeOut(.28)', html)
        self.assertIn('c.walkAction.reset().fadeIn(.42).play()', html)
        self.assertIn("walker.groundFeet=[]", html)
        self.assertIn("walker.groundLockEnabled=walker.groundFeet.length>=2", html)
        self.assertIn('const boneName=(node.name||"").toLowerCase().replace(/[^a-z0-9]/g,"")', html)
        self.assertIn('/(left|right|l|r)?(foot|toe)(base|end)?$/.test(boneName)', html)
        self.assertIn("walker.groundProbe=new THREE.Vector3()", html)
        self.assertIn("foot.getWorldPosition(c.walker.groundProbe)", html)
        self.assertIn("const previousCorrection=c.walker.groundCorrection", html)
        self.assertIn("c.model.position.y+=c.walker.groundCorrection-previousCorrection", html)

if __name__ == "__main__":
    unittest.main()
