# SDR Breakout IF

Low-cost version of SDR Breakout for a transceiver used as the IF radio of a transverter. It sits between the transceiver and the transverter IF port and breaks out a protected receive feed for a separate SDR. The KiCad 10 project is `SDR-Breakout-IF.kicad_pro`. The schematic is done; the PCB is a starter with the V2 JLCPCB 4-layer stackup and design rules, and is not laid out yet.

## Design spec

- **IF range:** 28–144 MHz (10 m, 6 m, and 2 m IFs).
- **TX drive:** 5–10 W.
- **Ports:** three SMA connectors, common-IF topology. J1 RIG, J2 XVTR (transverter IF), J3 SDR.
- **Switching:** two Omron G6K-2 DPDT relays, fail-safe. Released (TX, or unpowered) the RIG is straight through to the XVTR on the normally-closed contacts and the SDR port is shorted to ground. Energized (RX) the XVTR feeds the T1 SUM port, T1 PORT1 goes to the RIG, and T1 PORT2 goes through the D5 limiter to the SDR.
- **KEY:** active-low RCA input (J4). KEY/ to ground = TX, relays released. KEY/ open = RX, relays energized. Same Schmitt-trigger driver as V2 (D6, U5, Q1).
- **Limiter:** passive antiparallel PIN pair, Infineon BAR64-04 series-pair (D5, SOT-23, LCSC C5557742), on the SDR line. Pins 1 and 2 are tied to the SDR line and pin 3 goes to ground, so the two series PIN diodes sit antiparallel from the SDR line to ground. No RF-sense detector and no MCU.
- **Splitter:** hand-wound 0° hybrid T1, bifilar, 4–6 turns of #28–#30 AWG. Both windings start together at SUM. BN-61-2402 for 28–144 MHz IF; BN-43-2402 for 28–50 MHz IF. R1 is the 100 Ω isolation resistor across PORT1 and PORT2.
- **Power:** 12 V in on Powerpole J5, reverse-polarity diode D1, TVS D2. A single L78L05 (U2) makes the 5 V rail, about 45 mA / about 0.4 W for the two relay coils.

## Removed from V2

- Low-pass filter (the transverter already band-limits the IF).
- ERA-51SM+ preamp, the 9 V regulator, bias-T, DC blocks, and the 10 dB radio pad.
- ADP-2-1+ splitter, replaced by the hand-wound hybrid.
- ATtiny412, LTC5507 RF detector, and the third G6K-2 relay.
- SO-239 connectors, replaced by SMA.
- UPDI test points and the fault LED.

## BOM

LCSC numbers are the ones on the schematic, checked against the V2 JLCPCB BOM.

| Ref | Value | Footprint | LCSC | Qty |
| --- | --- | --- | --- | --- |
| K1, K2 | Omron G6K-2 | Relay_DPDT_Omron_G6K-2F-Y | C47190 | 2 |
| T1 | BN-61-2402 (or BN-43-2402), hand-wound | — | — | 1 |
| R1 | 100 Ω | R_0805 | C17408 | 1 |
| D5 | BAR64-04 (Infineon BAR6404E6327HTSA1) | SOT-23 | C5557742 | 1 |
| C1, C3, C16 | 10 nF | C_0805 | C1710 | 3 |
| C2, C7 | 100 nF | C_0805 | C28233 | 2 |
| C5 | 330 nF | C_0805 | C1740 | 1 |
| R4 | 1 kΩ | R_0805 | C17513 | 1 |
| R8 | 100 kΩ | R_0805 | C149504 | 1 |
| R10 | 4.7 kΩ | R_0805 | C17673 | 1 |
| R11 | 22 kΩ | R_0805 | C17560 | 1 |
| R12 | 150 Ω | R_0805 | C17471 | 1 |
| R23 | 10 kΩ | R_0805 | C17414 | 1 |
| R24 | 2.2 kΩ | R_0805 | C17520 | 1 |
| D1, D4 | SS34 | D_SMA | C8678 | 2 |
| D2 | SMAJ15A | D_SMA | C19077535 | 1 |
| D3 | SMAJ8.0A | D_SMA | C1972936 | 1 |
| D6 | BAT54SW | SOT-323 | C78260 | 1 |
| D7, D8 | Green LED | LED_KPTL-3216 reverse mount | C598390 | 2 |
| Q1 | AO3401A | SOT-23 | C15127 | 1 |
| U2 | ST L78L05ABUTR | SOT-89-3 | C42738 | 1 |
| U5 | SN74LVC1G14DBV | SOT-23-5 | C7835 | 1 |
| J1, J2, J3 | SMA | SMA_Amphenol_901-144_Vertical | — | 3 |
| J4 | AV-206BK-24CJ-H RCA | RCA dual vertical | — | 1 |
| J5 | Anderson Powerpole | Powerpole dual | — | 1 |

## License

Copyright (C) 2026 Jeff Millar, WA1HCO

GNU General Public License, version 3 or (at your option) any later version. See [LICENSE](../LICENSE).
