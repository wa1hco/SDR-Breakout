# KEY/ input and relay driver simulation (LTspice and ngspice)

Simulation of the SDR Breakout KEY/ input and K1-K3 relay driver: J3 -> D3 (TVS) -> R4/C3 -> Q2 (2N7002)
-> R10 -> Q1 (AO3401A, high side) -> /RLY, with the three G6K-2F-Y 5 V coils, the D4 flyback and the
J4 -> D1 -> L78L05 supply. Values come from `hardware/SDR-Breakout.kicad_sch` on branch V2 (the same circuit as
the V1-r1 rework).

Required behaviour: KEY/ open = relays energized (RX). KEY/ pulled to ground = relays released (TX).
No power = relays released.

## Open it in KiCad 10 (recommended, no LTspice needed)

The same circuit as a standalone KiCad project, separate from the board project:
`sim/key-driver/kicad/key-driver-sim.kicad_pro` (the schematic is `key-driver-sim.kicad_sch`; `key-driver-sim.png` is a picture of it).

1. Start KiCad 10, File > Open Project, pick `key-driver-sim.kicad_pro`, then double-click the schematic. It uses the models in `../key-driver.lib`, so keep the folder layout.
2. In the schematic editor choose **Inspect > Simulator** (or the simulator button in the top toolbar). KiCad takes the `.tran 1u 40m 0 2u` text on the sheet as the first analysis. If it does not appear, use Simulation > New Analysis Tab (Ctrl+N), choose Transient, and enter 40m.
3. Press Run (Simulation > Run Simulation, or R).
4. Probe: the nets are labelled **KEY, G2, G1, RLY, +5V** (also CTL, the radio PTT pulse, and RLC, the coil supply after the sense source). Use the probe tool from the simulator toolbar and click a wire in the schematic, or pick signals in the list on the right. `I(V3)` is the total coil current (V3 is a 0 V sense source). Click a part's pin with the probe to plot that part's current. The `.meas` lines in the schematic print `t_rel` (release time, KEY/ edge to coil current under 10 %) and `t_op` in the output log.
5. Change values:
   - The recommended set is on by default. In the `.param` text on the sheet, set `REC=0` for V2 as drawn (R11 1k, R10 1k, C3 1n, no D6, no flyback resistor).
   - Double-click a part (R11, R10, C3, ...) to edit it. Parts show names like `{P_R11}` so they follow the `.param` text. Type a number there to override it.
   - Edit the `.param` text itself by double-clicking it. Supply `VSUP`, radio saturation `VSAT`, series `RSAT`, temperature `TJ`, coil inductance `LCOIL` are all there.
   - Simulation > Tune (the tuning tool) can sweep a part value.
6. The radio is the PTT pulse V1 closing switch S1, which pulls KEY/ to ground through V2 (Vce sat) and R21. Edit V1 (double-click) for another PTT timing.

Every symbol, pin, wire, label and text is on the 50 mil (1.27 mm) grid, so wires and parts move and snap normally.

Checked headless with `kicad-cli` 10.0.8 (the KiCad window was not opened):

| Check | Result |
|---|---|
| `kicad-cli sch export netlist --format spice` | netlist produced, 58 symbols, no annotation warnings |
| `kicad-cli sch erc` (SPICE model check on) | 0 errors, 0 warnings |
| Grid check of every coordinate in the `.kicad_sch` | 0 off-grid (58 symbols, 101 pins, 172 wire ends, 35 junctions, 11 labels, 11 texts) |
| ngspice on that netlist, REC=1, release time `t_rel` | 217.1 us (the `.cir` gives 216.0 us) |
| operate time `t_op` | 117.5 us (117.5 us) |
| coil current in RX | 61.70 mA (61.70 mA) |
| KEY/ release / operate thresholds (slow ramp) | 1.987 V / 2.017 V (1.987 V / 2.017 V) |
| min +5V rail, min /RLY | 3.39 V, -4.75 V (3.39 V, -4.75 V) |
| REC=0, V2 as drawn: coil current keyed (15 ms) | 61.78 mA, never releases, same as `key-driver.cir` |

