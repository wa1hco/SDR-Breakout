# V1 rework: KEY/ input polarity inverted

| | |
|---|---|
| Board version | **V1** (git tag `V1`, commit `da02870`, the version sent to JLCPCB for assembly) |
| Branch | `V1-rework` (as-reworked V1 boards). The proper layout fix goes on branch `V2`. `main` stays at the as-fabbed V1 (`da02870`) until that work is merged. |
| Issue | none opened yet (add link here) |
| Status | **Plan only. Nothing here has been done on a board yet.** Items marked **verify on bench** are unconfirmed. |

Reference designators and coordinates below come from the V1 `.kicad_sch` /
`.kicad_pcb` (board coordinates in mm, KiCad page coordinates, y increases
downward). Net names are KiCad's auto-names; there is no net called `KEY/` in
the schematic.

## 1. Symptom

With the radio's PTT/key line connected to the KEY/ jack:

* Radio **idle** (KEY/ open): the relays are released, antenna goes to the radio
  and the SDR path is shorted. That is the TX state.
* Radio **keyed** (KEY/ pulled to ground): the relays energize, the antenna is
  routed to the SDR/preamp/splitter path and the radio is connected to its RX
  pad. That is the RX state while transmitting.

So the box is in the receive state exactly when the radio transmits. TX power
goes into the SDR input path (only the BAV99 limiter protects it). **Do not
transmit through a V1 board until it is reworked.**

## 2. Root cause

In the earlier design a logic input and a 2N7002 inverter sat between the key
input and the relay-coil high-side switch. When they were removed, KEY/ ended up
driving the P-channel switch gate directly, and the sense inverted.

Circuit as built in V1 (all reference designators from the schematic):

```
 KEY/ jack J3 (tip pads 2 and 3 tied, sleeve pad 1 = GND)
   |
   +--- D3 SMAJ8.0A to GND (TVS)
   |
   R4 1k
   |
   +--- C3 1n to GND
   +--- R8 10k to +5V   (net "Net-(Q1-G)")
   |
   Q1 gate     Q1 = AO3401A P-FET, source = +5V, drain = /RLY (coil supply)

 /RLY ---> relay coils K1.A2, K2.A2, K3.A2 (A1 pins to GND); D4 SS34 flyback;
           C1, C9, C16, C17 bypass
```

* KEY/ open: R8 holds the Q1 gate at +5V, Q1 off, coils unpowered, relays NC.
* KEY/ grounded: gate ≈ 5 V × 1k/(1k+10k) ≈ 0.45 V, Q1 on, coils energized.

Relay contact meaning (G6K-2F-Y, pins 11/21 common, 12/22 NC, 14/24 NO):

| Relay | Common | NC (released) | NO (energized) |
|---|---|---|---|
| K3 | `/RF_ant` (J5 antenna) | `/RF_thru` | `/RF_rx_ant` (SDR path) |
| K1 | `/RF_xcvr` (J1 radio) | `/RF_thru` | `/RF_rx_xcvr` (radio RX pad R5/R6) |
| K2 | `/RF_rx_ant` | GND (shorts the SDR path input) | `Net-(D5-A)` (limiter / LPF / preamp) |

Released = antenna to radio through K3 → `/RF_thru` → K1, with K2 shorting the
SDR path. Energized = antenna to SDR path and radio to its RX pad.
Inversion confirmed.

## 3. Required behavior

| Condition | KEY/ | Relays | RF path |
|---|---|---|---|
| **RX** (radio idle) | open | **energized** (NO) | antenna → SDR/preamp/splitter; radio → RX pad |
| **TX** (PTT) | grounded | **released** (NC) | antenna ↔ radio direct; SDR path input shorted by K2 |
| **No power** | any | released (NC) | antenna ↔ radio direct (fail-safe) |

Consequence to be aware of: with this logic a missing, disconnected or
unasserted KEY/ line means RX. A radio that transmits without grounding KEY/
puts RF on the SDR path. That is inherent in "open = RX" and was the stated
requirement.

## 4. The rework

Idea: put back an inverter. A 2N7002 (Q2) is inserted between the KEY/ node and
the Q1 gate. KEY/ is pulled up to +5V at the 2N7002 gate. Q2's drain pulls the Q1
gate low.

| KEY/ | Q2 gate | Q2 | Q1 gate | Q1 | Relays |
|---|---|---|---|---|---|
| open | ≈ 5 V (pull-up) | on | ≈ 0 V | on | energized (RX) |
| grounded | ≈ 0.2 V | off | 5 V via R8 | off | released (TX) |
| no power | 0 V | off | floating, no supply | off | released (NC) |

