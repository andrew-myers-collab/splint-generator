"""Validation, presets, expected bounding box, renders and mass estimate for the demo splint shells.

DEMONSTRATION ONLY. Not a medical device. Not for patient use.
Standard library only. Run: py -3 splint.py   (--help for all options)
"""
import argparse
import json
import math
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCAD = HERE / "splint_shell.scad"
PRESET_FILE = HERE / "presets" / "splint_presets.json"
OUT_DIR = HERE / "out"

BANNER = "Demo splint generator. DEMONSTRATION ONLY - not a medical device, not for patient use."
TYPES = ("wrist", "finger", "thumb")

# name: (min, max, kind). kind: "num", "int" (whole number) or "half" (step 0.5).
RANGES = {
    "wall_thickness": (2.0, 5.0, "half"),
    "clearance": (0, 6, "num"),
    "trim_ratio": (0.50, 0.70, "num"),
    "strap_slot_count": (0, 4, "int"),
    "strap_slot_width": (10, 40, "num"),
    "strap_slot_height": (3, 6, "num"),
    "vent_count": (0, 12, "int"),
    "vent_diameter": (4, 10, "num"),
    "forearm_length": (120, 260, "num"),
    "forearm_circumference": (160, 320, "num"),
    "wrist_circumference": (120, 220, "num"),
    "palm_width": (60, 110, "num"),
    "palm_length": (40, 90, "num"),
    "wrist_extension_angle": (0, 30, "num"),
    "finger_length": (30, 110, "num"),
    "finger_circ_proximal": (40, 90, "num"),
    "finger_circ_distal": (35, 80, "num"),
    "thumb_length": (40, 90, "num"),
    "thumb_circumference": (45, 90, "num"),
    "thumb_abduction_angle": (20, 60, "num"),
    "thumb_forearm_length": (40, 120, "num"),
}

# name: allowed values.
CHOICES = {"splint_type": TYPES, "side": ("right", "left"), "tip_closed": (True, False)}

COMMON_KEYS = ("splint_type", "side", "wall_thickness", "clearance", "trim_ratio",
               "strap_slot_count", "strap_slot_width", "strap_slot_height")
TYPE_KEYS = {
    "wrist": ("vent_count", "vent_diameter", "forearm_length", "forearm_circumference",
              "wrist_circumference", "palm_width", "palm_length", "wrist_extension_angle"),
    "finger": ("finger_length", "finger_circ_proximal", "finger_circ_distal", "tip_closed"),
    "thumb": ("vent_count", "vent_diameter", "wrist_circumference", "thumb_length",
              "thumb_circumference", "thumb_abduction_angle", "thumb_forearm_length"),
}
ALL_KEYS = set(COMMON_KEYS).union(*TYPE_KEYS.values())

COMMON_DEFAULTS = {"side": "right", "wall_thickness": 3.0, "clearance": 2, "trim_ratio": 0.55,
                   "strap_slot_count": 2, "strap_slot_width": 25, "strap_slot_height": 4}
TYPE_DEFAULTS = {
    "wrist": {"vent_count": 6, "vent_diameter": 6, "forearm_length": 180,
              "forearm_circumference": 230, "wrist_circumference": 160, "palm_width": 80,
              "palm_length": 60, "wrist_extension_angle": 15},
    "finger": {"finger_length": 70, "finger_circ_proximal": 65, "finger_circ_distal": 55,
               "tip_closed": False},
    "thumb": {"vent_count": 2, "vent_diameter": 6, "wrist_circumference": 160, "thumb_length": 60,
              "thumb_circumference": 65, "thumb_abduction_angle": 40, "thumb_forearm_length": 90},
}

# Depth / width ratio of each ring ellipse.
K = {"forearm": 0.75, "wrist": 0.65, "palm": 0.30, "finger": 0.90, "thumb": 0.90}