Limits of the KiCad version:
- It holds the transient circuit only. The abuse, corner and sweep runs (ESD, surge, DC abuse, Vth corners, flyback options, zener) stay in `run_sweeps.py` and `results.txt`.
- The radio is a switch plus Vce(sat) and series R. The pull-up variants of the radio model in `key-driver.lib` (`RADIO_KEY` subcircuit) are not drawn.
- KiCad cannot give a 3-pin MOSFET symbol a body connection, so Q1 and Q2 use `Sim.Pins = D=D G=G S=S S=B`, tying the bulk to the source like the `.cir`.
- The `.include` path for `key-driver.lib` is resolved to an absolute path when the netlist is exported, on your machine.
- ngspice reports "gmin stepping failed" warnings in the log at start and then converges with source stepping. The results match the `.cir`.
- I could not run the KiCad GUI here (no GUI on your desktop was allowed). The simulator window, the `.tran` pick-up and the probe clicks follow the KiCad 10 manual and were not seen on screen.

## Open it in LTspice (no command line)

Every part, pin, wire, flag and text in `key-driver.asc` is on the 16-unit LTspice grid (checked by a script, 0 off-grid), so it snaps normally. If you rearrange it, save your own copy.

1. Open LTspice from its desktop launcher (LTspice XVII 17.0.37.0 under Wine on desktop-jeff).
2. File > Open and pick `key-driver.asc` from this folder. Keep all the files in this folder together:
   the schematic reads `key-driver.lib` and the four `.asy` symbols from its own folder.
3. Click Run (the running man, or F5). It simulates 40 ms and runs the steps listed in the `.step` line.
4. Click a wire to plot a voltage. Click a component to plot its current. Useful probes:
   `V(key)` the KEY/ input, `V(g2)` Q2 gate, `V(g1)` Q1 gate, `V(rly)` the relay supply node,
   `I(VIC)` total coil current (VIC is a 0 V sense source), `V(rly,v5)` Q1 drain-source (negative while the flyback acts).
5. To change a value, edit the `.param` text on the schematic (right-click the text to edit it).
   Do not change component values directly. They all read `{P_R4}`, `{P_R11}`, etc.

Do not run this LTspice install from a script with `-netlist -b ...`. An early test of mine did that and
the Windows build of LTspice XVII did not accept `-b` as a flag: it treated `-b` as a file name and showed a
"trouble reading file -b" popup on the desktop. I have not launched LTspice since. The simulations here were
run in ngspice instead. **The `.asc` and `.lib` were written to the LTspice file formats and checked
against the ngspice netlist (see below), but they have not been opened in LTspice.** If anything looks wrong on
first open, tell me what the Log (View > SPICE Error Log) says.

## What is in the schematic

| Directive | What it does |
|---|---|
| `.include key-driver.lib` | all device models (relative path, same folder) |
| `.param P_R4 P_C3 P_R11 P_R10 P_R8 P_CSS` | the driver values (R4, C3, R11, R10, R8, optional Q1 gate cap) |
| `.param VSUP RSUP TJ` | J4 supply voltage, its source resistance, junction temperature (for Vth and KP) |
| `.param VPU RPUR VSAT RSAT RLK CCAB` | radio key output: pull-up level and resistance, saturation voltage, switch resistance, leakage, cable capacitance |
| `.param VAB RAB IESD_PK` | abuse: DC source and its resistance on KEY/, ESD current peak |
| `.param RF FLY VZ D6ON` | flyback series resistor RF, zener option (FLY=1, VZ), D6 (Q2 source diode) fitted = 1 |
| `.param VTH2 TCV2 KP2 VTH1 TCV1 KP1` | MOSFET threshold corners (1.0/1.7/2.5 V for Q2, -0.5/-0.9/-1.3 V for Q1) |
| `.param VDO VREG LCOIL RCOIL` | U2 dropout, rail setpoint, assumed coil inductance, coil resistance |
| `.tran 1u 40m 0 2u` | radio idle until 8 ms, keyed 8 to 22 ms, back to RX, optional ESD at 30 ms |
| `.step param P_R11 list 1k 22k` | active step: as drawn versus the V1-r1 22k. Other `.step` lines are in comments |
| `.meas` | `t_rel` KEY/ edge to coil current below 6.3 mA (10 % of RX), `t_op` KEY/ release to coil 4 V, `vds_q1_min` |

For the as-drawn step (R11 = 1k) `t_rel` reports "failed" because the relays never release (see below). That is a
result, not a simulator problem.

## Names: V2 versus the V1-r1 rework note

