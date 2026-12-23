# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""How late is the angle sensor? Worked out from the firmware's own settings instead of measured by pushes. It connects to nothing.

    python firmware/scripts/delay_budget.py           # the table
    python firmware/scripts/delay_budget.py --check   # exit status 1 if the firmware's settings are not the ones this table was made for

Two bench days could not measure the delay: a robot lying on cushions does not swing freely (docs/firmware/history/F2-LOG.md, step 1). Every part of it is known without a robot:

  the sensor's own low-pass   set by this firmware in register 26 and read back at every switch-on (hal/stm32f1/imu.c); its delay is in the maker's register map
                              (RM-MPU-6000A, register 26: DLPF_CFG), public
  the sensor's clock          1 % at 25 degrees with a gyro as its reference (datasheet PS-MPU-6000A, "internal clock source"); 2 % taken
  one of five samples         the sensor filters at 1 kHz and hands out every fifth (register 25); at worst the one handed out is a whole inner sample old
  the edge to the step        the data-ready interrupt has the highest priority in use; the main loop locks it out for 11 us at most (BUDGET.md)
  the read                    156 bits at 360 to 400 kHz (Q35, BUDGET.md); 0.41 ms at most on the real chip (bench day 1)
  the arithmetic              the whole step may take 2.0 ms (05-timing); 1.45 ms is the longest found (BUDGET.md). The firmware times every step and reports the longest (F2)
  the motor drivers           take a new command at their next period: 20 kHz and 10 kHz (board_config.h)

Nothing in the firmware computes with the result. It is what `BOARD_IMU_DELAY_US` in a robot build says, the gate being 10 ms; fill_and_build.py takes it from here.
What stands behind the gate is delay_proof.py: 2.0.0 on simulated robots whose sensor is 0 to 10 ms later than the recordings already contain.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

FW = Path(__file__).resolve().parents[1]
IMU = FW / "hal" / "stm32f1" / "imu.c"
# RM-MPU-6000A (register map, revision 4.2), register 26, DLPF_CFG: (accelerometer delay ms, gyro bandwidth Hz, gyro delay ms, gyro inner rate Hz)
DLPF = {0: (0.0, 256, 0.98, 8000), 1: (2.0, 188, 1.9, 1000), 2: (3.0, 98, 2.8, 1000), 3: (4.9, 42, 4.8, 1000), 4: (8.5, 20, 8.3, 1000), 5: (13.8, 10, 13.4, 1000), 6: (19.0, 5, 18.6, 1000)}
MADE_FOR = {"REG_CONFIG": 0x02, "REG_SMPLRT_DIV": 4, "REG_GYRO_CONFIG": 0x18, "REG_INT_ENABLE": 0x01}   # what this table was worked out for
CLOCK_OFF = 0.02
READ_BITS = 9 * (3 + 14) + 3          # address, register, address again, 14 bytes of data, each with its acknowledge; start, start again, stop
BUS_HZ = (360_000, 400_000)           # slowest the bit timing gives (BUDGET.md), fastest it may be (Q35)
READ_WORST_US = 490                   # the read's whole share of a step on the emulated chip (BUDGET.md: 0.49 ms); 410 us at most on the real one
STEP_FOUND_US, STEP_LIMIT_US = 1450, 2000   # BUDGET.md; 05-timing. Three steps of 4000 us in a row stop the motors (SF-9)
EDGE_US = (5, 50)                     # interrupt entry; with the main loop's lock (11 us) and the 1 kHz timer's own (shorter) in the way
PWM_US = (50, 100)                    # one period of the reaction wheels' drivers; one of the drive's
GATE_US = 10_000                      # BOARD_IMU_DELAY_US_MOST
PROVEN_MS = 10.0                      # delay_proof.py goes this far


def settings() -> dict[str, int]:
    """The sensor's registers as hal/stm32f1/imu.c writes them."""
    text = IMU.read_text(encoding="utf-8")
    table = text[text.index("SETUP[] = {"):]
    table = table[:table.index("};")]
    return {name: int(value, 0) for name, value in re.findall(r"\{(REG_\w+),\s*(0x[0-9A-Fa-f]+|\d+)\}", table)}