# Optional keys (round 1). A missing optional key takes its default; the default gives the old shape.
RANGES.update({
    "pad_thickness": (0, 6, "num"),
    "k_forearm": (0.50, 1.00, "num"), "k_wrist": (0.50, 1.00, "num"),
    "k_finger": (0.50, 1.00, "num"), "k_thumb": (0.50, 1.00, "num"),
    "k_palm": (0.20, 0.50, "num"),
    "joint_collar": (0, 10, "num"),
})
OPTIONAL_COMMON = {"pad_thickness": 0}
OPTIONAL_TYPE = {
    "wrist": {"k_forearm": K["forearm"], "k_wrist": K["wrist"], "k_palm": K["palm"]},
    "finger": {"k_finger": K["finger"]},
    "thumb": {"k_wrist": K["wrist"], "k_thumb": K["thumb"], "joint_collar": 0},
}
ALL_KEYS = ALL_KEYS.union(OPTIONAL_COMMON, *OPTIONAL_TYPE.values())


def optional_defaults(splint_type):
    """Return the optional keys of one splint type with their defaults."""
    return {**OPTIONAL_COMMON, **OPTIONAL_TYPE.get(splint_type, {})}


def opt(p, name):
    """Value of an optional key, or its default when the set does not have it."""
    return p.get(name, optional_defaults(p["splint_type"])[name])


def kval(p, ring_name):
    """Depth / width ratio of one ring: the k_<ring> override or the value in K."""
    return opt(p, "k_" + ring_name)


def defaults(splint_type):
    """Return the default parameter set of one splint type."""
    return {"splint_type": splint_type, **COMMON_DEFAULTS, **TYPE_DEFAULTS[splint_type]}


# Six synthetic presets. Not taken from any person.
PRESETS = {
    "WRIST-S": dict(defaults("wrist"), wall_thickness=2.5, clearance=1.5, trim_ratio=0.6,
                    strap_slot_width=20, vent_count=4, vent_diameter=5, forearm_length=150,
                    forearm_circumference=200, wrist_circumference=140, palm_width=70,
                    palm_length=50, wrist_extension_angle=10),
    "WRIST-M": defaults("wrist"),
    "FINGER-M": dict(defaults("finger"), side="left", wall_thickness=2.0, clearance=1,
                     strap_slot_count=1, strap_slot_width=12, strap_slot_height=3),
    "FINGER-TIP": dict(defaults("finger"), wall_thickness=2.0, clearance=1, trim_ratio=0.6,
                       strap_slot_count=1, strap_slot_width=10, strap_slot_height=3,
                       finger_length=50, finger_circ_proximal=55, finger_circ_distal=48,
                       tip_closed=True),
    "THUMB-M": defaults("thumb"),
    "THUMB-L": dict(defaults("thumb"), side="left", wall_thickness=3.5, strap_slot_width=30,
                    vent_count=3, wrist_circumference=180, thumb_length=70,
                    thumb_circumference=75, thumb_abduction_angle=55, thumb_forearm_length=110),
}

# Extra demonstration sets for the round 1 keys. They render only with --extra.
EXTRA_PRESETS = {
    "WRIST-PAD": dict(PRESETS["WRIST-M"], pad_thickness=3),
    "FINGER-FLAT": dict(PRESETS["FINGER-M"], k_finger=0.7),
    "THUMB-L-COLLAR": dict(PRESETS["THUMB-L"], joint_collar=6),
}
EXTRA_PRESET_FILE = OUT_DIR / "extra_presets.json"

# Typical handbook densities in g/cm3 for generic polymers.
MATERIALS = {"PP": 0.90, "PA12": 1.01, "PLA": 1.24, "PETG": 1.27}

# OpenSCAD camera rotations (x, y, z in degrees). "side" looks at the radial (+X) face.
VIEWS = {"iso": (55, 0, 25), "side": (90, 0, 90)}
IMAGE_ARGS = ["--render", "--imgsize=800,600", "--autocenter", "--viewall", "--colorscheme=Tomorrow"]
BBOX_TOL = 1.5


# ---------------------------------------------------------------- geometry

def ellipse_width(c, k):
    """Width of an ellipse with perimeter c and depth/width ratio k (Ramanujan, solved for width)."""
    return c / (math.pi / 2 * (3 * (1 + k) - math.sqrt((3 + k) * (1 + 3 * k))))


def ring(width, k, clearance):
    """Inner semi-axes (a, b) of a ring around a limb of this width."""
    return (width / 2 + clearance, k * width / 2 + clearance)