In the V2 schematic R11 (1k) is the Q2 gate pull-up and R10 (1k) is the series resistor between Q2 drain and Q1 gate.
REWORK.md describes the V1-r1 fix as "R10 22k" as the pull-up. The V2 schematic still has **1k** in that pull-up
position, so V2 as drawn does not have the rework value. This model uses the V2 names. To get the V1-r1 behaviour
set `P_R11=22k`.

## Results (all from ngspice 44.2, files in this folder)

Recommended set: **R11 = 22k, R10 = 10k, C3 = 10 nF, R4 = 1k (unchanged), R8 = 10k (unchanged),
flyback 150 ohm in series with D4 (SS34), and a new D6 (1N4148) in Q2's source leg**.
`key-driver-rec.cir` is that set. Full numbers: `results.txt`.

D6 is a new small-signal diode (anode to Q2 source, cathode to ground). It raises the KEY/ level at which Q2 turns on by about
0.6 V, so a 0.7 V open collector still releases the relays. It is **not on the V2 schematic**. It is not required for a 0.3 V
or contact closure radio, and the model switches it with `D6ON` (0 = not fitted, the V2 schematic).

### 1. DC thresholds and margins by radio driver type (worst case over Vth, temperature, supply)

KEY/ switching thresholds (release when KEY/ is below, operate when above), margin = threshold minus the KEY/ low level:

| Case | typ | TX worst case (release below) | RX worst case (operate above) |
|---|---|---|---|
| V2 as drawn (R11 = 1k) | never releases | never releases | 0.39 V |
| R11 = 22k (V1-r1) | 1.51 V | 0.57 V | 2.57 V |
| Recommended (22k + D6) | 2.01 V | 0.94 V | 3.19 V |

| Radio driver | V2 as drawn | R11 = 22k | Recommended |
|---|---|---|---|
| Contact closure, 0.1 ohm | FAIL, never releases | pass, +0.56 V | pass, +0.94 V |
| Open collector, Vce(sat) 0.1 V | FAIL | pass, +0.46 V | pass, +0.84 V |
| Open collector, Vce(sat) 0.3 V | FAIL | pass, +0.26 V | pass, +0.64 V |
| Open collector, Vce(sat) 0.7 V | FAIL | **FAIL, -0.14 V** | pass, +0.24 V |
| Pull-up 5/8/13.8 V through 10k, sink 0.3 V | FAIL | pass, +0.26 V | pass, +0.64 V |
| Pull-up 13.8 V through 1k, sink 0.7 V | FAIL | FAIL, -0.14 V | pass, +0.24 V |

RX margins (KEY/ idle level minus the RX-worst threshold) are +1.8 V or more for a 5 V pull-up and +6 V for 13.8 V.
Series and leakage limits for the recommended set: in TX the radio's closure may have up to 5.3 kohm in series with ground
(worst-case corner, 15 kohm typical), and in RX the key line must see at least 41 kohm to ground (worst-case corner,
16 kohm typical) so a leaky or loaded line still reads as open.

### 2. Supply, temperature, coil current

- Rail with the 4.8 to 5.2 V L78L05AB tolerance. The coil reaches the 4.0 V guaranteed-operate level (23 C) at a J4 supply of 6.0 V (1.7 V dropout) to 6.7 V (2.4 V dropout). The J4 range is fine from 9 V up.
- Coil current per coil at a 4.8 V rail, 237 ohm nominal: 24.1 mA at -20 C, 19.8 mA at 27 C, **17.0 mA at 70 C**.
  The 70 C pick-up needs about 4.73 V across the coil (4.0 V x the +0.39 %/C coil tempco). With a 4.8 V rail the worst corner (coil +10 %, Vth, Rds) leaves 4.728 V, which is **zero margin at 70 C**. At a 5.0 V rail the margin is +0.2 V. Q1 itself is not the problem (0.2 ohm, 12 mV at 62 mA).
- Q1 gate drive in RX: Vgs -2.07 to -2.17 V over the whole corner grid against a -1.3 V worst-case threshold.
- Total coil current in RX is 62 mA. U2 dissipation is 0.61 W at 13.8 V (3 coils). Tj reaches 131 C at 70 C ambient and 100 C/W, and 103 C at 55 C/W. U2 is the thermal limit, not the relay driver.

### 3. Timing and release time (radio keyed at 8 ms)

