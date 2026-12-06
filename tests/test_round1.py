"""Round 1 tests: VAL018, pad_thickness, k overrides, joint_collar, --extra. OpenSCAD is not needed."""
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import splint
from tests.test_splint import HERE, ids, polygon_perimeter, run_cli

SMALL_FINGER = dict(splint.defaults("finger"), wall_thickness=2.0, clearance=0, trim_ratio=0.50,
                    strap_slot_count=1, strap_slot_width=10, strap_slot_height=3,
                    finger_length=40, finger_circ_proximal=40, finger_circ_distal=35)


def box_equal(test, got, want):
    for g, w in zip(got[0] + got[1], want[0] + want[1]):
        test.assertAlmostEqual(g, w, places=9)


class TestVal018(unittest.TestCase):
    def test_formula_hand_case(self):
        # FINGER-M: one slot at y = 35, half way between the proximal and distal rings.
        p = splint.PRESETS["FINGER-M"]
        (_, b0), (_, b1) = splint.sections(p)[0][:2]
        b = (b0 + b1) / 2
        z_t = b * (2 * 0.55 - 1)
        z_s = z_t - 6 - 3 / 2
        self.assertEqual(z_s < -b + 1, splint.slot_cuts_floor(p, 35))
        self.assertFalse(splint.slot_cuts_floor(p, 35))
        # Raise the slot height limit until the rule fires: 2 x 0.55 x b < 7 + h / 2.
        h = 2 * (2 * 0.55 * b - 7) + 0.01
        self.assertTrue(splint.slot_cuts_floor(dict(p, strap_slot_height=h), 35))
        self.assertFalse(splint.slot_cuts_floor(dict(p, strap_slot_height=h - 0.02), 35))

    def test_small_finger_fires(self):
        self.assertEqual(ids(splint.validate(SMALL_FINGER)), {"VAL018"})
        sample = HERE / "samples" / "invalid" / "VAL018_slot_cuts_floor.json"
        self.assertEqual(ids(splint.validate(json.loads(sample.read_text()))), {"VAL018"})

    def test_presets_stay_valid(self):
        for name, p in {**splint.PRESETS, **splint.EXTRA_PRESETS}.items():
            self.assertEqual(splint.validate(p), [], name)

    def test_no_slots_no_check(self):
        self.assertEqual(splint.validate(dict(SMALL_FINGER, strap_slot_count=0)), [])

    def test_message_names_y(self):
        self.assertEqual(splint.validate(SMALL_FINGER), ["VAL018: strap slot cuts the floor at y = 20.0"])


class TestPadThickness(unittest.TestCase):
    def test_default_bbox_unchanged(self):
        for name, p in splint.PRESETS.items():
            box_equal(self, splint.expected_bbox(dict(p, pad_thickness=0)), splint.expected_bbox(p))
        self.assertNotIn("pad_space", splint.derived(splint.PRESETS["WRIST-M"]))

    def test_bbox_grows_in_x(self):
        p = splint.PRESETS["WRIST-M"]
        old, new = splint.expected_bbox(p), splint.expected_bbox(dict(p, pad_thickness=3))
        self.assertAlmostEqual((new[1][0] - new[0][0]) - (old[1][0] - old[0][0]), 2 * 3)
        self.assertEqual(splint.derived(dict(p, pad_thickness=3))["pad_space"], 3)
        code, out = run_cli_check(dict(p, pad_thickness=2.5))
        self.assertEqual(code, 0)
        self.assertIn("  pad space 2.5 mm", out)

    def test_range(self):
        p = splint.PRESETS["WRIST-M"]
        self.assertEqual(ids(splint.validate(dict(p, pad_thickness=7))), {"VAL004"})
        self.assertEqual(ids(splint.validate(dict(p, pad_thickness=-1))), {"VAL004"})
        self.assertEqual(ids(splint.validate(dict(p, pad_thickness="2"))), {"VAL003"})
        self.assertEqual(splint.validate(dict(p, pad_thickness=6)), [])

    def test_val012_uses_padded_width(self):
        thin = dict(splint.PRESETS["FINGER-TIP"], wall_thickness=5.0, clearance=0)
        base = splint.ellipse_width(48, 0.9)  # distal ring is the smallest
        errs = splint.validate(dict(thin, pad_thickness=1))
        self.assertEqual(ids(errs), {"VAL012"})
        self.assertIn(f"smallest ring width {base + 2:.1f}", errs[0])
        # 2 mm of pad makes the ring wider than 4 x wall (20 mm), so VAL012 stops.
        self.assertNotIn("VAL012", ids(splint.validate(dict(thin, pad_thickness=2))))

    def test_presets_file_unchanged(self):
        committed = (HERE / "presets" / "splint_presets.json").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            fresh = splint.write_presets(Path(tmp) / "p.json").read_text(encoding="utf-8")
            extra = json.loads(splint.write_presets(Path(tmp) / "e.json", splint.EXTRA_PRESETS)
                               .read_text(encoding="utf-8"))["parameterSets"]
        self.assertEqual(fresh.replace("\r\n", "\n"), committed.replace("\r\n", "\n"))
        self.assertEqual(extra["WRIST-PAD"]["pad_thickness"], "3")
        # A key equal to its default is not written.
        with tempfile.TemporaryDirectory() as tmp:
            sets = json.loads(splint.write_presets(
                Path(tmp) / "d.json", {"D": dict(splint.PRESETS["WRIST-M"], pad_thickness=0)})
                .read_text(encoding="utf-8"))["parameterSets"]
        self.assertNotIn("pad_thickness", sets["D"])