def trim_z(b, ratio):
    """Height of the trim plane for a ring with inner semi-axis b."""
    return -b + ratio * 2 * b


def widths(p):
    """Return the limb ellipse widths of a set, by ring name."""
    t = p["splint_type"]
    if t == "wrist":
        return {"wrist": ellipse_width(p["wrist_circumference"], kval(p, "wrist")),
                "forearm": ellipse_width(p["forearm_circumference"], kval(p, "forearm")),
                "palm": p["palm_width"]}
    if t == "finger":
        return {"proximal": ellipse_width(p["finger_circ_proximal"], kval(p, "finger")),
                "distal": ellipse_width(p["finger_circ_distal"], kval(p, "finger"))}
    return {"wrist": ellipse_width(p["wrist_circumference"], kval(p, "wrist")),
            "thumb": ellipse_width(p["thumb_circumference"], kval(p, "thumb"))}


def main_length(p):
    """Length L of the main section (the one with the strap slots and vents)."""
    return p[{"wrist": "forearm_length", "finger": "finger_length",
              "thumb": "thumb_forearm_length"}[p["splint_type"]]]


def sections(p):
    """Return the shell sections as (r0, r1, place0, place1, frame) tuples.

    r = inner semi-axes (a, b). place = (y0, x_angle, y1): move y0, turn about X, move y1.
    frame = (tx, ty, z_angle) applied after the placement, or None. Same order as the SCAD file.
    """
    t, c = p["splint_type"], p["clearance"] + opt(p, "pad_thickness")
    w = widths(p)
    if t == "wrist":
        rf = ring(w["forearm"], kval(p, "forearm"), c)
        rw = ring(w["wrist"], kval(p, "wrist"), c)
        rp = ring(w["palm"], kval(p, "palm"), c)
        fl = p["forearm_length"]
        return [(rf, rw, (0, 0, 0), (fl, 0, 0), None),
                (rw, rp, (fl, 0, 0), (fl, p["wrist_extension_angle"], p["palm_length"]), None)]
    if t == "finger":
        rp = ring(w["proximal"], kval(p, "finger"), c)
        rd = ring(w["distal"], kval(p, "finger"), c)
        return [(rp, rd, (0, 0, 0), (p["finger_length"], 0, 0), None)]
    rw = ring(w["wrist"], kval(p, "wrist"), c)
    rt = ring(w["thumb"], kval(p, "thumb"), c)
    fl = p["thumb_forearm_length"]
    frame = (0.5 * w["wrist"], fl, -p["thumb_abduction_angle"])
    return [(rw, rw, (0, 0, 0), (fl, 0, 0), None),
            (rt, rt, (0, 0, 0), (p["thumb_length"], 0, 0), frame)]


def rot_x(pt, deg):
    x, y, z = pt
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (x, y * c - z * s, y * s + z * c)


def rot_z(pt, deg):
    x, y, z = pt
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (x * c - y * s, x * s + y * c, z)


def to_world(pt, place, frame=None):
    """Move a ring-local point by its placement, then by the section frame."""
    x, y, z = rot_x((pt[0], pt[1] + place[2], pt[2]), place[1])
    pt = (x, y + place[0], z)
    if frame:
        x, y, z = rot_z(pt, frame[2])
        pt = (x + frame[0], y + frame[1], z)
    return pt


def ring_points(p):
    """World points that set the bounding box: four extreme points per ring (right side)."""
    wall, ratio = p["wall_thickness"], p["trim_ratio"]
    pts = []
    for r0, r1, pl0, pl1, frame in sections(p):
        for (a, b), pl in ((r0, pl0), (r1, pl1)):
            for x, z in ((a + wall, 0), (-(a + wall), 0), (0, -(b + wall)), (0, trim_z(b, ratio))):
                pts.append(to_world((x, 0, z), pl, frame))
    if p["splint_type"] == "finger" and p["tip_closed"]:
        a = sections(p)[0][1][0]
        pts.append((0, p["finger_length"] + a + wall, 0))  # tip of the half dome
    if p["splint_type"] == "thumb" and opt(p, "joint_collar") > 0:
        # Collar: the first outer disc of the thumb tube, moved joint_collar mm back on the tube axis.
        (a, b), _, _, _, frame = sections(p)[1]
        y = -opt(p, "joint_collar")
        for x, z in ((a + wall, 0), (-(a + wall), 0), (0, -(b + wall)), (0, trim_z(b, ratio))):
            pts.append(to_world((x, y, z), (0, 0, 0), frame))
    return pts


