"""Regression contracts for the public office's explicit walking state."""
from pathlib import Path
import unittest


SOURCE = (
    Path(__file__).resolve().parents[1] / "public" / "office.html"
).read_text(encoding="utf-8")


class OfficeWalkCycleTests(unittest.TestCase):
    def test_walking_is_an_explicit_accepted_activity_state(self):
        self.assertIn('walking:0x38bdf8', SOURCE)
        self.assertIn('new Set(["working","walking","waiting","error","idle","unknown"])', SOURCE)

    def test_gait_only_runs_for_explicit_walking_and_standing_characters(self):
        self.assertIn('walking=state==="walking"&&c.pose!=="seated"&&!reduce', SOURCE)
        self.assertIn('const gait=walking?Math.sin(t*6.2+c.phase+j*Math.PI):0', SOURCE)

    def test_legs_return_to_rest_pose_when_not_walking(self):
        self.assertIn('swing=walking?gait*.34:0', SOURCE)
        self.assertIn('knee=walking?Math.max(0,-gait)*.58:0', SOURCE)
        self.assertIn('leg.restUpper+swing', SOURCE)
        self.assertIn('leg.restLower+knee', SOURCE)

    def test_walk_cycle_has_ankle_and_body_weight_shift(self):
        self.assertIn('if(leg.foot)leg.foot.rotation.x', SOURCE)
        self.assertIn('const bob=walking?Math.abs(Math.sin(t*6.2+c.phase))*.045', SOURCE)


if __name__ == "__main__":
    unittest.main()