| | R11 = 22k, plain D4 | Recommended |
|---|---|---|
| Q2 gate below 1 V | 2 us | 21 us |
| Coil current 50 % | 190 us | 126 us |
| Electrical settle (last time current is above 10 %) | 525 us | **217 us** |
| Relay release total (+ Omron 1.3 ms typ / 3 ms max) | 1.8 ms typ, 3.5 ms max | **1.5 ms typ, 3.2 ms max** |
| Operate (coil to 80 % current) | 414 us | 512 us |
| +5V dip at turn-on | 1.55 V | 3.46 V |
| Q1 Vds minimum (limit -30 V) | -5.3 V | -9.8 V |

Flyback options, series element with D4 (settle time, 60 mH per coil assumed): plain D4 529 us, +47 ohm 359 us,
+100 ohm 258 us, **+150 ohm 217 us (best)**, +220 ohm 359 us, +470 ohm 666 us, any zener 936 to 964 us (the zener
never conducts because the 400 nF of bypass on /RLY absorbs the energy, and it only slows the decay).
Values above about 220 ohm ring against the 400 nF. The settle time scales with the assumed coil inductance:
281 / 529 / 1274 / 2516 us for 30 / 60 / 150 / 300 mH with plain D4. 150 ohm is best at 60 mH and below. At 150 mH and 300 mH 220 ohm
is better (365 and 697 us against 469 and 939 us). Both are much better than plain D4. Measure a coil's inductance to settle it.

### 4. Abuse