def expected_bbox(p):
    """Return ((xmin, ymin, zmin), (xmax, ymax, zmax)) of the shell."""
    pts = ring_points(p)
    lo = [min(q[i] for q in pts) for i in range(3)]
    hi = [max(q[i] for q in pts) for i in range(3)]
    if p["side"] == "left":
        lo[0], hi[0] = -hi[0], -lo[0]
    return tuple(lo), tuple(hi)


def slot_centers(p):
    """Y centers of the strap slots along the main section."""
    n, w, L = p["strap_slot_count"], p["strap_slot_width"], main_length(p)
    if n == 0:
        return []
    pitch = (L - 20 - n * w) / (n - 1) + w if n > 1 else 0
    return [L / 2 + (i - (n - 1) / 2) * pitch for i in range(n)]


def vent_centers(p):
    """Y centers of the vents along the main section."""
    n = p.get("vent_count", 0)
    L = main_length(p)
    if n == 0:
        return []
    if n == 1:
        return [L / 2]
    return [25 + i * (L - 50) / (n - 1) for i in range(n)]


def derived(p):
    """Return the derived values of a valid set, rounded for display."""
    d = {f"{name}_width": v for name, v in widths(p).items()}
    d["main_length"] = main_length(p)
    rings = []
    for r0, r1, *_ in sections(p):
        rings += [r0, r1]
    d["smallest_ring_width"] = min(2 * a for a, _ in rings)
    d["trim_plane_proximal"] = trim_z(rings[0][1], p["trim_ratio"])
    d["slot_centers"] = slot_centers(p)
    d["slot_z"] = [trim_z(rings[0][1], p["trim_ratio"])
                   + (trim_z(rings[1][1], p["trim_ratio"]) - trim_z(rings[0][1], p["trim_ratio"]))
                   * y / d["main_length"] - 6 for y in d["slot_centers"]]
    d["vent_centers"] = vent_centers(p)
    if opt(p, "pad_thickness") > 0:
        d["pad_space"] = opt(p, "pad_thickness")
    lo, hi = expected_bbox(p)
    d["bbox_min"], d["bbox_max"] = lo, hi
    d["envelope"] = tuple(hi[i] - lo[i] for i in range(3))
    return d


# ---------------------------------------------------------------- validation

def _value_error(name, v):
    """Return the range error of one present key, or None."""
    if name in CHOICES:
        options = CHOICES[name]
        if not any(v is o if isinstance(o, bool) else (v == o and isinstance(v, str))
                   for o in options):
            return f"VAL005: {name}: {v!r} is not one of {', '.join(map(str, options))}"
        return None
    lo, hi, kind = RANGES[name]
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return f"VAL003: {name}: not a number ({v!r})"
    if kind == "int" and v != int(v):
        return f"VAL003: {name}: must be a whole number ({v})"
    if not lo <= v <= hi:
        return f"VAL004: {name}: {v} is outside {lo}..{hi}"
    if kind == "half" and v * 2 != int(v * 2):
        return f"VAL004: {name}: {v} is not on the 0.5 step"
    return None


def _range_errors(p):
    errors = []
    t = p.get("splint_type")
    t_ok = t in TYPES
    optional = optional_defaults(t) if t_ok else {}
    allowed = set(COMMON_KEYS) | set(optional) | (set(TYPE_KEYS[t]) if t_ok else ALL_KEYS)
    for name in sorted(set(p) - allowed):
        if name in ALL_KEYS:
            errors.append(f"VAL001: {name}: not a key of splint_type {t}")
        else:
            errors.append(f"VAL001: {name}: unknown key")
    needed = COMMON_KEYS + (TYPE_KEYS[t] if t_ok else ())
    for name in needed:
        if name not in p:
            errors.append(f"VAL002: {name}: missing")
            continue
        err = _value_error(name, p[name])
        if err:
            errors.append(err)
    for name in optional:  # optional keys: no VAL002 when missing
        err = _value_error(name, p[name]) if name in p else None
        if err:
            errors.append(err)
    return errors