Existing parts reused: R4 (1k series), C3 (1n), D3 (TVS) stay on the KEY/ side
and now feed the Q2 gate. R8 (10k) stays as the Q1 gate pull-up, which is what
turns Q1 off when Q2 is off.

### 4.1 Parts to add

| Ref (temporary) | Part | Value | Notes |
|---|---|---|---|
| Q2 | 2N7002 (SOT-23, N-FET, 60 V, Vgs(th) 1 to 2.5 V) | | Hand-soldered dead-bug. BSS138 would also work. |
| R10 | Resistor, 0805 or 1/8 W leaded | **22 k** | Q2 gate pull-up to +5V. 10 k to 47 k are all fine. |
| wire | 30 AWG wire-wrap wire | about 6 cm | Four short jumpers |

### 4.2 Where things are on the board

Everything is in one small area on the top (F.Cu) side near the KEY/ jack end of
the board, at the east edge, x ≈ 191 to 193 mm, y ≈ 121 to 133 mm. The gate
column is one vertical 0.25 mm trace on F.Cu, top to bottom:

| Item | Pad | Net | Pad center (x, y mm) |
|---|---|---|---|
| Q1 AO3401A | 1 (G) | gate node | (191.16, 121.94) |
| Q1 | 2 (S) | +5V | (193.06, 121.94) |
| Q1 | 3 (D) | /RLY | (192.11, 120.06) |
| R8 10k | 1 | gate node | (191.24, 124.33) |
| R8 | 2 | +5V | (193.06, 124.33) |
| C3 1n | 1 | gate node | (191.28, 126.62) |
| C3 | 2 | GND | (193.17, 126.62) |
| R4 1k | 1 | gate node | (191.25, 128.59) |
| R4 | 2 | KEY/ node (`Net-(D3-A1)`) | (191.25, 130.41) |
| D3 TVS | 1 | KEY/ node | (191.28, 133.12) |

After the cut in step 1 the net splits in two:

* **G1 (Q1 gate side):** Q1.1 and R8.1. This becomes Q2's drain node.
* **G2 (KEY side):** C3.1 and R4.1. This becomes Q2's gate node.

West of the column (x < 190 mm) is solid F.Cu GND pour with stitching vias and
nothing else for more than 15 mm. That is where Q2 and R10 go.

### 4.3 Steps

1. **Cut the trace** between R8 pad 1 and C3 pad 1, at about (191.24, 125.5).
   The exposed gap there is about 0.8 mm. Scrape the solder mask off lightly
   and cut across the 0.25 mm trace with a hobby knife; make two cuts and lift
   the sliver between them. Check with a meter that Q1.1/R8.1 and C3.1/R4.1 are
   no longer connected (should read open, not just high).
2. **Glue Q2 dead-bug** (legs up) on the GND pour about 4 mm west of the column,
   at about (187, 125.5).
3. **Q2 source (pin 2)** to GND. Scrape a small spot of mask on the pour and
   solder the pin straight to it. Fallback: short wire to C3 pad 2.
4. **Q2 drain (pin 3)** by a wire to **R8 pad 1** (or Q1 pad 1). Both are G1.
5. **Q2 gate (pin 1)** by a wire to **C3 pad 1** (or R4 pad 1). Both are G2.
6. **R10 22 k:** one end to Q2 gate / C3 pad 1, other end by wire to **R8 pad 2**
   (+5V; Q1 pad 2 is also +5V). Glue R10 down next to Q2.
7. Check the two wires and R10 clear all other pads.

2N7002 SOT-23 pinout: pin 1 = gate, pin 2 = source, pin 3 = drain
(**verify on bench** against the datasheet of the part you actually have).
In dead-bug orientation the pin numbers appear mirrored, so check each pin with
the diode-test mode before soldering.

### 4.4 ASCII schematic of the rework

```
                             +5V (U2)
                     .----------+----------------.
                     |          |                |
                    R10        R8               Q1 source (pad 2)
                    22k        10k               AO3401A  (drain = /RLY -> coils)
                     |          |                |
 KEY/ ---- R4 1k ----+          +----- G1 -------+ Q1 gate (pad 1)
 (J3)        |       |          |
   D3 TVS    C3     (G2)       Q2 drain (pin 3)
   to GND    1n   Q2 gate        2N7002
             to   (pin 1)      Q2 source (pin 2)
             GND                 |
                                GND

   x  = cut the trace between R8.1 and C3.1 (between G1 and G2)
   G2 = C3.1 / R4.1 / Q2 gate / R10
   G1 = R8.1 / Q1.1 / Q2 drain
```