- **Unpowered box with +13.8 V on KEY/ through 10k, 1k or 100 ohm: relays stay released** in the recommended set (coil 0 V,
  KEY/ 9.2 to 9.8 V, +5V rail backfed to about 1.5 V through Q1's body diode and the 78L05 output). V2 as drawn
  with a 1k or 100 ohm pull-up puts about 0.3 V and 4 mA on the coils: still released, but not clean.
- ESD 8 kV contact (30 A, 1 ns), both polarities: KEY/ clamps at 13.6 V and -3.9 V, Q2 gate stays at 4.8 to 5.1 V
  (limit +/-20 V), R4 peaks at 8.8 mA. 8/20 us 24 A surge: Q2 gate to +11.1 V and -1.4 V. All inside the limits.
- DC on KEY/ (powered, 13.8 V): D3 (SMAJ8.0A) is the weak point. Through 1k there is no problem for +/-24 V or +/-15 V
  (0.14 W worst). Through 100 ohm +24 V gives 1.4 W in D3, and through 10 ohm it gives 14 W. The 1 W continuous
  rating (assumed) is exceeded for a low-impedance source above about 15 V. The Q2 gate stays at 9.5 to 10 V up to 1.4 A
  and reaches 16.9 V at 65 A (0.1 ohm source). R4 power is under 0.4 mW.
- D3 missing or open: Q2 gate goes to +23.1 V (+24 V via 100 ohm), over the 20 V limit.
- A -15 V key line: Q2 gate -0.3 to -0.6 V and the relays stay released.

### 5. Value sweeps and soft start (recommended base)

- R4 is not critical (470 to 1k): kept at 1k.
- C3: 1 nF is fastest (operate 19 us). 10 nF gives about 110 us operate and 21 us gate fall: it filters RF pickup on the cable and costs
  nothing in release time. 100 nF slows operate to 1 ms (release 304 us), still usable but not needed.
- R10 sets the +5V inrush dip: 1k dip 2.7 V, 4.7k 2.8 V, 10k 3.5 V, 22k 4.9 V (but with R8 10k then Vgs only -1.4 V, too low).
  10k is the best compromise: dip 3.46 V, Vgs -2.22 V.
- A soft-start cap across Q1 gate-source: 10 nF gives a dip of 4.85 V and release settle 295 us, 22 nF gives 4.90 V and 389 us.
  It works but adds release time. Without a cap the 3.46 V dip lasts a few hundred microseconds. A 10 nF cap is the option if a 3.5 V dip on +5V is not acceptable.
- R8 4.7k to 22k: 10k stays. R11 (D6 fitted): 10k operates in 46 us but the worst-case TX threshold falls to 0.73 V; 47k raises it to 1.03 V and
  slows operate to 243 us. 22k (0.94 V, 110 us) is the middle.

## What was assumed (open items)

- Radio key-line model: pull-up 10k (or the stated level), Vce(sat) 0.1 / 0.3 / 0.7 V, switch resistance 1 ohm for contact closure. Real radios differ.
- Coil: 237 ohm +/-10 % at 23 C with +0.39 %/C tempco, 21.1 mA, **inductance 60 mH per coil (assumed, sensitivity above)**,
  pick-up at 4.0 V (23 C) taken as a constant 16.9 mA.
- D3 cathode on KEY/ (the V2 schematic orientation), D3 about 1 W continuous (SMA package), R4 0805 125 mW.
- U2 L78L05: current limit 0.25 A, sinks reverse current through an assumed 5k, no thermal shutdown modelled. The rail dip magnitude depends on that limit.
- 2N7002 typical Vgs(th) 1.7 V (range 1.0 to 2.5 V), tempco -4.5 mV/C. AO3401A Ciss / Crss from memory. The MOSFETs are level-1 models
  fitted by hand with Vto 0.08 V below the datasheet threshold (no subthreshold current in level 1). They are not vendor models.
- The LTspice side was not run. The ngspice netlists are hand translations. The `.asc` netlist was compared to the
  `key-driver.cir` elements: all 38 elements and all nets match (checked with a script from the coordinates).

## Files

| File | |
|---|---|
| `key-driver.asc` | LTspice schematic (uses the four `.asy` symbols) |
| `G6K_5V.asy L78L05.asy RADIO_KEY.asy pmos_hs.asy` | symbols for the relay coil, regulator, radio key output, and high-side P-FET |
| `key-driver.lib` | device models and subcircuits (relative include, LTspice and ngspice) |
| `key-driver.cir` | ngspice netlist, V2 as drawn |
| `key-driver-rec.cir` | ngspice netlist, recommended values |
| `run_sweeps.py` | runs all sweeps (needs `ngspice`, `numpy`, `matplotlib`): `python3 run_sweeps.py outdir` |
| `results.txt` | all numbers |
| `key_thresholds.png driver_margins.png release_timing.png abuse.png` | plots |
| `schematic-preview.png` | quick picture of the `.asc` layout, drawn by my generator, not by LTspice |

## KiCad sim, SN74LVC1G14 Schmitt version (`kicad-schmitt/`)

Simulates the V2 board schematic as drawn: J3 KEY/ -> D3 -> R4 1k -> INP (R11 22k pull-up, C3 10n, D6 BAT54SW clamp) ->
U5 SN74LVC1G14 -> R10 4.7k -> Q1 gate (R8 100k pull-up) -> RLY -> K1-K3 coils, with R12 150 + D4 flyback and U2 L78L05 from the 12 V rail.
Reference designators and values match `hardware/SDR-Breakout.kicad_sch`. Sim-only parts: V1/S1/V2/R21/C20 (radio key), R27 (leakage), R20, V12, V3 (0 V current sense), R24-R26/L1-L3 (coils).

To run: open `kicad-schmitt/key-driver-schmitt.kicad_pro`, open the schematic, then Inspect > Simulator and Run.
The project is set to compatibility mode LTspice (`model_mode` 3). The Transient tab is the `.tran 1u 40m 0 2u` text on the sheet.
`t_rel`, `t_op`, `v5min`, `vflymin` and `vgmax` print in the console.

Change values by editing the `.param` text on the sheet: `P_R4 P_R8 P_R10 P_R11 P_C3 RF` (R12), `VTP`/`VTN` (inverter switching points, typ 2.6/1.9 V,
worst case 3.33 and 1.41 V), `RLK` (leakage on an open KEY/), `VSAT`/`RSAT` (radio key output), `VSUP`, `TJ`.
The inverter, BAT54S and the L78L05 model are behavioral subcircuits in `key-driver.lib`. They are not vendor models and the
inverter thresholds are fixed, not scaled with VCC.

`schmitt-waveforms.png` shows KEY/, INP, Y, G1, RLY and I(V3). `key-driver-schmitt.png` is the schematic.
Finding: C7 100n on +5V lets the rail dip to about 2 V (1.6 V with a 140 mA regulator limit) at relay turn-on, which pulls INP down through D6.
4.7 uF or more on +5V removes it. `key-driver.lib` was also fixed: a node named `vt` in the L78L05 model broke PSpice and LTspice-PSpice modes.
