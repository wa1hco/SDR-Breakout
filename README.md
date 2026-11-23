# SDR-TR-Switch

An SDR T/R switch accessory that sits between a transceiver (or amplifier) and an antenna. On receive it feeds the antenna to a separate SDR receiver. On transmit, PTT/SEND-keyed relays switch the antenna to the transceiver and short or terminate the SDR port so transmit power cannot damage the SDR. A limiter on the SDR input provides a second layer of protection.

This project was started from the SO4R_Interlock V3 `Transfer_Switch_Quad` KiCad design, which will be adapted for the SDR T/R topology.

## TODO

- Pick a final project name
- Adapt the relay topology for rig / antenna / SDR switching
- Add an SDR input limiter
- Add a PTT/SEND input and transmit/receive sequencing
- Choose an enclosure

## License

Copyright (C) 2026 Jeff Millar, WA1HCO

This project is licensed under the GNU General Public License, version 3 or (at your option) any later version. See [LICENSE](LICENSE).
