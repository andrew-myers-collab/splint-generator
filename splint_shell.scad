// Parametric demo splint shell: wrist, finger, or thumb.
// DEMONSTRATION ONLY. Not a medical device. Not for patient use.
// All lengths are millimeters, angles are degrees, circumferences are measured around the limb.
// Axes for the right side: +Y distal (proximal edge at y = 0), +X radial, +Z dorsal.
// The left side is a mirror image in X.
// The shell is the volar part of an elliptic tube, kept below the trim plane.
// Language level: OpenSCAD 2021.01. Do not use features of later versions.
// Keep the formulas in step with splint.py (sections, expected_bbox).

/* [Type] */
splint_type = "wrist";        // [wrist, finger, thumb]
side = "right";               // [right, left]

/* [Shell] */
wall_thickness = 3.0;         // [2:0.5:5]
clearance = 2;                // [0:0.5:6]
trim_ratio = 0.55;            // [0.5:0.01:0.7]
// Space for padding inside the shell. Adds to clearance in every ring.
pad_thickness = 0;            // [0:0.5:6]

/* [Section shape ratio (depth / width)] */
k_forearm = 0.75;             // [0.5:0.01:1]
k_wrist = 0.65;               // [0.5:0.01:1]
k_palm = 0.30;                // [0.2:0.01:0.5]
k_finger = 0.90;              // [0.5:0.01:1]
k_thumb = 0.90;               // [0.5:0.01:1]

/* [Strap slots] */
strap_slot_count = 2;         // [0:1:4]
strap_slot_width = 25;        // [10:1:40]
strap_slot_height = 4;        // [3:0.5:6]

/* [Vents (wrist and thumb)] */
vent_count = 6;               // [0:1:12]
vent_diameter = 6;            // [4:0.5:10]

/* [Wrist] */
forearm_length = 180;         // [120:1:260]
forearm_circumference = 230;  // [160:1:320]
wrist_circumference = 160;    // [120:1:220]
palm_width = 80;              // [60:1:110]
palm_length = 60;             // [40:1:90]
wrist_extension_angle = 15;   // [0:1:30]

/* [Finger] */
finger_length = 70;           // [30:1:110]
finger_circ_proximal = 65;    // [40:1:90]
finger_circ_distal = 55;      // [35:1:80]
tip_closed = false;

/* [Thumb] */
thumb_length = 60;            // [40:1:90]
thumb_circumference = 65;     // [45:1:90]
thumb_abduction_angle = 40;   // [20:1:60]
thumb_forearm_length = 90;    // [40:1:120]
// Collar that extends the thumb tube this far back along its axis, into the forearm section.
joint_collar = 0;             // [0:0.5:10]

/* [View] */
// Path of an STL file. When set, the file shows this STL only (splint.py uses it for PNG views).
stl_file = "";

/* [Hidden] */
$fn = 64;       // a multiple of 4 puts vertices on the ellipse axes
eps = 0.01;     // disc thickness and inner body overrun
big = 1000;

assert(splint_type == "wrist" || splint_type == "finger" || splint_type == "thumb",
       "splint_type must be wrist, finger or thumb");
assert(side == "right" || side == "left", "side must be right or left");

// Ellipse width from circumference c and ratio k = depth / width (Ramanujan, solved for width).
function ell_width(c, k) = c / (PI / 2 * (3 * (1 + k) - sqrt((3 + k) * (1 + 3 * k))));

// Inner semi-axes [a, b] of a ring from a limb width and k.
function ring_wk(width, k) = [width / 2 + clearance + pad_thickness,
                              k * width / 2 + clearance + pad_thickness];
function ring(c, k) = ring_wk(ell_width(c, k), k);

// Trim plane height for a ring with inner semi-axis b.
function trim_z(r) = -r[1] + trim_ratio * 2 * r[1];

// A ring placement p = [y0, x_angle, y1]: move y0, turn about X, move y1 in the turned frame.
module place(p) {
    translate([0, p[0], 0]) rotate([p[1], 0, 0]) translate([0, p[2], 0]) children();
}

// Thin elliptic disc in the XZ plane between y0 and y1.
module disc(r, y0, y1) {
    translate([0, y0, 0]) rotate([-90, 0, 0])
        linear_extrude(height = y1 - y0) scale([r[0], r[1]]) circle(1);
}

// Box that holds the part of a ring below its trim plane.
module slab(r, y0, y1) {
    m = r + [wall_thickness + 1, wall_thickness + 1];
    translate([-m[0], y0, -m[1]]) cube([2 * m[0], y1 - y0, m[1] + trim_z(r)]);
}

