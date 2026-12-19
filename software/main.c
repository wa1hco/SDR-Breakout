/*
 * SDR Breakout - ATtiny412 (U7) RF-sense protection firmware
 *
 * Watches the LTC5507 RF detector output (RF_Sense, PA7) with the analog
 * comparator AC0 and the KEY+ level (PA2).  If RF is present while the radio
 * is not keyed, the relays are still in the RX position, so transmit power
 * would reach the SDR path.  The firmware then forces the relays to the TX
 * position (RX_PROT, PA1), lights the red FAULT LED (PA3) and stays there
 * until the board is power-cycled.
 *
 * Threshold:
 *   - At startup AC0 uses the fixed ceiling RF_BOOT_THRESH_MV, above the
 *     highest no-RF output of the LTC5507.  Full-power RF already present at
 *     power-up trips it at once.
 *   - While the board is in quiet RX, ADC0 measures the LTC5507 no-RF output
 *     (baseline) and AC0's threshold is lowered to baseline + RF_MARGIN_MV,
 *     so the start of a TX ramp is caught much earlier.  The baseline keeps
 *     tracking slow drift.
 *
 * Hardware logic (see hardware/SDR-Breakout.kicad_sch):
 *   KEY/ open (not keyed)  -> KEY+ low  -> relays energized = RX
 *   KEY/ grounded (keyed)  -> KEY+ high -> relays released  = TX (safe)
 *   PA1 high -> D11 pulls Q1 gate high -> relays released = TX (override)
 *   PA1 low or input       -> KEY circuit in control
 *
 * Copyright (C) 2026 Jeff Millar, WA1HCO
 * SPDX-License-Identifier: GPL-3.0-or-later
 */

#include <avr/io.h>
#include <avr/cpufunc.h>
#include <stdbool.h>
#include <stdint.h>

/* ------------------------------------------------------------------ */
/* Configuration (edit here; all values are for bench tuning)         */
/* ------------------------------------------------------------------ */

/* Startup threshold at PA7, in mV.  Also the highest threshold the
 * tracking is allowed to set.  The LTC5507 output with no RF is 250 mV
 * typical, 370 mV maximum (25 C), so this must stay above that. */
#define RF_BOOT_THRESH_MV   430

/* Valid no-RF baseline (LTC5507 "Vol") range at PA7, in mV.
 * ADC samples outside this range never change the baseline. */
#define RF_VOL_MIN_MV       100
#define RF_VOL_MAX_MV       390

/* Tracked threshold = baseline + this margin, in mV. */
#define RF_MARGIN_MV        40

/* Blanking time after KEY+ falls (radio unkeys), in milliseconds.
 * RF can persist about 1 ms after unkey, and the LTC5507 peak-hold
 * capacitor C9 decays slowly, so RF seen during this window is ignored. */
#define UNKEY_BLANK_MS      4

/* Initial baseline acquisition: average this many valid ADC samples,
 * taken every BASE_INIT_INTERVAL_MS, then lower the threshold. */
#define BASE_INIT_SAMPLES       8
#define BASE_INIT_INTERVAL_MS   1

/* Steady-state tracking: one ADC sample every BASE_SAMPLE_MS, smoothed
 * with an IIR filter of weight 1 / 2^BASE_IIR_SHIFT.
 * Time constant is about BASE_SAMPLE_MS * 2^BASE_IIR_SHIFT (1.6 s). */
#define BASE_SAMPLE_MS      50
#define BASE_IIR_SHIFT      5

/* AC0 hysteresis: AC_HYSMODE_OFF_gc, AC_HYSMODE_10mV_gc,
 * AC_HYSMODE_25mV_gc or AC_HYSMODE_50mV_gc. */
#define AC_HYST             AC_HYSMODE_10mV_gc

/* ------------------------------------------------------------------ */
/* Pins                                                               */
/* ------------------------------------------------------------------ */

#define PIN_RX_PROT       PIN1_bm   /* PA1, pin 4: high forces relays to TX  */
#define PIN_KEY           PIN2_bm   /* PA2, pin 5: KEY+, high = keyed        */
#define PIN_FAULT         PIN3_bm   /* PA3, pin 7: red FAULT LED D12, high on */
#define PIN_SDR_ACTIVE    PIN6_bm   /* PA6, pin 2: green SDR Active D8, high on */
#define PIN_RF_SENSE      PIN7_bm   /* PA7, pin 3: LTC5507 VOUT, AC0 AINP0, ADC0 AIN7 */