def run_cli_check(p):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "set.json"
        path.write_text(json.dumps(p), encoding="utf-8")
        return run_cli("--check", str(path))


class TestShapeRatio(unittest.TestCase):
    def test_default_equals_k(self):
        for name, p in splint.PRESETS.items():
            full = dict(p, **{k: v for k, v in splint.optional_defaults(p["splint_type"]).items()
                              if k.startswith("k_")})
            self.assertEqual(splint.sections(full), splint.sections(p), name)
            self.assertEqual(splint.validate(full), [], name)
        for key, v in splint.OPTIONAL_TYPE["wrist"].items():
            self.assertEqual(v, splint.K[key[2:]])

    def test_perimeter_round_trip(self):
        for k in (0.5, 1.0):
            for c in (40, 160, 320):
                wd = splint.ellipse_width(c, k)
                self.assertAlmostEqual(polygon_perimeter(wd / 2, k * wd / 2), c, delta=0.1)
        p = dict(splint.PRESETS["FINGER-M"], k_finger=0.5)
        self.assertAlmostEqual(splint.widths(p)["proximal"], splint.ellipse_width(65, 0.5))

    def test_out_of_range(self):
        self.assertEqual(ids(splint.validate(dict(splint.PRESETS["WRIST-M"], k_wrist=0.4))), {"VAL004"})
        self.assertEqual(ids(splint.validate(dict(splint.PRESETS["WRIST-M"], k_palm=0.6))), {"VAL004"})
        self.assertEqual(ids(splint.validate(dict(splint.PRESETS["THUMB-M"], k_thumb=1.1))), {"VAL004"})
        # A k key of another type is VAL001, as for any other key.
        self.assertEqual(ids(splint.validate(dict(splint.PRESETS["FINGER-M"], k_palm=0.3))), {"VAL001"})

    def test_bbox_z_falls(self):
        p = splint.PRESETS["FINGER-M"]
        hi_k, lo_k = splint.expected_bbox(p), splint.expected_bbox(dict(p, k_finger=0.6))
        self.assertLess(lo_k[1][2] - lo_k[0][2], hi_k[1][2] - hi_k[0][2])


class TestJointCollar(unittest.TestCase):
    def test_default_unchanged(self):
        for name in ("THUMB-M", "THUMB-L"):
            p = splint.PRESETS[name]
            self.assertEqual(splint.ring_points(dict(p, joint_collar=0)), splint.ring_points(p))
            box_equal(self, splint.expected_bbox(dict(p, joint_collar=0)), splint.expected_bbox(p))

    def test_collar_grows_toward_forearm_only(self):
        for name in ("THUMB-M", "THUMB-L"):
            p = splint.PRESETS[name]
            old, new = splint.expected_bbox(p), splint.expected_bbox(dict(p, joint_collar=10))
            for axis in range(3):
                self.assertAlmostEqual(new[1][axis], old[1][axis])  # no growth distal or dorsal
                self.assertLessEqual(new[0][axis], old[0][axis] + 1e-9)
            # The four new points are the first thumb disc points moved 10 mm back on the tube axis.
            right = dict(p, side="right", joint_collar=10)
            pts = splint.ring_points(right)
            first, moved = pts[8:12], pts[-4:]
            t = math.radians(p["thumb_abduction_angle"])
            for f, m in zip(first, moved):
                self.assertAlmostEqual(m[0], f[0] - 10 * math.sin(t))
                self.assertAlmostEqual(m[1], f[1] - 10 * math.cos(t))
                self.assertAlmostEqual(m[2], f[2])

    def test_range(self):
        p = splint.PRESETS["THUMB-L"]
        self.assertEqual(ids(splint.validate(dict(p, joint_collar=10.5))), {"VAL004"})
        self.assertEqual(ids(splint.validate(dict(p, joint_collar=-1))), {"VAL004"})
        self.assertEqual(ids(splint.validate(dict(splint.PRESETS["WRIST-M"], joint_collar=2))), {"VAL001"})
        self.assertEqual(splint.validate(dict(p, joint_collar=6)), [])


class TestExtraCli(unittest.TestCase):
    def test_extra_list(self):
        self.assertEqual(len(splint.PRESETS), 6)
        self.assertEqual(set(splint.EXTRA_PRESETS), {"WRIST-PAD", "FINGER-FLAT", "THUMB-L-COLLAR"})
        self.assertEqual(run_cli("--only", "WRIST-PAD")[0], 2)  # extras need --extra

    def test_extra_only_without_openscad(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(splint, "EXTRA_PRESET_FILE", Path(tmp) / "x" / "e.json"), \
                mock.patch.object(splint, "HERE", Path(tmp)), \
                mock.patch.object(splint, "find_openscad", return_value=None):
            code, out = run_cli("--extra", "--only", "THUMB-L-COLLAR")
            self.assertTrue((Path(tmp) / "x" / "e.json").is_file())
        self.assertEqual(code, 0)
        self.assertIn("Wrote x/e.json (3 extra synthetic presets, all valid)", out)
        self.assertIn("THUMB-L-COLLAR:", out)
        self.assertNotIn("WRIST-PAD:", out)


if __name__ == "__main__":
    unittest.main()