def validate(p):
    """Return a list of "ID: message" strings. An empty list means the set is valid."""
    if not isinstance(p, dict):
        return ["VAL003: the parameter set must be a JSON object"]
    errors = _range_errors(p)
    if errors:
        return errors  # cross checks need valid values
    t = p["splint_type"]
    d = derived(p)
    L, wall = d["main_length"], p["wall_thickness"]
    n, sw = p["strap_slot_count"], p["strap_slot_width"]
    if t == "wrist" and p["forearm_circumference"] < p["wrist_circumference"] + 10:
        errors.append("VAL010: forearm_circumference must be at least wrist_circumference + 10")
    if t == "finger" and p["finger_circ_distal"] > p["finger_circ_proximal"]:
        errors.append("VAL011: finger_circ_distal must not exceed finger_circ_proximal")
    if 4 * wall > d["smallest_ring_width"]:
        errors.append(f"VAL012: 4 x wall_thickness exceeds the smallest ring width "
                      f"{d['smallest_ring_width']:.1f} (the shell would close on itself)")
    if n >= 1 and n * (sw + 10) + 10 > L:
        errors.append(f"VAL013: {n} strap slots of width {sw} do not fit in the main section ({L} mm)")
    if t in ("finger", "thumb") and n >= 1 and sw > 0.6 * L:
        errors.append(f"VAL014: strap_slot_width {sw} exceeds 0.6 x main section length ({0.6 * L:.1f})")
    if t in ("wrist", "thumb"):
        c, vd = p["vent_count"], p["vent_diameter"]
        if c >= 2 and (L - 50) / (c - 1) < vd + 5:
            errors.append(f"VAL015: vents overlap: pitch {(L - 50) / (c - 1):.1f} < vent_diameter + 5")
        if c >= 1 and vd > 0.4 * d["smallest_ring_width"]:
            errors.append(f"VAL016: vent_diameter exceeds 0.4 x the smallest ring width "
                          f"({0.4 * d['smallest_ring_width']:.1f})")
    if t == "wrist":
        palm_ring = p["palm_width"] + 2 * p["clearance"]
        wrist_ring = d["wrist_width"] + 2 * p["clearance"]
        if palm_ring < wrist_ring - 40:
            errors.append(f"VAL017: palm ring width {palm_ring:.1f} is less than wrist ring width "
                          f"- 40 ({wrist_ring - 40:.1f})")
    for y in d["slot_centers"]:
        if slot_cuts_floor(p, y):
            errors.append(f"VAL018: strap slot cuts the floor at y = {y:.1f}")
    return errors


def slot_cuts_floor(p, y):
    """True when the strap slot at y comes closer than 1 mm to the inner floor (z = -b)."""
    r0, r1 = sections(p)[0][:2]
    b = r0[1] + (r1[1] - r0[1]) * y / main_length(p)  # inner semi-axis, linear between the rings
    z_slot = trim_z(b, p["trim_ratio"]) - 6 - p["strap_slot_height"] / 2
    return z_slot < -b + 1


# ---------------------------------------------------------------- files

def _scad_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def write_presets(path=PRESET_FILE, presets=None):
    """Validate all sets and write them as an OpenSCAD parameter set file."""
    presets = PRESETS if presets is None else presets
    for name, p in presets.items():
        errs = validate(p)
        if errs:
            raise ValueError(f"preset {name} is invalid: {errs}")
    def keep(p, k, v):  # write an optional key only when it is not its default
        o = optional_defaults(p["splint_type"])
        return k not in o or v != o[k]
    data = {"fileFormatVersion": "1",
            "parameterSets": {n: {k: _scad_value(v) for k, v in p.items() if keep(p, k, v)}
                              for n, p in presets.items()}}
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path


