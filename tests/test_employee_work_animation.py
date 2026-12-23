from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
OFFICE = ROOT / "public/office.html"
ANIMATION = ROOT / "public/js/employee-work-animation.js"

class EmployeeWorkAnimationTests(unittest.TestCase):
    def test_seated_animation_module_exists_and_exports_controller(self):
        source = ANIMATION.read_text(encoding="utf-8")
        self.assertIn("export function installEmployeeWorkAnimations", source)
        self.assertIn('legs.name = "seated-work-legs"', source)
        self.assertIn("employee.arms.forEach", source)
        self.assertIn("employee.forearms.forEach", source)
        self.assertIn("setMode,", source)
        self.assertIn("const typingMode = mode === \"typing\"", source)
        self.assertIn("const discussingMode = mode === \"discussing\"", source)

    def test_all_twelve_employees_receive_seated_rigs(self):
        html = OFFICE.read_text(encoding="utf-8")
        self.assertIn('import { installEmployeeWorkAnimations } from "/js/employee-work-animation.js"', html)
        self.assertIn("const workAnimations=installEmployeeWorkAnimations({THREE,employees:chars,reducedMotion:reduce})", html)
        self.assertIn("workAnimations.setMode(employee,mode)", html)
        self.assertIn('state==="waiting"?"reading"', html)
        self.assertIn('state==="error"?"reviewing"', html)
        self.assertIn("workAnimations.update(dt,t,chars)", html)
        self.assertIn("if(!c.seatedRig){c.arms.forEach", html)
        self.assertIn("reducedMotion:reduce", html)
        self.assertIn("seatedCount", html)

    def test_static_glb_is_not_mistaken_for_a_rigged_sitting_animation(self):
        html = OFFICE.read_text(encoding="utf-8")
        self.assertIn("const workAnimations=installEmployeeWorkAnimations", html)
        self.assertIn("walker.model.visible=true;walker.procedural.visible=false", html)
        self.assertIn("walker.walkAction=walker.mixer.clipAction(walkClip)", html)
        self.assertIn("Android therefore downloads no employee GLB assets", html)

if __name__ == "__main__":
    unittest.main()