def budget(found: dict[str, int] | None = None) -> dict:
    """Every part in microseconds, as it is expected and at its worst, and their sums. Raises ValueError for settings it has no figure for."""
    found = settings() if found is None else found
    cfg, divider = found["REG_CONFIG"] & 7, found["REG_SMPLRT_DIV"]
    if cfg not in DLPF or not found.get("REG_INT_ENABLE", 0) & 1:
        raise ValueError(f"no delay known for low-pass setting {cfg}, or the data-ready interrupt is off")
    accel_ms, band, gyro_ms, inner = DLPF[cfg]
    rate = inner / (divider + 1)
    if rate != 200:
        raise ValueError(f"the sensor gives {rate:g} samples a second, the control law is made for 200")
    slower = DLPF.get(cfg + 1)
    read = [round(READ_BITS / hz * 1e6) for hz in BUS_HZ]
    parts = [(f"the sensor's low-pass, gyro (accelerometer: {accel_ms:.1f} ms)", round(gyro_ms * 1000), round(gyro_ms * 1000 * (1 + CLOCK_OFF))),
             (f"the sample waits in the sensor: one of {divider + 1}", 0, round(1e6 / inner)),
             ("data-ready edge to the start of the step", *EDGE_US),
             (f"read over the two wires, {READ_BITS} bits", read[0], READ_WORST_US),
             ("arithmetic, to the motor commands", STEP_FOUND_US - read[0], STEP_LIMIT_US - READ_WORST_US),
             ("the motor drivers' next period", *PWM_US)]
    expected, worst = (sum(p[k] for p in parts) for k in (1, 2))
    margin = round((slower[2] - gyro_ms) * 1000) if slower else 0   # the chip's print is not read: a sensor one filter step slower than set
    gate = -(-(worst + margin) // 100) * 100
    return {"settings": found, "band_hz": band, "parts": parts, "expected_us": expected, "worst_us": worst, "margin_us": margin, "gate_us": gate,
            "sensor_alone_us": (parts[0][1] + read[0] // 2, parts[0][2] + parts[1][2] + parts[2][2] + READ_WORST_US)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="only compare the firmware's settings with the ones the table was made for")
    args = parser.parse_args(argv)
    found = settings()
    changed = {name: (found.get(name), value) for name, value in MADE_FOR.items() if found.get(name) != value}
    if changed:
        print(f"NO GO  the sensor's settings in {IMU.relative_to(FW).as_posix()} are not the ones this table was made for: {changed}. Work the table out again, then delay_proof.py.")
        return 1
    b = budget(found)
    if args.check:
        ok = b["gate_us"] <= GATE_US and b["gate_us"] <= PROVEN_MS * 1000
        print(f"{'good ' if ok else 'NO GO'}  computed delay {b['expected_us'] / 1000:.1f} ms expected, {b['worst_us'] / 1000:.1f} at worst, {b['gate_us'] / 1000:.1f} with margin; the gate is {GATE_US / 1000:g} ms")
        return 0 if ok else 1
    print(f"Sensor: low-pass {b['band_hz']} Hz, 200 samples a second, data-ready interrupt (as {IMU.name} sets it and reads it back)\n")
    print(f"  {'part':58} expected   at worst")
    for what, expected, worst in b["parts"]:
        print(f"  {what:58} {expected / 1000:6.2f} ms  {worst / 1000:6.2f} ms")
    print(f"  {'from the body moving to the motors answering':58} {b['expected_us'] / 1000:6.2f} ms  {b['worst_us'] / 1000:6.2f} ms")
    print(f"  {'margin: a sensor one filter step slower than set':58}            +{b['margin_us'] / 1000:5.2f} ms")
    print(f"  {'BOARD_IMU_DELAY_US, what the gate is asked':58}            {b['gate_us'] / 1000:6.2f} ms   (gate {GATE_US / 1000:g} ms)")
    print(f"\nThe sensor alone, as a push test would read it: {b['sensor_alone_us'][0] / 1000:.1f} ms expected, {b['sensor_alone_us'][1] / 1000:.1f} at worst.")
    print(f"Proven in simulation up to {PROVEN_MS:g} ms on top of what the recordings contain: delay_proof.py.")
    return 0 if b["gate_us"] <= GATE_US else 1


if __name__ == "__main__":
    sys.exit(main())