def read_triangles(path):
    """Return the triangles (three xyz tuples each) of an ASCII or binary STL file."""
    data = Path(path).read_bytes()
    if len(data) >= 84:
        count = struct.unpack_from("<I", data, 80)[0]
        if len(data) == 84 + 50 * count:  # binary layout
            out = []
            for i in range(count):
                f = struct.unpack_from("<12f", data, 84 + 50 * i)
                out.append((f[3:6], f[6:9], f[9:12]))
            return out
    verts = [tuple(float(x) for x in line.split()[1:4])
             for line in data.decode("ascii", errors="replace").splitlines()
             if line.strip().startswith("vertex")]
    return [tuple(verts[i:i + 3]) for i in range(0, len(verts) - 2, 3)]


def stl_bbox(tris):
    """Return (min_xyz, max_xyz) of a triangle list, or None when it is empty."""
    verts = [v for t in tris for v in t]
    if not verts:
        return None
    return (tuple(min(v[i] for v in verts) for i in range(3)),
            tuple(max(v[i] for v in verts) for i in range(3)))


def stl_volume(tris):
    """Volume in mm3 of a closed mesh: sum of signed tetrahedra to the origin."""
    total = 0.0
    for (ax, ay, az), (bx, by, bz), (cx, cy, cz) in tris:
        total += ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
    return abs(total) / 6.0


def mass_report(path, density):
    """Return (triangle count, volume in cm3, mass in g) of an STL file."""
    tris = read_triangles(path)
    cm3 = stl_volume(tris) / 1000.0
    return len(tris), cm3, cm3 * density


def check_stl(path, p, tol=BBOX_TOL):
    """Compare the STL bounding box with the expected box. Return a list of problems."""
    box = stl_bbox(read_triangles(path))
    if box is None:
        return ["STL has no triangles"]
    exp = expected_bbox(p)
    problems = []
    for side in (0, 1):
        for axis in range(3):
            got, want = box[side][axis], exp[side][axis]
            if abs(got - want) > tol:
                problems.append(f"bbox {('min', 'max')[side]} {'xyz'[axis]}: "
                                f"got {got:.2f}, expected {want:.2f}")
    return problems


def check_png(path):
    """Return a list of problems with a PNG file. Empty means OK."""
    path = Path(path)
    if not path.is_file():
        return [f"no {path.name}"]
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return [f"{path.name} is not a PNG file"]
    if len(data) < 2000:
        return [f"{path.name} is too small ({len(data)} bytes)"]
    return []


# ---------------------------------------------------------------- OpenSCAD

def find_openscad():
    """Return the path of an OpenSCAD executable, or None."""
    env = os.environ.get("OPENSCAD")
    if env and Path(env).is_file():
        return env
    for name in ("openscad", "openscad.com"):
        found = shutil.which(name)
        if found:
            return found
    for base in (os.environ.get("ProgramFiles", ""), "/usr/bin", "/usr/local/bin",
                 "/Applications/OpenSCAD.app/Contents/MacOS"):
        for exe in ("OpenSCAD/openscad.com", "OpenSCAD/openscad.exe", "openscad", "OpenSCAD"):
            cand = Path(base) / exe
            if base and cand.is_file():
                return str(cand)
    return None


def stl_command(exe, name, stl, preset_file=PRESET_FILE):
    return [exe, "-p", str(preset_file), "-P", name, "-o", str(stl), str(SCAD)]


def png_command(exe, stl, png, view, side="right"):
    rx, ry, rz = VIEWS[view]
    if view == "side" and side == "left":
        rz = 270  # the radial face is -X on a left shell
    proj = "p" if view == "iso" else "o"
    return [exe] + IMAGE_ARGS + [f"--camera=0,0,0,{rx},{ry},{rz},500", f"--projection={proj}",
                                 "-D", f'stl_file="{Path(stl).resolve().as_posix()}"',
                                 "-o", str(png), str(SCAD)]


def _run(cmd, out):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not Path(out).exists():
        print(f"  OpenSCAD failed for {Path(out).name}:\n{r.stderr[-800:]}")
        return False
    return True


def render_one(exe, name, p, material, density, preset_file=PRESET_FILE):
    """Render the STL and two PNG views of one preset. Return a list of problems."""
    OUT_DIR.mkdir(exist_ok=True)
    stl = OUT_DIR / f"{name}.stl"
    if not _run(stl_command(exe, name, stl, preset_file), stl):
        return ["no STL"]
    problems = check_stl(stl, p)
    for view in VIEWS:
        png = OUT_DIR / f"{name}_{view}.png"
        _run(png_command(exe, stl, png, view, p["side"]), png)
        problems += check_png(png)
    tris, cm3, grams = mass_report(stl, density)
    if cm3 <= 0:
        problems.append("STL volume is zero")
    status = "checks OK" if not problems else "; ".join(problems)
    print(f"  {name}: {tris} triangles, {status}, volume {cm3:.1f} cm3, "
          f"mass {grams:.0f} g ({material}, {density:.2f} g/cm3)")
    return problems


