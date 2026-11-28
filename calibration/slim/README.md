# Coupon C2 — quick print card

Print this **before** the nameplate. Not printed yet; everything here is the
expected (simulated) behaviour.

| | |
|---|---|
| File | `output/slim/stl/coupon_C2_print.stl` (already in bed orientation — do not rotate, do not scale) |
| Size on the bed × height | 62 × 47 mm × 26 mm |
| Material | the same black PLA / PLA+ as the nameplate (a white PLA+ coupon is a print test only: [PHYSICAL_TEST §0](../../docs/slim/PHYSICAL_TEST.md)) |
| Nozzle / layers | 0.4 mm / 0.20 mm |
| Walls / infill | 3 walls, thin-wall handling on (Arachne), 15 % infill |
| Supports / brim | **off** / none — supports inside the slots could never be removed |
| Generic-profile slicer figures | 1 h 56 min, 19 g (a deliberately slow generic profile; ElegooSlicer reports its own figures for your printer) |

Then:

1. Check that every slot is open and every blade is whole (drawing below).
   Rows 1–3 are straight-sided: a slot measures the same on the front and on
   the back face (within 1.5 %).
2. Look along each orange **row 4** slot from the front right, along its own
   slant (50°, 55°, 60°): note the steepest one whose lower wall is still clean.
   The nameplate's steepest walls lean 50°–60°.
3. From about 700 mm, eye about 180 mm above it, something light behind:
   - straight ahead you should read **R**; ladder rows 1 and 3 open, row 2 black;
   - 45° to the right you should read **A**; row 2 open, rows 1 and 3 black.
   Row 4 stays dark from both places.
4. Photograph both views (1× lens, no editing) and note the narrowest slot that
   is open and the thinnest wall / blade that survived.

Full protocol: [docs/slim/PHYSICAL_TEST.md](../../docs/slim/PHYSICAL_TEST.md) ·
design and numbers: [docs/slim/COUPON.md](../../docs/slim/COUPON.md)

![drawing](coupon_C2_drawing.png)

| Expected at 0° | Expected at 45° right |
|---|---|
| ![R](coupon_C2_render_front_0deg.png) | ![A](coupon_C2_render_right_45deg.png) |

Files here: `coupon_C2_drawing.png` (dimensions), `coupon_C2_render_*.png`
(path-traced, one black material), `coupon_C2_raycast_*.png` (binary ray-cast
views the scores were taken from).
