# Hammond 1590BB lid-PCB mechanical drawings

The PCB is sandwiched between the 1590BB box rim and the original diecast
lid. The lid is the outer shield; its four 6-32 screws pass through the PCB
and clamp the stack.

Use the KiCad footprint `wa1hco:Hammond_1590BB_Lid_PCB` from
[wa1hco/kicad-libraries](https://github.com/wa1hco/kicad-libraries). Place it
at the board origin, 0°. Do not edit the existing board file until you are
ready — drop the footprint in, then assign pads `MH1`–`MH4`, `RING_F` and
`RING_B` to GND. Connector clearance holes are omitted until the layout is
fixed.

## Drawings

| Sheet | File | Contents |
| --- | --- | --- |
| A | `1590BB-PCB-outline.pdf` / `.png` | Edge.Cuts, screw holes, mask-off ground ring, usable area |
| B | `1590BB-box-rim-top.pdf` / `.png` | Box rim looking in: bosses, inside dimensions |
| C | `1590BB-lid-mask-ring.pdf` / `.png` | Outer face of the PCB: soldermask removed at the perimeter |

## Key dimensions (mm)

Source: [Hammond 1590BB drawing](https://www.hammfg.com/pdf/1590bb.pdf) (2016-08-26), unless noted as estimated.

| Item | Size | Source |
| --- | --- | --- |
| Outer (box and lid) | 119.50 × 94.00 × 34.00 | Top view / A-A |
| Box body height | 30.00 | Section B-B |
| Lid thickness / register | 4.00 / 2.00 | Inside lid side view |
| Inside height | 29.75 | Section A-A |
| Inside, mid-cavity | 112.66 × 87.16 | B-B “INSIDE LENGTH”, A-A “INSIDE WIDTH” |
| Inside at rim | 113.83 × 89.50 | INSIDE BOX view |
| Between bosses | 103.50 × 78.00 | INSIDE BOX view |
| 6-32 screw centres | 109.50 × 84.00 | Top view / inside lid |
| Lid holes | Ø4.00 | Inside lid |
| Boss thread / lead | 6-32 UNC × 11.00, Ø3.50 × 3.00 | INSIDE BOX view |
| Lid inner recess | 110.36 × 84.86 | Inside lid |
| Lid flange | 4.57 computed, 4.69 mid-side as drawn | Inside lid |
| Floor (base) thickness | 2.25 | Section B-B — not the side wall |
| Outer corner radius | R8.0 estimated | Not on the drawing; confirm with a caliper |

## Assumptions to check before ordering boards

1. **Outline vs lid lip.** Edge.Cuts matches the box/lid *outer* size (119.50 × 94.00). A 1.6 mm PCB between the rim and the lid will sit the lid proud by about the board thickness, so the 2 mm lid register may not fully drop into the rebate. If the board binds, shrink 0.3–0.5 mm per side and re-check with a caliper.
2. **Outer corner R8.0** is estimated so a Ø4.00 hole 5.00 mm from each edge keeps about 1.8 mm of material. Measure a real 1590BB lid before a production panel.
3. **F.Cu vs B.Cu.** The footprint is written with F.Cu against the box rim (parts face into the box) and B.Cu against the lid. Flip the footprint if your board’s layer stack is the other way up.
4. **No connector holes yet.** Add SO-239, SMA, RCA and Powerpole clearances in the lid and on the PCB after the layout is fixed.
5. **Stitching vias.** The ring pads use solid zone connect. Add a fence of stitching vias around the ring on the board (JLCPCB-safe drills, typically 0.30 mm).