### 4.5 Why these values

* **R10 22 k:** when KEY/ is grounded the gate node is 5 V × 1k/(1k+22k) ≈ 0.22 V,
  well below the 2N7002's minimum threshold of 1 V, even with 0.2 V to 0.5 V
  of radio PTT saturation voltage added. 10 k would give 0.45 V and also works.
* **Key line load:** with KEY/ grounded the radio's key line sinks
  5 V/23 k ≈ 0.22 mA through R10 + R4 (the V1 circuit drew 0.45 mA).
  That is within any radio's key output. **Verify on bench:** the radio's
  open-circuit voltage on its key line. If it has its own pull-up above 5 V
  the node will sit at that voltage, up to the D3 clamp (8 V). That is fine for
  Q2's gate (±20 V rating) and R4 limits current.
* **Gate drive:** with KEY/ open the Q2 gate is ≈ 5 V (2N7002 Rds(on) a few ohms)
  and pulls the Q1 gate to a few millivolts through R8's 0.5 mA. Q1 then has
  Vgs ≈ −5 V (AO3401A fully on, tens of mΩ at 4.5 V). Q1 is not loaded by
  anything other than the coils.
* **Powered off:** with 12 V absent, +5V is 0 V. There is no coil supply, so the
  relays are released whatever KEY/ does. KEY/ driven high by a radio pull-up
  with the box unpowered would push at most about 0.3 mA through R10 into the
  dead +5V rail; no relay can operate from that (**verify on bench** that the
  relays stay released).
* **Switching speed:** the RC on the Q2 gate (1k × 1n) is 1 µs. The Q1 gate rises
  through R8 10 k (≈ 3 µs to 10 µs). Relay operate/release times are ms, so
  timing is dominated by the relays (unchanged from V1).

### 4.6 Coil standby current (relays energized in RX)

The 5 V Omron G6K-2F-Y coil is 21.1 mA / 237 Ω (±10 %) per datasheet (assumes
LCSC C47190 is the 5 VDC variant; **verify on bench** that the K1 to K3 body
markings say DC5).

* 3 relays × 21.1 mA = **63 mA nominal, about 70 mA worst case**
  (about 0.32 W at 5 V). Operate voltage is ≤ 80 % of rated (4.0 V), release
  voltage ≥ 10 %.
* Plus 0.5 mA in R8 and 0.2 mA in R10.
* U2 (ST L78L05ABUTR, SOT-89, 100 mA max) supplies this. 63 to 70 mA is inside
  the 100 mA rating but it is the heavy part of U2's load, and it is now a
  **continuous** load, because the RX state is the long-duration state. In V1
  as built it was the TX state that drew it.
* Dissipation in U2: (Vin − 5 V) × 66 mA. At 12 V in that is 0.46 W; at 13.8 V
  (about 13.4 V after D1) it is about 0.55 W. That is high for SOT-89. **Verify
  on bench:** U2 case temperature after 30 min in RX at the highest supply you
  will use. If it is too hot, a 12 V coil variant (G6K-2F-Y DC12, 9.1 mA each)
  would cut it, but that is a V2 change, not a rework.
* Total from 12 V is about 63 mA of relay current plus whatever the ERA-51
  branch draws (U1 9 V through R9 68 Ω, a few tens of mA when U4 is fitted).

## 5. Test procedure

Do these in order. Stop if any step fails.

**A. Visual and continuity, no power**

1. Check no solder bridges around Q1, R8, C3, R4, D3 and the new wires.
2. Meter confirms the cut: R8 pad 1 to C3 pad 1 is open.
3. Q2 source to GND (any GND pad): ≈ 0 Ω. Q2 gate to R4 pad 1: ≈ 0 Ω.
   Q2 drain to Q1 pad 1: ≈ 0 Ω. R10 end to R8 pad 2: ≈ 0 Ω.
4. KEY/ jack tip to Q2 gate: ≈ 1 kΩ (R4). Q2 gate to +5V (R8 pad 2): ≈ 22 kΩ.
5. Unpowered resting state (relays NC): J5 (antenna) center to J1 (radio) center
   reads ≈ 0 Ω.

**B. DC with the RF connectors unterminated, current-limited 12 V supply (limit 250 mA)**

Measure at the pads listed in 4.2.

