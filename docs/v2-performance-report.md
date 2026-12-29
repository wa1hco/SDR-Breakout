# SDR Breakout V2 — RF Performance Report

Four-setup HP 8753C vector network analyzer characterization of the SDR Breakout V2 from 0.3 to 150 MHz, measured December 28, 2026.

## Executive summary

The V2 performs as intended: the RX radio path is unity gain, the RX SDR path is a flat +12 dB, the TX bypass loses 0.11–0.27 dB from 1.8 to 54 MHz, and TX-to-SDR isolation is 65 to 85 dB across the ham bands. The one weak spot is the RX antenna match, which dips to −9.7 dB near 24 MHz; the cause is traced below, not to the low-pass filter.

| Measurement | Result | Conditions |
| --- | --- | --- |
| RX radio gain | −0.15 to +0.54 dB | Setup 1, S21, 1.8–54 MHz |
| RX SDR gain | +11.8 to +12.6 dB | Setup 3, S21, 1.8–54 MHz |
| TX bypass loss | 0.11–0.27 dB | Setup 2, S21, 1.8–54 MHz (maximum 0.272 dB at 51.95 MHz) |
| TX→SDR isolation | 65–85 dB | Setup 4, S21, HF through 6 m |

## Test setup and calibration

| Setting | Details |
| --- | --- |
| Instrument | HP 8753C, firmware 4.12 |
| Sweep | 0.3–150 MHz, 201 points, linear; 0.7485 MHz step, 0 dBm, 3 kHz IF bandwidth, averaging off |
| Calibration | Full two-port, 50 Ω reference. Correction on (CORR=1) and full two-port calibration verified before and after every capture; settings preserved |
| Date | December 28, 2026, 9:09 PM to 9:30 PM ET |

| Setup | Port 1 | Port 2 | Terminated | Mode |
| --- | --- | --- | --- | --- |
| 1 | Antenna | Radio | SDR port, 50 Ω | RX, KEY open, powered |
| 2 | Antenna | Radio | SDR port, 50 Ω | TX bypass, KEY asserted, powered |
| 3 | Antenna | SDR | Radio port, 50 Ω | RX, KEY open, powered |
| 4 | Antenna | SDR | Radio port, 50 Ω | TX, KEY asserted, powered |

S21 is transmission from Port 1 to Port 2, S12 from Port 2 to Port 1, S11 is the Port 1 reflection, and S22 is the Port 2 reflection.

## All-setups ham-band summary

S21 in dB at the sweep point nearest each band.

| Band (MHz) | Meas. (MHz) | 1 · Radio RX | 2 · TX bypass | 3 · SDR RX | 4 · TX→SDR isolation |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1.8 | 1.80 | +0.23 | −0.11 | +12.56 | −84.96 |
| 3.5 | 3.29 | +0.29 | −0.15 | +12.52 | −82.36 |
| 7 | 7.04 | +0.43 | −0.16 | +12.46 | −74.67 |
| 14 | 13.77 | +0.44 | −0.18 | +12.42 | −68.76 |
| 21 | 21.26 | +0.10 | −0.17 | +12.01 | −73.07 |
| 28 | 27.99 | +0.08 | −0.19 | +11.96 | −72.76 |
| 50 | 49.70 | +0.30 | −0.25 | +12.20 | −71.74 |
| 144 | 144.01 | −64.81 | −0.40 | −53.41 | −69.44 |

## Setup 1 — Antenna → Radio, RX mode, SDR port terminated

![Setup 1 — Antenna → Radio, RX mode, SDR port terminated](img/v2-setup1.png)

| Band (MHz) | Meas. (MHz) | S21 (dB) | S12 (dB) | S11 (dB) | S11 VSWR | S22 (dB) | S22 VSWR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1.8 | 1.80 | +0.23 | −39.78 | −11.71 | 1.70 | −30.10 | 1.06 |
| 3.5 | 3.29 | +0.29 | −39.81 | −11.64 | 1.71 | −30.05 | 1.06 |
| 7 | 7.04 | +0.43 | −39.91 | −11.38 | 1.74 | −29.74 | 1.07 |
| 14 | 13.77 | +0.44 | −40.06 | −10.48 | 1.85 | −28.87 | 1.07 |
| 21 | 21.26 | +0.10 | −40.15 | −10.39 | 1.87 | −27.79 | 1.09 |
| 28 | 27.99 | +0.08 | −40.38 | −10.05 | 1.92 | −26.38 | 1.10 |
| 50 | 49.70 | +0.30 | −40.34 | −14.86 | 1.44 | −23.38 | 1.15 |
| 144 | 144.01 | −64.81 | −62.91 | −1.04 | 16.78 | −14.68 | 1.45 |

