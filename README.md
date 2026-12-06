# splint-generator

[![ci](https://github.com/andrew-myers-collab/splint-generator/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/splint-generator/actions/workflows/ci.yml)

> **Demonstration only. This is not a medical device. Do not use it for patient care, fitting, or fabrication.**

## Problem

Parametric orthosis demos usually show one body region, so the method is hard to compare across
shapes. This project uses one structure (validate, write a preset file, render, check the render) to
make demonstration shells for a wrist, a finger, and a thumb from a few synthetic measurements.
One OpenSCAD file builds the three shell types. One standard-library Python file validates the
parameter sets, computes the expected bounding box, drives OpenSCAD, reads the STL output, and
estimates mass. It is for engineering students, makers, and reviewers who study parametric CAD.

## Quick start

Python 3.10 or later. No packages to install.

```
python splint.py --check samples/FINGER-M.json   # validate one set, print derived values
python splint.py                                 # write presets/splint_presets.json, render if OpenSCAD exists
python splint.py --only THUMB-M                  # render one preset
python splint.py --mass out/WRIST-M.stl --material PETG
python splint.py --extra                         # extra demo sets: pad space, k ratio, joint collar
python splint.py --check samples/invalid/VAL018_slot_cuts_floor.json
python -m unittest discover -s tests -t .        # 55 tests, no OpenSCAD needed
```

On Windows, use `py -3` in place of `python`. OpenSCAD 2021.01 renders the STL and PNG files. When
OpenSCAD is not found, `splint.py` says so and exits 0. CI renders all presets on Ubuntu.

Exit codes: 0 = all valid and every render check passed (or OpenSCAD not found); 1 = a validation or
render check failed; 2 = usage error or missing file.

## Sample output

Local run without OpenSCAD:

```
Demo splint generator. DEMONSTRATION ONLY - not a medical device, not for patient use.
Wrote presets/splint_presets.json (6 synthetic presets, all valid)
  WRIST-S: wrist width 53.4 mm, forearm width 72.4 mm, expected envelope 80 x 202 x 42 mm
  WRIST-M: wrist width 61.0 mm, forearm width 83.2 mm, expected envelope 93 x 242 x 53 mm
  FINGER-M: proximal width 21.8 mm, distal width 18.4 mm, expected envelope 28 x 70 x 14 mm
  FINGER-TIP: proximal width 18.4 mm, distal width 16.1 mm, expected envelope 24 x 61 x 13 mm
  THUMB-M: wrist width 61.0 mm, thumb width 21.8 mm, expected envelope 117 x 146 x 27 mm
  THUMB-L: wrist width 68.7 mm, thumb width 25.1 mm, expected envelope 142 x 165 x 30 mm
OpenSCAD was not found on this computer. No PNG or STL was rendered.
Install OpenSCAD or set the OPENSCAD variable to its path, then run this again.
```

`--check` on an invalid set:

```
samples/invalid/VAL015_vents_overlap.json: 1 error(s)
  VAL015: vents overlap: pitch 11.8 < vent_diameter + 5
```

These images come from the `render` job of the GitHub Actions workflow (real OpenSCAD output).

| WRIST-M | FINGER-TIP | THUMB-L |
|---|---|---|
| ![WRIST-M iso](docs/WRIST-M_iso.png) | ![FINGER-TIP iso](docs/FINGER-TIP_iso.png) | ![THUMB-L iso](docs/THUMB-L_iso.png) |

## Parameters

All lengths in mm, angles in degrees, circumferences in mm measured around the limb.
A set holds the common keys plus the keys of its own type only.

| Parameter | Types | Range | Default |
|---|---|---|---|
| splint_type | all | wrist, finger, thumb | wrist |
| side | all | right, left | right |
| wall_thickness | all | 2.0..5.0 step 0.5 | 3.0 |
| clearance | all | 0..6 | 2 |
| trim_ratio | all | 0.50..0.70 | 0.55 |
| strap_slot_count | all | 0..4 integer | 2 |
| strap_slot_width | all | 10..40 | 25 |
| strap_slot_height | all | 3..6 | 4 |
| vent_count | wrist, thumb | 0..12 integer | wrist 6, thumb 2 |
| vent_diameter | wrist, thumb | 4..10 | 6 |
| forearm_length | wrist | 120..260 | 180 |
| forearm_circumference | wrist | 160..320 | 230 |
| wrist_circumference | wrist, thumb | 120..220 | 160 |
| palm_width | wrist | 60..110 | 80 |
| palm_length | wrist | 40..90 | 60 |
| wrist_extension_angle | wrist | 0..30 | 15 |
| finger_length | finger | 30..110 | 70 |
| finger_circ_proximal | finger | 40..90 | 65 |
| finger_circ_distal | finger | 35..80 | 55 |
| tip_closed | finger | true, false | false |
| thumb_length | thumb | 40..90 | 60 |
| thumb_circumference | thumb | 45..90 | 65 |
| thumb_abduction_angle | thumb | 20..60 | 40 |
| thumb_forearm_length | thumb | 40..120 | 90 |
| pad_thickness (optional) | all | 0..6 | 0 |
| k_forearm (optional) | wrist | 0.50..1.00 | 0.75 |
| k_wrist (optional) | wrist, thumb | 0.50..1.00 | 0.65 |
| k_palm (optional) | wrist | 0.20..0.50 | 0.30 |
| k_finger (optional) | finger | 0.50..1.00 | 0.90 |
| k_thumb (optional) | thumb | 0.50..1.00 | 0.90 |
| joint_collar (optional) | thumb | 0..10 | 0 |

Presets (synthetic): WRIST-S, WRIST-M (defaults), FINGER-M (`samples/FINGER-M.json`), FINGER-TIP
(closed tip), THUMB-M (defaults), THUMB-L (left, abduction 55).

Optional keys can be left out. A missing optional key takes its default, and the default gives the
old shape and the old expected bounding box. `presets/splint_presets.json` writes an optional key
only when its value is not the default, so the six presets give the same file as before.

Extra presets (synthetic, `--extra` only, written to `out/extra_presets.json`): WRIST-PAD (WRIST-M
with pad_thickness 3), FINGER-FLAT (FINGER-M with k_finger 0.7), THUMB-L-COLLAR (THUMB-L with
joint_collar 6). The six presets stay the default set.

## Validation rules

Range checks run first. Cross checks run only when all range checks pass.
L is the main section length: forearm_length (wrist), finger_length (finger), thumb_forearm_length (thumb).
Ring width is the inner ring width, limb width + 2 x (clearance + pad_thickness).

| ID | Rule |
|---|---|
| VAL001 | Unknown key, or a key of another splint_type |
| VAL002 | Missing key |
| VAL003 | Not a number (bool and string included), or not a whole number for an integer key |
| VAL004 | Outside the range, or wall_thickness not on the 0.5 step |
| VAL005 | Choice not allowed (splint_type, side, tip_closed must be a JSON boolean) |
| VAL010 | Wrist: forearm_circumference < wrist_circumference + 10 |
| VAL011 | Finger: finger_circ_distal > finger_circ_proximal |
| VAL012 | 4 x wall_thickness > the smallest ring width (the shell would close on itself) |
| VAL013 | Strap slots do not fit: n x (w + 10) + 10 > L |
| VAL014 | Finger and thumb: strap_slot_width > 0.6 x L |
| VAL015 | Vents overlap: (L - 50) / (vent_count - 1) < vent_diameter + 5 |
| VAL016 | vent_diameter > 0.4 x the smallest ring width |
| VAL017 | Wrist: palm ring width < wrist ring width - 40 (unreal taper) |
| VAL018 | A strap slot cuts the floor: `2 x trim_ratio x b(y) < 7 + strap_slot_height / 2` at a slot center y |

`samples/invalid/` holds seven sets with one planted defect each: VAL001, VAL004, VAL010, VAL011,
VAL013, VAL015, VAL018.

## Geometry and formulas

Axes: +Y distal (proximal edge at y = 0), +X radial for the right side (mirror X for left), +Z dorsal.
The shell is the volar part of an elliptic tube, kept below a trim plane.

1. Ellipse from circumference C and k = depth / width (Ramanujan, solved for width):
   `width = C / (pi/2 * (3(1+k) - sqrt((3+k)(1+3k))))`, depth = k x width.
   k: forearm 0.75, wrist 0.65, palm 0.30 (palm width is a direct input), finger 0.90, thumb 0.90.
   The optional `k_<ring>` keys replace these values.
   Inner semi-axes: a = width/2 + clearance + pad_thickness, b = depth/2 + clearance + pad_thickness.
2. Section = outer body minus inner body, cut by the trim plane `z = -b + trim_ratio x 2b` of each
   ring. The outer body is the `hull()` of two thin elliptic discs with semi-axes a + wall, b + wall.
   The inner body is the same hull with semi-axes a, b, 0.01 mm longer at each open end.
   - Wrist: forearm section (forearm ring at y = 0, wrist ring at y = forearm_length), then a hand
     section from the wrist ring to a palm ring at palm_length, turned by wrist_extension_angle
     about the X axis at the wrist.
   - Thumb: forearm section (wrist ring at both ends) plus a thumb tube that starts at the wrist
     end, 0.5 x wrist width to the radial side, turned by thumb_abduction_angle about Z.
   - Finger: one tapered section. `tip_closed = true` adds a half dome at the distal end.
3. Strap slots: rectangles through the side walls, centered at 6 mm below the trim plane, with
   pitch `(L - 20 - n*w) / (n - 1) + w`. One slot sits at L/2.
4. Vents: holes through the floor on one row along Y, evenly spaced from y = 25 to L - 25.
5. Expected bounding box: four extreme points per ring (x = +-(a + wall), z = -(b + wall), z = trim
   plane) moved by the section transform; min and max; mirror X for left. The render check passes
   when the STL box is within 1.5 mm of the expected box on all six faces.
6. Mass: signed tetrahedron volume of the STL / 1000 x density (g/cm3). Densities: PP 0.90,
   PA12 1.01, PLA 1.24, PETG 1.27, or `--density`.

## Round 1 features

Each feature has tests in `tests/test_round1.py`. Python checks run locally. The `.scad` parts and
the real renders are verified only in the GitHub Actions `render` job (OpenSCAD 2021.01), which
renders the extra presets with `python splint.py --extra` and checks each bounding box.

### Strap slot above the floor (VAL018)

For each slot center y, the inner semi-axis b(y) comes from linear interpolation between the two
rings of the main section. The trim plane is `z_t = b (2 trim_ratio - 1)` and the slot bottom is
`z_s = z_t - 6 - strap_slot_height / 2`. VAL018 fires when `z_s < -b(y) + 1`, which is
`2 trim_ratio b(y) < 7 + strap_slot_height / 2`. The message names the y value:

```
samples/invalid/VAL018_slot_cuts_floor.json: 1 error(s)
  VAL018: strap slot cuts the floor at y = 20.0
```

All six presets pass VAL018. A set with no strap slots has no VAL018 check.

### Padding space (pad_thickness)

`pad_thickness` (0..6 mm, default 0) adds to `clearance` in every ring, in `splint.py` and in
`ring_wk` of `splint_shell.scad`. The expected box grows by 2 x pad in X for a wrist shell. VAL012
and VAL016 use the padded ring widths. `--check` prints `pad space <value> mm` when the pad is above
0. Example: WRIST-PAD has an expected envelope of 99 x 243 x 56 mm (WRIST-M: 93 x 242 x 53 mm).

### Section shape ratio (k overrides)

`k_forearm`, `k_wrist`, `k_finger`, `k_thumb` (0.50..1.00) and `k_palm` (0.20..0.50) replace the
depth / width ratios in `K`. The circumference stays the same, so a lower k gives a wider, flatter
ring and a lower Z envelope. FINGER-FLAT (k_finger 0.7) is 30 x 70 x 12 mm; FINGER-M is 28 x 70 x 14
mm. A k key of another splint type is VAL001.

### Joint collar for the thumb (joint_collar)

`joint_collar` (0..10 mm, default 0, thumb only) adds the `hull()` of the first outer disc of the
thumb tube and the same disc moved `joint_collar` mm back along the tube axis. The collar is cut by
the trim plane, and the thumb and forearm inner bodies are subtracted from it. `expected_bbox` adds
the four extreme points of the moved disc. Inside the published ranges these points stay inside the
old box, so the expected box of THUMB-L-COLLAR equals the box of THUMB-L.

## Relation to parametric-orthosis-demo

This project has the same structure and CLI shape as `parametric-orthosis-demo` (`afo.py`): a
parameter table, `VALnnn`-style validation, an OpenSCAD parameter set file
(`fileFormatVersion "1"`, values as strings), renders through `-p`/`-P`, a bounding box check, and
an STL mass estimate. The code is new. The difference is the body region: three shell types share
one section builder instead of one foot-and-leg shell.

## Limits

- Demonstration shells only. No fitting advice, hinges, thermoforming, or scan input.
  `pad_thickness` only leaves space; the shell has no pad body.
- An ellipse is a coarse model of a limb section. The `k_<ring>` keys change the ratio, but each
  section is still an ellipse. The palm ring is a flat ellipse.
- VAL017 cannot fire inside the published ranges (palm_width 60 or more, wrist width 84 mm or less).
  The rule is kept and a test reaches it with a wider palm range.
- The thumb tube joins the forearm section by overlap, plus the optional straight `joint_collar`.
  There is no fillet at the joint.
- VAL018 checks the slot centers only. It uses the linear trim plane, the same as the slot cutter.
- OpenSCAD 2021.01 features only. No `minkowski()`, so edges stay sharp.
- The `.scad` parts of round 1 (pad, k, collar) were not rendered locally. Only the CI `render`
  job checks them.

## Data

All data is synthetic. The presets and sample sets are invented numbers, not taken from any person.

## License

MIT. Copyright (c) 2026 Andrew Myers. See `LICENSE`.
