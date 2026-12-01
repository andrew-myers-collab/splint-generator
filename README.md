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
python -m unittest discover -s tests -t .        # 36 tests, no OpenSCAD needed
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

Presets (synthetic): WRIST-S, WRIST-M (defaults), FINGER-M (`samples/FINGER-M.json`), FINGER-TIP
(closed tip), THUMB-M (defaults), THUMB-L (left, abduction 55).

## Validation rules

Range checks run first. Cross checks run only when all range checks pass.
L is the main section length: forearm_length (wrist), finger_length (finger), thumb_forearm_length (thumb).
Ring width is the inner ring width, limb width + 2 x clearance.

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

`samples/invalid/` holds six sets with one planted defect each: VAL001, VAL004, VAL010, VAL011,
VAL013, VAL015.

## Geometry and formulas

Axes: +Y distal (proximal edge at y = 0), +X radial for the right side (mirror X for left), +Z dorsal.
The shell is the volar part of an elliptic tube, kept below a trim plane.

1. Ellipse from circumference C and k = depth / width (Ramanujan, solved for width):
   `width = C / (pi/2 * (3(1+k) - sqrt((3+k)(1+3k))))`, depth = k x width.
   k: forearm 0.75, wrist 0.65, palm 0.30 (palm width is a direct input), finger 0.90, thumb 0.90.
   Inner semi-axes: a = width/2 + clearance, b = depth/2 + clearance.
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

## Relation to parametric-orthosis-demo

This project has the same structure and CLI shape as `parametric-orthosis-demo` (`afo.py`): a
parameter table, `VALnnn`-style validation, an OpenSCAD parameter set file
(`fileFormatVersion "1"`, values as strings), renders through `-p`/`-P`, a bounding box check, and
an STL mass estimate. The code is new. The difference is the body region: three shell types share
one section builder instead of one foot-and-leg shell.

## Limits

- Demonstration shells only. No fitting advice, padding, hinges, thermoforming, or scan input.
- An ellipse is a coarse model of a limb section. The palm ring is a flat ellipse.
- VAL017 cannot fire inside the published ranges (palm_width 60 or more, wrist width 84 mm or less).
  The rule is kept and a test reaches it with a wider palm range.
- The thumb tube joins the forearm section by overlap only. There is no fillet at the joint.
- Validation does not check that a very low strap slot stays above the floor. The presets keep it there.
- OpenSCAD 2021.01 features only. No `minkowski()`, so edges stay sharp.

## Data

All data is synthetic. The presets and sample sets are invented numbers, not taken from any person.

## License

MIT. Copyright (c) 2026 Andrew Myers. See `LICENSE`.