| State | G2 (C3.1) | G1 (R8.1) | /RLY (Q1 pad 3) | Supply current | Relays |
|---|---|---|---|---|---|
| KEY/ open | ≈ 5.0 V | ≈ 0.0 V | ≈ 4.9 V | about 65 mA plus idle current | click on, energized |
| KEY/ grounded (shorted at the jack) | ≈ 0.2 V | ≈ 5.0 V | ≈ 0 V | idle current only | release |

* Idle current is the current measured with KEY/ grounded. The step on
  releasing KEY/ should be about 63 to 70 mA.
* Cycle KEY/ five times; each state must be repeatable.
* Remove 12 V with KEY/ open: relays release, J5 to J1 is again ≈ 0 Ω.
* With 12 V off, drive the KEY/ jack to +5 V and then +12 V through 1 kΩ from a
  bench supply: relays must stay released (**verify on bench**).

**C. Contact check, powered**

* KEY/ open: J5 to J1 no longer ≈ 0 Ω. K2 pad 11 to K2 pad 12 (`/RF_rx_ant`
  to GND) no longer ≈ 0 Ω.
* KEY/ grounded: J5 to J1 ≈ 0 Ω. K2 pad 11 to K2 pad 12 ≈ 0 Ω (SDR path shorted).

**D. With the radio**

1. Connect the radio's key output, with the radio's own TX at minimum power into a
   dummy load or antenna.
2. Radio idle must give RX (relays energized). **Verify on bench** that its idle
   key-line voltage is high enough, or open.
3. Key the radio at low power, with a meter or scope on G1: relays must release
   before RF appears. Check radio PTT-to-RF delay against relay release time
   (about 3 to 5 ms per the datasheet, **verify on bench**).

**E. RF**

1. Low-level source (NanoVNA or tracking generator, ≤ −10 dBm). KEY/ grounded:
   J1 to J5 insertion loss ≈ 0.1 to 0.3 dB (thru) and J5 to J2 (SDR port) high
   isolation. KEY/ open: J5 to J2 shows the normal RX gain/loss, and J1 to J5
   isolation is high (**verify on bench**; expected > 40 dB at HF).
2. Then transmit with a spectrum analyzer or the SDR on J2 and a dummy load on
   J5, starting at 1 W, then step up. Confirm the SDR port sees no more than the
   leakage from the open relay contacts. Do not exceed what you are prepared to
   lose in U4 / the SDR.

## 6. Alternatives considered (not chosen)

* Replace Q1 with an N-FET low-side switch: needs cuts on the coil returns
  (A1 pins sit on the GND pour); far more work than one added transistor.
* Lift R4 and wire KEY/ straight to the Q2 gate: same result, but loses the
  R4/C3 filter.

## 7. Fix for V2

Schematic change on `main` (no relay-net changes):

1. Add **Q2 2N7002** (N-FET, SOT-23).
2. KEY/ jack → D3 (TVS, as is) → R4 1 k → Q2 gate. C3 1 n from Q2 gate to GND (as is).
3. Add **R10 22 k** from Q2 gate to +5V.
4. Q2 drain to Q1 gate, with R8 10 k from Q1 gate to +5V (as is). Q2 source to GND.
5. Q1 and the coil nets (`/RLY`, D4 flyback, bypass caps) stay as they are.

Routing: remove the straight R8/C3/R4 trace connection (Q1.G + R8.1 are one net,
Q2.D joins them; C3.1 + R4.1 + R10.1 + Q2.G are the other net).
Add a DRC/silk note: "KEY/ open = RX".

Optional for V2, separate from the fix: the 5 V relay coils load U2 with about
63 mA continuously in RX (0.46 W to 0.55 W in U2). A 12 V coil variant
(G6K-2F-Y DC12, 9.1 mA each) fed from the 12 V rail would remove that, but Q1 would
then need its gate drive checked at 12 V. Decide with the rest of the V2 review.

Related V2 items already open elsewhere (D3 package and description, U2
dissipation, U4 DNP, L1 NRND, R5/R7 LCSC C1015 vs C17408) are tracked in the
parts audit, not here.

## 8. Photos

See `rework-photos/` (placeholder, add photos of the finished rework).

## 9. Revision history

| Date | Note |
|---|---|
| 2026-12-05 | Initial rework plan, derived from the fabbed board schematic/PCB and Jeff's description. Not yet tested. |
| 2026-12-05 | Revisions renamed: the fabbed board is V1 (was tagged V3.5), the next layout is V2 (was V3.6), this branch is `V1-rework`. |
