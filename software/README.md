# SDR Breakout firmware (ATtiny412, U7)

RF-sense protection for the SDR Breakout board. The ATtiny412 watches the
LTC5507 RF detector output and the KEY state. If transmit RF is present while
the radio is not keyed, the relays are in the RX position and the SDR path is
exposed, so the firmware forces the relays to the TX position, lights the red
FAULT LED and stays latched until the board is power-cycled.

## Pins

| Pin | Port | Net | Function |
| --- | --- | --- | --- |
| 2 | PA6 | SDR_Active | Green SDR Active LED D8, high = on. On when not keyed and not faulted |
| 3 | PA7 | RF_Sense | LTC5507 VOUT, AC0 positive input (AINP0) |
| 4 | PA1 | RX_PROT | High forces the relays to TX through D11; low leaves KEY in control |
| 5 | PA2 | KEY+ | High = keyed (relays in TX), low = not keyed (relays in RX) |
| 6 | PA0 | UPDI | Programming, test loops TP1 (UPDI) and TP2 (GND) |
| 7 | PA3 | FAULT | Red FAULT LED D12, high = on |

## Behavior

- AC0 compares RF_Sense with the internal 8-bit DAC on the 1.1 V reference.
  The DAC output buffer is not enabled, because that pin is PA6 (SDR Active LED).
- Startup: outputs start low, the clock is set to 20 MHz, the DAC is set to
  `RF_BOOT_THRESH_MV`, and VREF/DAC/AC0 settle for about 175 us. The check then
  starts with no blanking. RF present while not keyed at power-up trips the
  fault at once. If KEY is asserted at power-up the relays are already in TX
  and no fault is set.
- Baseline tracking: while the board is unkeyed, outside the blanking window
  and AC0 sees no RF, ADC0 samples PA7 in the background. The main loop never
  waits for a conversion. Samples outside `RF_VOL_MIN_MV`..`RF_VOL_MAX_MV` are
  ignored, so RF cannot pull the baseline up.
  - Initial acquisition: `BASE_INIT_SAMPLES` valid samples, one every
    `BASE_INIT_INTERVAL_MS`, are averaged. The threshold then becomes
    baseline + `RF_MARGIN_MV`, limited to `RF_BOOT_THRESH_MV`. Until then the
    threshold stays at `RF_BOOT_THRESH_MV`.
  - After that, one sample every `BASE_SAMPLE_MS` updates the baseline through
    a slow integer filter (weight 1/2^`BASE_IIR_SHIFT`), and the threshold
    follows it. This tracks the chip's own no-RF output and slow drift, so the
    start of a TX ramp trips earlier than the fixed startup ceiling.
- KEY+ falling (unkey) starts a blanking window. RF seen during the window is
  ignored, because RF can persist about 1 ms after the radio unkeys and the
  LTC5507 output decays slowly.
- Fault: PA1 high (relays to TX), PA3 high (FAULT LED), PA6 low, then an
  endless loop. Only a power cycle clears it. `fault_latch()` is kept separate
  so a timed auto-recovery can replace it later.
- The `dbg` struct in SRAM holds the baseline, threshold, last accepted
  sample, DAC code, locked and faulted flags.

## Tuning (top of `main.c`)

| Constant | Default | Meaning |
| --- | --- | --- |
| `RF_BOOT_THRESH_MV` | 430 | Startup trip level at PA7 in mV, and upper limit for the tracked threshold. Must be above the LTC5507 no-RF output (370 mV max at 25 C) |
| `RF_VOL_MIN_MV` | 100 | Lowest ADC sample accepted as a no-RF baseline |
| `RF_VOL_MAX_MV` | 390 | Highest ADC sample accepted as a no-RF baseline |
| `RF_MARGIN_MV` | 40 | Tracked threshold = baseline + margin, in mV |
| `UNKEY_BLANK_MS` | 4 | Blanking after unkey, in ms |
| `BASE_INIT_SAMPLES` | 8 | Valid samples averaged for the initial baseline |
| `BASE_INIT_INTERVAL_MS` | 1 | Time between initial samples, in ms |
| `BASE_SAMPLE_MS` | 50 | Time between tracking samples, in ms |
| `BASE_IIR_SHIFT` | 5 | Filter weight 1/32, time constant about 1.6 s |
| `AC_HYST` | 10 mV | Comparator hysteresis |

## Build

Needs `avr-gcc`, `avr-objcopy`, `avr-size` and `make`.

```
make
```

Outputs go to `build/`: `sdr-breakout.hex` and `sdr-breakout-fuses.hex`.

## Programming (SerialUPDI)

Use a USB-serial dongle with TX and RX tied together, that node through
470 ohm to 1 kohm to UPDI loop TP1, and dongle ground to TP2. Power the board
normally. PA0 is UPDI, so no high-voltage pulse is needed. Use a dongle whose
logic level matches the 5 V MCU supply, or make sure a lower-voltage dongle
can still drive a 5 V UPDI input.

Set `PORT` to the dongle's serial port. The default baud is 230400; if the
link fails, try `BAUD=115200` or `BAUD=57600`.

```
make ping PORT=<serial port>
make fuses PORT=<serial port>
make flash PORT=<serial port>
make readfuses PORT=<serial port>
```

`make program` writes fuses and then flash.

## Fuses

The fuses are defined in `main.c` and stored in the `.fuse` section.

| Fuse | Name | Value | Meaning |
| --- | --- | --- | --- |
| 0 | WDTCFG | `0x00` | Watchdog off (a watchdog reset would clear a latched fault) |
| 1 | BODCFG | `0x00` | Brown-out detector off |
| 2 | OSCCFG | `0x02` | 20 MHz internal oscillator |
| 5 | SYSCFG0 | `0xC4` | PA0 stays UPDI |
| 6 | SYSCFG1 | `0x00` | 0 ms start-up time (factory default 64 ms) |

Leave PA0 as UPDI. Setting it to reset would need a high-voltage programmer to
recover.
