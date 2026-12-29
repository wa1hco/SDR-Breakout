# SDR Breakout ATtiny412 firmware
#
#   make            build build/sdr-breakout.hex and show size
#   make ping       check the UPDI link to the ATtiny412
#   make fuses      program the fuses (SUT 0 ms, 20 MHz, PA0 = UPDI)
#   make flash      erase, write and verify the flash
#   make program    fuses, then flash
#   make readfuses  read back all fuse bytes
#   make disasm     disassemble the build
#   make clean
#
# Programmer: USB-serial dongle (SerialUPDI) with TX and RX tied together,
# that node through 470 ohm to 1 kohm to the UPDI loop TP1, dongle GND to TP2.
# Set PORT to the dongle's serial port, e.g. make flash PORT=<serial port>.

MCU      = attiny412
F_CPU    = 20000000UL
TARGET   = sdr-breakout
BUILD    = build

CC       = avr-gcc
OBJCOPY  = avr-objcopy
OBJDUMP  = avr-objdump
SIZE     = avr-size

CFLAGS   = -mmcu=$(MCU) -DF_CPU=$(F_CPU) -Os -std=gnu11 -Wall -Wextra -Werror
LDFLAGS  = -mmcu=$(MCU)

PYMCUPROG = pymcuprog
PORT     ?=
BAUD     ?= 230400
UPDI      = -t uart -d $(MCU) -u "$(PORT)" -c $(BAUD)

.PHONY: all size disasm ping fuses flash program readfuses clean
.DELETE_ON_ERROR:

all: $(BUILD)/$(TARGET).hex size

$(BUILD):
	mkdir -p $(BUILD)

$(BUILD)/$(TARGET).elf: main.c | $(BUILD)
	$(CC) $(CFLAGS) -Wl,-Map,$(BUILD)/$(TARGET).map -o $@ $< $(LDFLAGS)

$(BUILD)/$(TARGET).hex: $(BUILD)/$(TARGET).elf
	$(OBJCOPY) -O ihex -R .eeprom -R .fuse -R .lock -R .signature $< $@

# Fuse bytes from the .fuse section, as an Intel hex for pymcuprog.
$(BUILD)/$(TARGET)-fuses.hex: $(BUILD)/$(TARGET).elf
	$(OBJCOPY) -O ihex -j .fuse --change-addresses=-0x810000 $< $@

size: $(BUILD)/$(TARGET).elf
	$(SIZE) --mcu=$(MCU) --format=avr $<

disasm: $(BUILD)/$(TARGET).elf
	$(OBJDUMP) -d -S $<

checkport:
	@test -n "$(PORT)" || { echo "Set PORT to the UPDI dongle serial port, e.g. make $@ PORT=<serial port>"; exit 1; }

ping: checkport
	$(PYMCUPROG) ping $(UPDI)

# Write non-reserved fuse bytes directly (pymcuprog rejects -m with -f).
# Values match FUSES in main.c: WDTCFG=0x00, BODCFG=0x00, OSCCFG=0x02,
# SYSCFG0=0xC4 (PA0=UPDI), SYSCFG1=0x00 (0 ms SUT).
fuses: checkport
	$(PYMCUPROG) write $(UPDI) -m fuses -o 0 -l 0x00 0x00 0x02
	$(PYMCUPROG) write $(UPDI) -m fuses -o 5 -l 0xC4 0x00

flash: $(BUILD)/$(TARGET).hex checkport
	$(PYMCUPROG) write $(UPDI) --erase --verify -f $(BUILD)/$(TARGET).hex

program: fuses flash

readfuses: checkport
	$(PYMCUPROG) read $(UPDI) -m fuses

clean:
	rm -rf $(BUILD)
