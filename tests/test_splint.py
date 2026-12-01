"""Unit tests for splint.py. OpenSCAD is not needed."""
import contextlib
import io
import json
import math
import struct
import tempfile
import unittest
from unittest import mock
from pathlib import Path

import splint

HERE = Path(__file__).resolve().parent.parent
INVALID = HERE / "samples" / "invalid"


def width_by_hand(c, k):
    # Ramanujan: P = pi (a + b) (1 + 3h / (10 + sqrt(4 - 3h))), solved for width by bisection.
    def perim(wd):
        a, b = wd / 2, k * wd / 2
        h = ((a - b) / (a + b)) ** 2
        return math.pi * (a + b) * (1 + 3 * h / (10 + math.sqrt(4 - 3 * h)))
    lo, hi = 0.0, c
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if perim(mid) < c else (lo, mid)
    return lo


def polygon_perimeter(a, b, n=20000):
    pts = [(a * math.cos(2 * math.pi * i / n), b * math.sin(2 * math.pi * i / n)) for i in range(n)]
    return sum(math.dist(pts[i], pts[i - 1]) for i in range(n))


def ids(errors):
    return {e.split(":")[0] for e in errors}


def run_cli(*argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        code = splint.main(list(argv))
    return code, buf.getvalue()


class TestRanges(unittest.TestCase):
    def defect(self, want):
        path = next(INVALID.glob(f"{want}_*.json"))
        self.assertEqual(ids(splint.validate(json.loads(path.read_text()))), {want}, path.name)

    def test_defect_val004(self):
        self.defect("VAL004")

    def test_defect_val010(self):
        self.defect("VAL010")

    def test_defect_val011(self):
        self.defect("VAL011")

    def test_defect_val013(self):
        self.defect("VAL013")

    def test_defect_val015(self):
        self.defect("VAL015")

    def test_defect_val001(self):
        self.defect("VAL001")

    def test_every_preset_valid(self):
        self.assertEqual(len(splint.PRESETS), 6)
        for name, p in splint.PRESETS.items():
            self.assertEqual(splint.validate(p), [], name)

    def test_bool_and_string_rejected(self):
        base = splint.PRESETS["WRIST-M"]
        self.assertEqual(ids(splint.validate(dict(base, clearance=True))), {"VAL003"})
        self.assertEqual(ids(splint.validate(dict(base, forearm_length="180"))), {"VAL003"})
        self.assertEqual(ids(splint.validate(dict(base, side="up"))), {"VAL005"})
        self.assertEqual(ids(splint.validate(dict(splint.PRESETS["FINGER-M"], tip_closed="true"))),
                         {"VAL005"})


class TestMoreValidation(unittest.TestCase):
    def test_missing_key(self):
        p = dict(splint.PRESETS["THUMB-M"])
        del p["thumb_length"]
        self.assertEqual(splint.validate(p), ["VAL002: thumb_length: missing"])

    def test_unknown_key_and_integer(self):
        p = dict(splint.PRESETS["WRIST-M"], colour="red", vent_count=2.5)
        self.assertEqual(ids(splint.validate(p)), {"VAL001", "VAL003"})

    def test_wall_step(self):
        self.assertEqual(ids(splint.validate(dict(splint.PRESETS["WRIST-M"], wall_thickness=2.2))),
                         {"VAL004"})

    def test_cross_checks_012_014_016_017(self):
        thin = dict(splint.PRESETS["FINGER-TIP"], wall_thickness=5.0, clearance=0)
        self.assertIn("VAL012", ids(splint.validate(thin)))
        wide = dict(splint.PRESETS["FINGER-M"], strap_slot_width=40, finger_length=60)
        self.assertIn("VAL014", ids(splint.validate(wide)))
        vent = dict(splint.PRESETS["THUMB-M"], vent_diameter=10.5)
        self.assertEqual(ids(splint.validate(vent)), {"VAL004"})  # range runs first
        vent = dict(splint.PRESETS["THUMB-M"], vent_diameter=10, thumb_circumference=45, clearance=0)
        self.assertIn("VAL016", ids(splint.validate(vent)))
        # VAL017 cannot fire inside the published ranges; widen the palm range to reach it.
        palm = dict(splint.PRESETS["WRIST-M"], palm_width=40, clearance=0, wrist_circumference=220,
                    forearm_circumference=320)
        with mock.patch.dict(splint.RANGES, {"palm_width": (10, 110, "num")}):
            self.assertEqual(ids(splint.validate(palm)), {"VAL017"})


class TestDerived(unittest.TestCase):
    def test_ellipse_round_trip(self):
        for c, k in ((230, 0.75), (160, 0.65), (55, 0.90), (200, 0.30)):
            wd = splint.ellipse_width(c, k)
            self.assertAlmostEqual(polygon_perimeter(wd / 2, k * wd / 2), c, delta=0.1)
            self.assertAlmostEqual(wd, width_by_hand(c, k), delta=0.01)  # Ramanujan I vs II

    def test_clearance(self):
        p = splint.PRESETS["FINGER-M"]
        wd = splint.ellipse_width(65, 0.9)
        a, b = splint.sections(p)[0][0]
        self.assertAlmostEqual(a, wd / 2 + 1)
        self.assertAlmostEqual(b, 0.9 * wd / 2 + 1)

    def test_trim_plane(self):
        self.assertAlmostEqual(splint.trim_z(20, 0.5), 0.0)
        self.assertAlmostEqual(splint.trim_z(20, 0.7), 8.0)
        self.assertAlmostEqual(splint.trim_z(10, 0.55), 1.0)

    def test_slot_pitch(self):
        p = splint.PRESETS["WRIST-M"]  # L 180, two slots of 25
        self.assertEqual(splint.slot_centers(p), [22.5, 157.5])
        p3 = dict(p, strap_slot_count=3)
        self.assertEqual(splint.slot_centers(p3), [22.5, 90.0, 157.5])
        self.assertEqual(splint.slot_centers(dict(p, strap_slot_count=1)), [90.0])

    def test_vent_pitch(self):
        p = splint.PRESETS["WRIST-M"]  # L 180, six vents
        self.assertEqual(splint.vent_centers(p), [25.0, 51.0, 77.0, 103.0, 129.0, 155.0])
        self.assertEqual(splint.vent_centers(dict(p, vent_count=1)), [90.0])
        self.assertEqual(splint.vent_centers(splint.PRESETS["FINGER-M"]), [])

    def test_mirror_for_left(self):
        right = splint.PRESETS["THUMB-M"]
        left = dict(right, side="left")
        (rl, rh), (ll, lh) = splint.expected_bbox(right), splint.expected_bbox(left)
        self.assertAlmostEqual(ll[0], -rh[0])
        self.assertAlmostEqual(lh[0], -rl[0])
        self.assertEqual((ll[1:], lh[1:]), (rl[1:], rh[1:]))


class TestBBox(unittest.TestCase):
    def assertBox(self, got, want):
        for g, w in zip(got[0] + got[1], want[0] + want[1]):
            self.assertAlmostEqual(g, w, places=6)

    def test_finger(self):
        p = splint.PRESETS["FINGER-M"]  # left side
        wp, wd = splint.ellipse_width(65, 0.9), splint.ellipse_width(55, 0.9)
        a, b = wp / 2 + 1, 0.9 * wp / 2 + 1
        want = ((-(a + 2), 0, -(b + 2)), (a + 2, 70, -b + 0.55 * 2 * b))
        self.assertGreater(wp, wd)
        self.assertBox(splint.expected_bbox(p), want)

    def test_finger_tip(self):
        p = splint.PRESETS["FINGER-TIP"]
        wp, wd = splint.ellipse_width(55, 0.9), splint.ellipse_width(48, 0.9)
        a, b = wp / 2 + 1, 0.9 * wp / 2 + 1
        ad = wd / 2 + 1
        want = ((-(a + 2), 0, -(b + 2)), (a + 2, 50 + ad + 2, 0.2 * b))
        self.assertBox(splint.expected_bbox(p), want)

    def test_wrist_flat(self):
        p = dict(splint.PRESETS["WRIST-M"], wrist_extension_angle=0)
        wf = splint.ellipse_width(230, 0.75)
        a, b = wf / 2 + 2, 0.75 * wf / 2 + 2
        # palm ring a = 40 + 2 = 42 < forearm a; forearm trim 0.1 b is the highest trim.
        want = ((-(a + 3), 0, -(b + 3)), (a + 3, 180 + 60, 0.1 * b))
        self.assertBox(splint.expected_bbox(p), want)

    def test_thumb(self):
        p = splint.PRESETS["THUMB-M"]
        ww, wt = splint.ellipse_width(160, 0.65), splint.ellipse_width(65, 0.9)
        aw, bw = ww / 2 + 2, 0.65 * ww / 2 + 2
        at, bt = wt / 2 + 2, 0.9 * wt / 2 + 2
        c, s = math.cos(math.radians(40)), math.sin(math.radians(40))
        x_max = 0.5 * ww + (at + 3) * c + 60 * s
        y_max = 90 + (at + 3) * s + 60 * c
        want = ((-(aw + 3), 0, -(bw + 3)), (x_max, y_max, max(0.1 * bw, 0.1 * bt)))
        self.assertBox(splint.expected_bbox(p), want)

    def test_extension_angle_grows_z(self):
        flat = splint.expected_bbox(dict(splint.PRESETS["WRIST-M"], wrist_extension_angle=0))
        bent = splint.expected_bbox(dict(splint.PRESETS["WRIST-M"], wrist_extension_angle=30))
        self.assertGreater(bent[1][2], flat[1][2] + 20)
        # palm ring top: 60 sin 30 + trim cos 30, with palm b = 0.3 * 80 / 2 + 2 = 14
        self.assertAlmostEqual(bent[1][2], 60 * 0.5 + 0.1 * 14 * math.cos(math.radians(30)))


class TestPresetsFile(unittest.TestCase):
    def test_json_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = splint.write_presets(Path(tmp) / "p.json")
            data = json.loads(path.read_text())
        self.assertEqual(data["fileFormatVersion"], "1")
        self.assertEqual(sorted(data["parameterSets"]), sorted(splint.PRESETS))

    def test_values_are_strings(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = json.loads(splint.write_presets(Path(tmp) / "p.json").read_text())
        sets = data["parameterSets"]
        self.assertTrue(all(isinstance(v, str) for s in sets.values() for v in s.values()))
        self.assertEqual(sets["FINGER-TIP"]["tip_closed"], "true")
        self.assertEqual(sets["FINGER-M"]["tip_closed"], "false")
        self.assertNotIn("palm_width", sets["FINGER-M"])

    def test_invalid_preset_raises(self):
        bad = {"BAD": dict(splint.PRESETS["WRIST-M"], wall_thickness=9)}
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                splint.write_presets(Path(tmp) / "p.json", bad)


CUBE_FACES = [  # 10 mm cube, outward normals, 12 triangles
    ((0, 0, 0), (0, 10, 0), (10, 10, 0)), ((0, 0, 0), (10, 10, 0), (10, 0, 0)),
    ((0, 0, 10), (10, 0, 10), (10, 10, 10)), ((0, 0, 10), (10, 10, 10), (0, 10, 10)),
    ((0, 0, 0), (10, 0, 0), (10, 0, 10)), ((0, 0, 0), (10, 0, 10), (0, 0, 10)),
    ((0, 10, 0), (0, 10, 10), (10, 10, 10)), ((0, 10, 0), (10, 10, 10), (10, 10, 0)),
    ((0, 0, 0), (0, 0, 10), (0, 10, 10)), ((0, 0, 0), (0, 10, 10), (0, 10, 0)),
    ((10, 0, 0), (10, 10, 0), (10, 10, 10)), ((10, 0, 0), (10, 10, 10), (10, 0, 10)),
]


def write_ascii(path):
    lines = ["solid cube"]
    for tri in CUBE_FACES:
        lines += ["facet normal 0 0 0", "outer loop"]
        lines += [f"vertex {x} {y} {z}" for x, y, z in tri]
        lines += ["endloop", "endfacet"]
    Path(path).write_text("\n".join(lines + ["endsolid cube"]) + "\n")


def write_binary(path):
    data = b"\0" * 80 + struct.pack("<I", len(CUBE_FACES))
    for tri in CUBE_FACES:
        data += struct.pack("<12fH", 0, 0, 0, *[c for v in tri for c in v], 0)
    Path(path).write_bytes(data)


class TestStlAndMass(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ascii = Path(self.tmp.name) / "a.stl"
        self.binary = Path(self.tmp.name) / "b.stl"
        write_ascii(self.ascii)
        write_binary(self.binary)

    def tearDown(self):
        self.tmp.cleanup()

    def test_ascii_read(self):
        tris = splint.read_triangles(self.ascii)
        self.assertEqual(len(tris), 12)
        self.assertEqual(splint.stl_bbox(tris), ((0, 0, 0), (10, 10, 10)))

    def test_binary_read(self):
        tris = splint.read_triangles(self.binary)
        self.assertEqual(len(tris), 12)
        self.assertEqual(splint.stl_bbox(tris), ((0, 0, 0), (10, 10, 10)))

    def test_volume(self):
        for path in (self.ascii, self.binary):
            self.assertAlmostEqual(splint.stl_volume(splint.read_triangles(path)), 1000.0, places=6)

    def test_mass_petg(self):
        tris, cm3, grams = splint.mass_report(self.binary, splint.MATERIALS["PETG"])
        self.assertEqual(tris, 12)
        self.assertAlmostEqual(cm3, 1.0)
        self.assertAlmostEqual(grams, 1.27)

    def test_check_stl_bbox(self):
        p = splint.PRESETS["FINGER-M"]
        self.assertTrue(splint.check_stl(self.ascii, p))  # a cube is far from the expected box
        empty = Path(self.tmp.name) / "e.stl"
        empty.write_text("solid e\nendsolid e\n")
        self.assertEqual(splint.check_stl(empty, p), ["STL has no triangles"])


class TestCli(unittest.TestCase):
    def test_check_valid(self):
        code, out = run_cli("--check", str(HERE / "samples" / "FINGER-M.json"))
        self.assertEqual(code, 0)
        self.assertIn("proximal_width", out)

    def test_check_invalid(self):
        code, out = run_cli("--check", str(INVALID / "VAL013_slots_do_not_fit.json"))
        self.assertEqual(code, 1)
        self.assertIn("VAL013", out)

    def test_check_missing_and_usage(self):
        self.assertEqual(run_cli("--check", "no/such/file.json")[0], 2)
        self.assertEqual(run_cli("--material", "WOOD")[0], 2)
        self.assertEqual(run_cli("--only", "NOPE")[0], 2)

    def test_mass_missing(self):
        code, out = run_cli("--mass", "no/such/file.stl", "--material", "PETG")
        self.assertEqual(code, 2)
        self.assertIn("No such file", out)

    def test_mass_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            stl = Path(tmp) / "c.stl"
            write_binary(stl)
            code, out = run_cli("--mass", str(stl), "--density", "2")
        self.assertEqual(code, 0)
        self.assertIn("mass 2 g (custom, 2.00 g/cm3)", out)


if __name__ == "__main__":
    unittest.main()