# ---------------------------------------------------------------- CLI

def summary(name, p):
    """One line with the main widths and the expected envelope of a preset."""
    d = derived(p)
    w = widths(p)
    parts = [f"{k} width {v:.1f} mm" for k, v in w.items() if k != "palm"]
    size = " x ".join(f"{v:.0f}" for v in d["envelope"])
    return f"  {name}: {', '.join(parts)}, expected envelope {size} mm"


def _fmt(v):
    if isinstance(v, float):
        return f"{v:.2f}"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_fmt(x) for x in v) + "]"
    return str(v)


def cmd_check(path):
    path = Path(path)
    if not path.is_file():
        print(f"No such file: {path}")
        return 2
    try:
        p = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        print(f"{path}: not valid JSON ({exc})")
        return 2
    errors = validate(p)
    if errors:
        print(f"{path}: {len(errors)} error(s)")
        for e in errors:
            print(f"  {e}")
        return 1
    print(f"{path}: valid {p['splint_type']} set ({p['side']})")
    for k, v in derived(p).items():
        print(f"  pad space {v:g} mm" if k == "pad_space" else f"  {k}: {_fmt(v)}")
    return 0


def cmd_mass(path, material, density):
    if not Path(path).is_file():
        print(f"No such file: {path}")
        return 2
    tris, cm3, grams = mass_report(path, density)
    print(f"{path}: {tris} triangles, volume {cm3:.1f} cm3, mass {grams:.0f} g "
          f"({material}, {density:.2f} g/cm3)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Demo splint shell generator (not a medical device).")
    ap.add_argument("--check", metavar="FILE.json", help="validate one parameter set and print derived values")
    ap.add_argument("--mass", metavar="STL", help="print volume and mass of one STL file")
    ap.add_argument("--material", choices=sorted(MATERIALS), default="PP",
                    help="material for the mass estimate (default PP)")
    ap.add_argument("--density", type=float, metavar="G_CM3", help="density in g/cm3; overrides --material")
    ap.add_argument("--only", metavar="NAME", help="render one preset only")
    ap.add_argument("--extra", action="store_true",
                    help="use the extra demonstration presets (pad, k ratio, joint collar) in place of the six")
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    if args.density is not None:
        if not (math.isfinite(args.density) and args.density > 0):
            print("--density must be a positive number")
            return 2
        material, density = "custom", args.density
    else:
        material, density = args.material, MATERIALS[args.material]
    presets = EXTRA_PRESETS if args.extra else PRESETS
    if args.only is not None and args.only not in presets:
        print(f"Unknown preset {args.only}. Choose from: {', '.join(presets)}")
        return 2

    print(BANNER)
    if args.check:
        return cmd_check(args.check)
    if args.mass:
        return cmd_mass(args.mass, material, density)

    if args.extra:
        preset_file = write_presets(EXTRA_PRESET_FILE, EXTRA_PRESETS)
        print(f"Wrote {preset_file.relative_to(HERE).as_posix()} "
              f"({len(EXTRA_PRESETS)} extra synthetic presets, all valid)")
    else:
        preset_file = write_presets()
        print(f"Wrote {preset_file.relative_to(HERE).as_posix()} "
              f"({len(PRESETS)} synthetic presets, all valid)")
    names = [args.only] if args.only else list(presets)
    for name in names:
        print(summary(name, presets[name]))
    exe = find_openscad()
    if exe is None:
        print("OpenSCAD was not found on this computer. No PNG or STL was rendered.")
        print("Install OpenSCAD or set the OPENSCAD variable to its path, then run this again.")
        return 0
    print(f"Rendering with {exe}")
    ok = True
    for name in names:
        ok = not render_one(exe, name, presets[name], material, density, preset_file) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