- Passband: S21 stays between −0.15 and +0.54 dB from 1.8 to 54 MHz, so the radio sees essentially unity gain.
- Low-pass rolloff: the response is 3 dB below the passband average at about 71.2 MHz, and S21 is −64.81 dB at 144 MHz.
- Reverse isolation (S12) is about 40 dB across HF and 6 m, and better than 59 dB above 100 MHz.
- Radio port (S22): −23.1 to −30.1 dB across HF and 6 m. Antenna port (S11): −9.7 to −15.1 dB, worst −9.71 dB (VSWR 1.97) at 23.5 MHz; see the engineering note.

## Setup 2 — Antenna ↔ Radio, TX bypass (KEY asserted), SDR port terminated

![Setup 2 — Antenna ↔ Radio, TX bypass (KEY asserted), SDR port terminated](img/v2-setup2.png)

| Band (MHz) | Meas. (MHz) | S21 (dB) | S12 (dB) | S11 (dB) | S11 VSWR | S22 (dB) | S22 VSWR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1.8 | 1.80 | −0.11 | −0.11 | −45.34 | 1.01 | −45.28 | 1.01 |
| 3.5 | 3.29 | −0.15 | −0.15 | −44.78 | 1.01 | −44.62 | 1.01 |
| 7 | 7.04 | −0.16 | −0.18 | −42.50 | 1.02 | −42.08 | 1.02 |
| 14 | 13.77 | −0.18 | −0.21 | −38.18 | 1.02 | −37.76 | 1.03 |
| 21 | 21.26 | −0.17 | −0.20 | −35.09 | 1.04 | −34.31 | 1.04 |
| 28 | 27.99 | −0.19 | −0.23 | −32.50 | 1.05 | −32.12 | 1.05 |
| 50 | 49.70 | −0.25 | −0.26 | −27.08 | 1.09 | −26.37 | 1.10 |
| 144 | 144.01 | −0.40 | −0.37 | −19.37 | 1.24 | −18.94 | 1.25 |

- Insertion loss is 0.11 to 0.27 dB from 1.8 to 54 MHz and 0.39 to 0.42 dB across 2 m, and S21 and S12 agree within 0.04 dB, as a passive relay path should.
- The maximum insertion loss from 1.8 to 54 MHz is 0.272 dB at 51.95 MHz.
- Return loss is better than 26 dB (VSWR ≤ 1.10) on both ports through 6 m, and about 19 dB (VSWR 1.25) across 2 m.
- The low-pass filter is out of the TX path, so the bypass stays flat to 150 MHz.

## Setup 3 — Antenna → SDR, RX mode, Radio port terminated

![Setup 3 — Antenna → SDR, RX mode, Radio port terminated](img/v2-setup3.png)

| Band (MHz) | Meas. (MHz) | S21 (dB) | S12 (dB) | S11 (dB) | S11 VSWR | S22 (dB) | S22 VSWR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1.8 | 1.80 | +12.56 | −28.36 | −11.72 | 1.70 | −16.05 | 1.37 |
| 3.5 | 3.29 | +12.52 | −28.33 | −11.62 | 1.71 | −16.53 | 1.35 |
| 7 | 7.04 | +12.46 | −28.37 | −11.36 | 1.74 | −17.13 | 1.32 |
| 14 | 13.77 | +12.42 | −28.47 | −10.49 | 1.85 | −17.87 | 1.29 |
| 21 | 21.26 | +12.01 | −28.63 | −10.35 | 1.87 | −18.41 | 1.27 |
| 28 | 27.99 | +11.96 | −28.75 | −10.07 | 1.91 | −18.85 | 1.26 |
| 50 | 49.70 | +12.20 | −28.72 | −14.94 | 1.44 | −17.58 | 1.30 |
| 144 | 144.01 | −53.41 | −78.29 | −1.03 | 16.95 | −26.63 | 1.10 |

- Passband: S21 is +11.77 to +12.56 dB from 1.8 to 54 MHz, a 0.79 dB spread, about 12 dB above the radio port in Setup 1.
- Rolloff: 3 dB below the passband average at about 70.8 MHz. The FM-band bump peaks at −29.16 dB near 108.1 MHz, 41.7 dB below the passband peak, and S21 is −53.41 dB at 144 MHz.
- Reverse isolation (S12) is 28.3 to 28.8 dB across HF and 6 m, and better than 65 dB above 100 MHz.
- SDR port (S22): −16.1 to −18.9 dB (VSWR 1.26 to 1.37) across HF and 6 m. Antenna port (S11) matches Setup 1 within 0.2 dB.

## Setup 4 — Antenna → SDR, TX mode (KEY asserted), Radio port terminated

![Setup 4 — Antenna → SDR, TX mode (KEY asserted), Radio port terminated](img/v2-setup4.png)