// One shell section from ring r0 at placement p0 to ring r1 at placement p1.
// Children are cutters (strap slots, vents) in the section frame.
module section(r0, r1, p0, p1) {
    w = [wall_thickness, wall_thickness];
    intersection() {
        difference() {
            hull() { place(p0) disc(r0 + w, 0, eps); place(p1) disc(r1 + w, -eps, 0); }
            hull() { place(p0) disc(r0, -eps, 0); place(p1) disc(r1, 0, eps); }
            children();
        }
        hull() { place(p0) slab(r0, 0, eps); place(p1) slab(r1, -eps, 0); }
    }
}

// Strap slots through the side walls and vents through the floor of a main section of length L.
// t0 and t1 are the trim plane heights at y = 0 and y = L.
module cutters(L, t0, t1, vents) {
    n = strap_slot_count;
    sw = strap_slot_width;
    pitch = n > 1 ? (L - 20 - n * sw) / (n - 1) + sw : 0;
    if (n > 0)
        for (i = [0 : n - 1]) {
            yc = L / 2 + (i - (n - 1) / 2) * pitch;
            zc = t0 + (t1 - t0) * yc / L - 6;
            translate([-big, yc - sw / 2, zc - strap_slot_height / 2])
                cube([2 * big, sw, strap_slot_height]);
        }
    c = vent_count;
    if (vents && c > 0)
        for (i = [0 : c - 1]) {
            y = c == 1 ? L / 2 : 25 + i * (L - 50) / (c - 1);
            translate([0, y, -big]) cylinder(d = vent_diameter, h = big, $fn = 24);
        }
}

// Closed tip: half of an elliptic dome on the distal ring r at y = L.
module tip_cap(r, L) {
    w = wall_thickness;
    intersection() {
        difference() {
            translate([0, L, 0]) scale([r[0] + w, r[0] + w, r[1] + w]) sphere(1);
            translate([0, L, 0]) scale([r[0], r[0], r[1]]) sphere(1);
        }
        translate([-big, L, -big]) cube([2 * big, big, big + trim_z(r)]);
    }
}

module wrist_shell() {
    rf = ring(forearm_circumference, k_forearm);
    rw = ring(wrist_circumference, k_wrist);
    rp = ring_wk(palm_width, k_palm);
    L = forearm_length;
    section(rf, rw, [0, 0, 0], [L, 0, 0]) cutters(L, trim_z(rf), trim_z(rw), true);
    section(rw, rp, [L, 0, 0], [L, wrist_extension_angle, palm_length]);
}

module finger_shell() {
    rp = ring(finger_circ_proximal, k_finger);
    rd = ring(finger_circ_distal, k_finger);
    L = finger_length;
    section(rp, rd, [0, 0, 0], [L, 0, 0]) cutters(L, trim_z(rp), trim_z(rd), false);
    if (tip_closed) tip_cap(rd, L);
}

// Frame of the thumb tube: start at the wrist end, radial side, turned by the abduction angle.
module thumb_frame() {
    translate([0.5 * ell_width(wrist_circumference, k_wrist), thumb_forearm_length, 0])
        rotate([0, 0, -thumb_abduction_angle]) children();
}

// Joint collar: hull of the first outer thumb disc and the same disc moved joint_collar mm back,
// kept below the trim plane, minus the thumb and forearm inner bodies.
module thumb_collar(rw, rt, L) {
    w = [wall_thickness, wall_thickness];
    jc = joint_collar;
    difference() {
        thumb_frame() intersection() {
            hull() { disc(rt + w, -jc, -jc + eps); disc(rt + w, 0, eps); }
            hull() { slab(rt, -jc, -jc + eps); slab(rt, 0, eps); }
        }
        thumb_frame() hull() { disc(rt, -jc - eps, -jc); disc(rt, 0, eps); }
        hull() { disc(rw, -eps, 0); disc(rw, L, L + eps); }
    }
}

module thumb_shell() {
    rw = ring(wrist_circumference, k_wrist);
    rt = ring(thumb_circumference, k_thumb);
    L = thumb_forearm_length;
    section(rw, rw, [0, 0, 0], [L, 0, 0]) cutters(L, trim_z(rw), trim_z(rw), true);
    thumb_frame() section(rt, rt, [0, 0, 0], [thumb_length, 0, 0]);
    if (joint_collar > 0) thumb_collar(rw, rt, L);
}

module shell() {
    if (splint_type == "wrist") wrist_shell();
    else if (splint_type == "finger") finger_shell();
    else thumb_shell();
}

if (stl_file != "") {
    import(stl_file);
} else if (side == "left") {
    mirror([1, 0, 0]) shell();
} else {
    shell();
}