#define OUT_PINS          (PIN_RX_PROT | PIN_FAULT | PIN_SDR_ACTIVE)

/* ------------------------------------------------------------------ */
/* Derived constants                                                  */
/* ------------------------------------------------------------------ */

#define F_CPU_HZ          20000000UL
#define ADC_REF_MV        1100UL
#define DAC_REF_MV        1100UL

/* 8-bit DAC: Vout = VREF * DATA / 256 */
#define MV_TO_DAC(mv)     ((uint8_t)(((uint32_t)(mv) * 256UL + DAC_REF_MV / 2) / DAC_REF_MV))

/* 10-bit ADC: mV = counts * VREF / 1024 */
#define ADC_TO_MV(cnt)    ((uint16_t)(((uint32_t)(cnt) * ADC_REF_MV + 512UL) / 1024UL))

/* Unkey blanking: TCA0 at F_CPU/64 = 312.5 kHz, one shot, stops on overflow. */
#define BLANK_TICKS       ((uint32_t)UNKEY_BLANK_MS * (F_CPU_HZ / 64UL) / 1000UL)

/* 1 ms tick: TCB0 at F_CPU/2 = 10 MHz, periodic mode, TOP = CCMP. */
#define TICK_CCMP         ((uint16_t)(F_CPU_HZ / 2UL / 1000UL - 1UL))

_Static_assert(RF_BOOT_THRESH_MV > RF_VOL_MAX_MV && RF_BOOT_THRESH_MV < 1100, "RF_BOOT_THRESH_MV out of range");
_Static_assert(RF_VOL_MIN_MV < RF_VOL_MAX_MV, "Vol range invalid");
_Static_assert(RF_MARGIN_MV > 0, "RF_MARGIN_MV must be > 0");
_Static_assert(BLANK_TICKS >= 1 && BLANK_TICKS <= 65536UL, "UNKEY_BLANK_MS out of range");
_Static_assert(BASE_INIT_SAMPLES >= 1 && BASE_INIT_INTERVAL_MS >= 1, "initial acquisition settings invalid");
_Static_assert(BASE_SAMPLE_MS <= 255 && BASE_INIT_INTERVAL_MS <= 255, "sample intervals must fit in a byte");
_Static_assert(BASE_SAMPLE_MS >= 1 && BASE_IIR_SHIFT >= 1 && BASE_IIR_SHIFT <= 8, "tracking settings invalid");

/* ------------------------------------------------------------------ */
/* Fuses (stored in the .fuse section; programmed with 'make fuses')   */
/* ------------------------------------------------------------------ */

FUSES = {
    .WDTCFG  = 0x00,                 /* watchdog off: a WDT reset would clear a latched fault */
    .BODCFG  = 0x00,                 /* brown-out detector off */
    .OSCCFG  = FREQSEL_20MHZ_gc,     /* 20 MHz internal oscillator */
    .TCD0CFG = 0x00,
    .SYSCFG0 = RSTPINCFG_UPDI_gc | FUSE_CRCSRC_gm, /* PA0 stays UPDI, no CRC scan */
    .SYSCFG1 = SUT_0MS_gc,           /* 0 ms start-up delay (factory default 64 ms) */
    .APPEND  = 0x00,
    .BOOTEND = 0x00,
};

/* ------------------------------------------------------------------ */
/* Debug snapshot (inspect with a UPDI debugger / SRAM read)           */
/* ------------------------------------------------------------------ */

typedef struct {
    uint16_t baseline_mv;    /* tracked no-RF baseline */
    uint16_t threshold_mv;   /* threshold currently set on DAC0 */
    uint16_t last_sample_mv; /* last accepted ADC sample */
    uint8_t  dac_code;       /* DAC0.DATA */
    uint8_t  locked;         /* 1 once the initial baseline is acquired */
    uint8_t  faulted;        /* 1 once fault_latch() has run */
} debug_t;

volatile debug_t dbg;

/* ------------------------------------------------------------------ */
/* Fault handling                                                     */
/* ------------------------------------------------------------------ */

/* Force the relays to TX, light FAULT, turn SDR Active off, and stay there
 * until power is removed.  Kept separate so a timed auto-recovery can
 * replace the endless loop later. */
static void fault_latch(void) __attribute__((noreturn));
static void fault_latch(void)
{
    PORTA.OUTCLR = PIN_SDR_ACTIVE;
    PORTA.OUTSET = PIN_RX_PROT | PIN_FAULT;
    dbg.faulted = 1;
    for (;;) {
    }
}