| Band (MHz) | Meas. (MHz) | S21 (dB) | S12 (dB) | S11 (dB) | S11 VSWR | S22 (dB) | S22 VSWR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1.8 | 1.80 | −84.96 | −87.66 | −42.64 | 1.01 | −8.88 | 2.12 |
| 3.5 | 3.29 | −82.36 | −77.16 | −42.56 | 1.02 | −9.22 | 2.06 |
| 7 | 7.04 | −74.67 | −81.44 | −41.01 | 1.02 | −10.38 | 1.87 |
| 14 | 13.77 | −68.76 | −96.73 | −37.41 | 1.03 | −13.39 | 1.54 |
| 21 | 21.26 | −73.07 | −72.24 | −34.68 | 1.04 | −17.75 | 1.30 |
| 28 | 27.99 | −72.76 | −89.26 | −31.69 | 1.05 | −24.13 | 1.13 |
| 50 | 49.70 | −71.74 | −82.15 | −27.32 | 1.09 | −14.07 | 1.49 |
| 144 | 144.01 | −69.44 | −72.04 | −19.60 | 1.23 | −26.70 | 1.10 |

- TX isolation (S21) is 65 to 85 dB across HF and 6 m. The worst point in any ham band is −65.39 dB at 53.44 MHz; on 2 m the worst is −66.41 dB at 147.75 MHz.
- At 100 W (+50 dBm) the worst ham-band isolation leaves about −15.4 dBm at the SDR port, before the SDR input limiter.
- Out of band, isolation is worst at −55.52 dB at 75.90 MHz.
- Most of the S21 trace (−65 to −75 dB) is real leakage above the 8753C noise floor at 3 kHz IF bandwidth, roughly −85 to −90 dB; only the deepest dips approach that floor.
- Antenna port (S11) matches the Setup 2 bypass. The SDR port (S22) is terminated resistively rather than shorted: −8.88 dB (about 24 Ω) at 1.8 MHz, improving to −24.13 dB on 10 m and −26.70 dB on 2 m.

Radio-to-SDR isolation was not measured separately because the radio and antenna ports are directly connected in TX mode.

## Engineering note: RX antenna match

The RX antenna match is not a low-pass filter design problem. Simulated into 50 Ω, the 5th-order elliptic filter (`C15` 30 pF, `L3` 150 nH ∥ `C14` 8.2 pF, `C13` 75 pF, `L2` 120 nH ∥ `C12` 24 pF, `C11` 39 pF) returns −39.9 dB at 1.8 MHz and is no worse than −20.3 dB anywhere below 54 MHz, with traps at 93.8 and 143.5 MHz and −3 dB at 68.4 MHz.

| Meas. (MHz) | Antenna S11 (dB) | Antenna Z_in (Ω) |
| --- | ---: | ---: |
| 1.80 | −11.71 | 81.9 − j12.9 |
| 24.25 | −9.71 | 27.3 − j11.9 |
| 49.70 | −14.86 | 58.6 + j17.9 |

At 1.8 MHz, where the 70 MHz filter is nearly transparent, the measured input is 81.9 − j12.9 Ω. Removing the filter mathematically leaves a load of about 80 to 84 Ω behind it from 1.8 to 28 MHz. The filter then transforms that high resistance down to 27.3 − j11.9 Ω near 24 MHz, the −9.7 dB dip, and back up to 58.6 + j17.9 Ω at 50 MHz, where the match recovers to −14.9 dB.

- `R9`, the 68 Ω bias resistor from +9 V to the ERA-51SM+ output, has no RF choke, so it shunts the output in parallel with the 50 Ω splitter and the amplifier sees about 29 Ω.
- With +17.8 dB gain and 20.8 dB reverse isolation (|S21·S12| ≈ 0.71), a lower output load raises the ERA-51 input impedance. The 50 MHz datasheet model moves it from 44.5 Ω into 50 Ω to about 63 Ω into 29 Ω, and reproduces the dip-and-recovery shape.
- The model reaches about 63 Ω, not the measured 82 to 84 Ω. Checking the DC voltage at the ERA-51 output pin, and so the bias current, plus the fitted value of `R9`, would test the remaining gap of about 20 Ω.
- Adding an RF choke in series with `R9` on a future spin would bring the RX antenna match near −20 dB.

## Data files

Each capture is saved as `.s2p`, `.csv`, `.json`, and `.png` in the `wa1hco/test-equip` repository under `data/sdr-breakout/v2-2026-12-28/`.

| Setup | Dataset basename | Description |
| --- | --- | --- |
| Setup 1 | `sdr_breakout_v2_setup1_ant_to_radio_rx_cal_20261228T210859` | Antenna → Radio, RX |
| Setup 2 | `sdr_breakout_v2_setup2_ant_to_radio_tx_cal_20261228T211823` | Antenna ↔ Radio, TX bypass |
| Setup 3 | `sdr_breakout_v2_setup3_ant_to_sdr_rx_cal_20261228T212501` | Antenna → SDR, RX |
| Setup 4 | `sdr_breakout_v2_setup4_ant_to_sdr_tx_cal_20261228T213030` | Antenna → SDR, TX isolation |
