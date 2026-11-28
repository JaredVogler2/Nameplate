# Coupon C1 — quick print card

Print this **before** the nameplate. Not printed yet; everything here is the
expected (simulated) behaviour.

| | |
|---|---|
| File | `output/slim/stl/coupon_C1_print.stl` (already in bed orientation — do not rotate, do not scale) |
| Size on the bed × height | 62 × 47 mm × 26 mm |
| Material | the same black PLA / PLA+ as the nameplate |
| Nozzle / layers | 0.4 mm / 0.20 mm |
| Walls / infill | 3 walls, thin-wall handling on (Arachne), 15 % infill |
| Supports / brim | none / none |
| Generic-profile slicer figures | 1 h 47 min, 18 g (your printer will differ) |

Then:

1. Check that every slot is open and every blade is whole (drawing below).
2. From about 700 mm, eye about 180 mm above it, something light behind:
   - straight ahead you should read **R**; ladder rows 1 and 3 open, row 2 black;
   - 45° to the right you should read **A**; row 2 open, rows 1 and 3 black.
3. Photograph both views (1× lens, no editing) and note the narrowest slot that
   is open and the thinnest wall / blade that survived.

Full protocol: [docs/slim/PHYSICAL_TEST.md](../../docs/slim/PHYSICAL_TEST.md) ·
design and numbers: [docs/slim/COUPON.md](../../docs/slim/COUPON.md)

![drawing](coupon_C1_drawing.png)

| Expected at 0° | Expected at 45° right |
|---|---|
| ![R](coupon_C1_render_front_0deg.png) | ![A](coupon_C1_render_right_45deg.png) |

Files here: `coupon_C1_drawing.png` (dimensions), `coupon_C1_render_*.png`
(path-traced, one black material), `coupon_C1_raycast_*.png` (binary ray-cast
views the scores were taken from).