/* ------------------------------------------------------------------ */
/* Unkey blanking (TCA0, polled, no interrupts)                        */
/* ------------------------------------------------------------------ */

static bool blanking;

static void blank_start(void)
{
    TCA0.SINGLE.CTRLA &= (uint8_t)~TCA_SINGLE_ENABLE_bm;
    TCA0.SINGLE.CNT = 0;
    TCA0.SINGLE.INTFLAGS = TCA_SINGLE_OVF_bm;   /* clear overflow flag */
    TCA0.SINGLE.CTRLA |= TCA_SINGLE_ENABLE_bm;
    blanking = true;
}

static void blank_stop(void)
{
    TCA0.SINGLE.CTRLA &= (uint8_t)~TCA_SINGLE_ENABLE_bm;
    blanking = false;
}

/* True while the blanking window is running. */
static bool blank_active(void)
{
    if (blanking && (TCA0.SINGLE.INTFLAGS & TCA_SINGLE_OVF_bm)) {
        blank_stop();
    }
    return blanking;
}

/* ------------------------------------------------------------------ */
/* Baseline tracking (ADC0 + TCB0 1 ms tick, polled, never blocking)   */
/* ------------------------------------------------------------------ */

static bool     base_locked;
static uint16_t base_sum_mv;        /* initial acquisition accumulator */
static uint8_t  base_count;         /* valid samples in the accumulator */
static uint16_t base_filt_mv32;     /* baseline * 32, for IIR smoothing */
static uint8_t  sample_timer_ms;    /* ms until the next ADC sample is due */
static bool     sample_due;
static bool     adc_busy;

static void set_threshold_mv(uint16_t mv)
{
    if (mv > RF_BOOT_THRESH_MV) {
        mv = RF_BOOT_THRESH_MV;
    }
    uint8_t code = MV_TO_DAC(mv);
    DAC0.DATA = code;
    dbg.threshold_mv = mv;
    dbg.dac_code = code;
}

static void baseline_accept(uint16_t mv)
{
    if (mv < RF_VOL_MIN_MV || mv > RF_VOL_MAX_MV) {
        return;                     /* not a plausible no-RF level */
    }
    dbg.last_sample_mv = mv;

    if (!base_locked) {
        base_sum_mv += mv;
        if (++base_count >= BASE_INIT_SAMPLES) {
            uint16_t avg = (uint16_t)((base_sum_mv + BASE_INIT_SAMPLES / 2) / BASE_INIT_SAMPLES);
            base_filt_mv32 = (uint16_t)(avg * 32U);
            base_locked = true;
            dbg.locked = 1;
            dbg.baseline_mv = avg;
            set_threshold_mv((uint16_t)(avg + RF_MARGIN_MV));
        }
        return;
    }

    /* IIR: filt += (sample * 32 - filt) / 2^BASE_IIR_SHIFT, step >= 1 */
    int32_t diff = (int32_t)(mv * 32U) - (int32_t)base_filt_mv32;
    int32_t step = diff / (1 << BASE_IIR_SHIFT);
    if (step == 0) {
        step = (diff > 0) ? 1 : (diff < 0) ? -1 : 0;
    }
    base_filt_mv32 = (uint16_t)((int32_t)base_filt_mv32 + step);

    uint16_t base = (uint16_t)((base_filt_mv32 + 16U) / 32U);
    dbg.baseline_mv = base;
    set_threshold_mv((uint16_t)(base + RF_MARGIN_MV));
}

/* Called once per main loop pass while the board is in quiet, unkeyed RX
 * and AC0 sees no RF.  Starts and collects ADC conversions without waiting. */
static void baseline_service(void)
{
    /* 1 ms tick */
    if (TCB0.INTFLAGS & TCB_CAPT_bm) {
        TCB0.INTFLAGS = TCB_CAPT_bm;
        if (sample_timer_ms > 0 && --sample_timer_ms == 0) {
            sample_due = true;
        }
    }

    if (adc_busy) {
        if (!(ADC0.INTFLAGS & ADC_RESRDY_bm)) {
            return;                 /* conversion still running */
        }
        adc_busy = false;
        uint16_t mv = ADC_TO_MV(ADC0.RES);
        /* Recheck: RF or a ramp may have started during the conversion. */
        if (!(AC0.STATUS & AC_STATE_bm) && !(PORTA.IN & PIN_KEY)) {
            baseline_accept(mv);
        }
    }

    if (sample_due && !adc_busy) {
        sample_due = false;
        ADC0.COMMAND = ADC_STCONV_bm;
        adc_busy = true;
        sample_timer_ms = base_locked ? BASE_SAMPLE_MS : BASE_INIT_INTERVAL_MS;
    }
}

/* ------------------------------------------------------------------ */
/* Setup                                                              */
/* ------------------------------------------------------------------ */

static void hw_init(void)
{
    /* Outputs low first, so the relays stay under KEY control and LEDs are off. */
    PORTA.OUTCLR = OUT_PINS;
    PORTA.DIRSET = OUT_PINS;

    /* 20 MHz, no prescaler (reset default is 20 MHz / 6). */
    _PROTECTED_WRITE(CLKCTRL.MCLKCTRLB, 0);

    /* KEY+ input: digital input, no pull. RF_Sense: analog only. */
    PORTA.PIN2CTRL = 0;
    PORTA.PIN7CTRL = PORT_ISC_INPUT_DISABLE_gc;

    /* References: 1.1 V for DAC0/AC0 and for ADC0. */
    VREF.CTRLA = VREF_DAC0REFSEL_1V1_gc | VREF_ADC0REFSEL_1V1_gc;
    VREF.CTRLB = VREF_DAC0REFEN_bm | VREF_ADC0REFEN_bm;

    /* DAC0 sets the AC0 threshold.  OUTEN must stay clear: the DAC output
     * pin is PA6, which drives the green SDR Active LED. */
    DAC0.DATA  = MV_TO_DAC(RF_BOOT_THRESH_MV);
    DAC0.CTRLA = DAC_ENABLE_bm;

    /* AC0: PA7 (AINP0) against the DAC, small hysteresis. */
    AC0.MUXCTRLA = AC_MUXPOS_PIN0_gc | AC_MUXNEG_DAC_gc;
    AC0.CTRLA = AC_HYST | AC_ENABLE_bm;

    /* ADC0: PA7 (AIN7), 10-bit, CLK_ADC = 20 MHz / 16 = 1.25 MHz. */
    ADC0.CTRLC  = ADC_PRESC_DIV16_gc;
    ADC0.CTRLA  = ADC_RESSEL_10BIT_gc | ADC_ENABLE_bm;
    ADC0.MUXPOS = ADC_MUXPOS_AIN7_gc;

    /* TCA0 one-shot timing base for unkey blanking, stopped. */
    TCA0.SINGLE.CTRLA = TCA_SINGLE_CLKSEL_DIV64_gc;
    TCA0.SINGLE.CTRLB = TCA_SINGLE_WGMODE_NORMAL_gc;
    TCA0.SINGLE.PER = (uint16_t)(BLANK_TICKS - 1);

    /* TCB0 1 ms tick for baseline sampling, free running. */
    TCB0.CCMP  = TICK_CCMP;
    TCB0.CTRLA = TCB_CLKSEL_CLKDIV2_gc | TCB_ENABLE_bm;

    sample_timer_ms = BASE_INIT_INTERVAL_MS;

    dbg.threshold_mv = RF_BOOT_THRESH_MV;
    dbg.dac_code = MV_TO_DAC(RF_BOOT_THRESH_MV);

    /* Let VREF (max 60 us), DAC and AC0 (max 2.5 us) settle: about 175 us
     * (700 iterations of a 5-cycle loop at 20 MHz). */
    for (uint16_t i = 0; i < 700; i++) {
        __asm__ __volatile__("nop");
    }
}

/* ------------------------------------------------------------------ */
/* Main                                                               */
/* ------------------------------------------------------------------ */

int main(void)
{
    bool was_keyed = false;   /* at startup no blanking: RF without KEY faults at once */

    hw_init();
    blanking = false;

    for (;;) {
        bool keyed = (PORTA.IN & PIN_KEY) != 0;

        if (keyed) {
            PORTA.OUTCLR = PIN_SDR_ACTIVE;
            was_keyed = true;
            if (blanking) {
                blank_stop();
            }
            continue;
        }

        /* Not keyed: the KEY circuit holds the relays in RX. */
        PORTA.OUTSET = PIN_SDR_ACTIVE;

        if (was_keyed) {              /* KEY+ just fell: start blanking */
            was_keyed = false;
            blank_start();
            continue;
        }

        if (blank_active()) {
            continue;
        }

        if (AC0.STATUS & AC_STATE_bm) {
            fault_latch();
        }

        /* Quiet RX: track the no-RF baseline. */
        baseline_service();
    }
}
