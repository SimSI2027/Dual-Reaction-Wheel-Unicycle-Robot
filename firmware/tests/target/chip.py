# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""An emulated STM32F103RC for the programs build_target.py links: a Cortex-M3 (unicorn) and our own model of the parts used.

Registers after RM0008 and PM0075; the sensor and the EEPROM hang on their wires. Time is counted: every instruction takes
CYCLES_PER_INSTRUCTION cycles, an assumption (see budget.py). It is booked for a whole block of instructions when that block begins, and
a block ends at a jump or at a page border, so where the linker puts a function moves its edges by a few instructions. time_each() books a
stretch of the program instruction by instruction, for measuring edges (S12). Rules of the chip that a program could break are checked here and
collected in `broken`: flash written without being erased or unlocked, an address outside the chip, the watchdog running out.
"""

from __future__ import annotations

import re
import struct
from pathlib import Path

from unicorn import (UC_ARCH_ARM, UC_HOOK_BLOCK, UC_HOOK_CODE, UC_HOOK_MEM_INVALID, UC_HOOK_MEM_WRITE, UC_MODE_MCLASS, UC_MODE_THUMB, UC_PROT_ALL,
                     Uc, UcError)
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_PRIMASK, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
                               UC_ARM_REG_SP, UC_ARM_REG_XPSR, UC_CPU_ARM_CORTEX_M3)

FLASH, FLASH_SIZE, RAM, RAM_SIZE = 0x08000000, 0x40000, 0x20000000, 0xC000
RETURN = 0x0FFF0000                  # where an interrupt's handler "returns" to
CYCLES_PER_INSTRUCTION = 2
PAGE = 2048

RCC, GPIO, EXTI, FLASH_REGS = 0x40021000, 0x40010800, 0x40010400, 0x40022000
TIM1, TIM8, TIM2, TIM4, TIM5 = 0x40012C00, 0x40013400, 0x40000000, 0x40000800, 0x40000C00
BKP, IWDG, RTC_DIVL, RTC_CRL = 0x40006C00, 0x40003000, 0x40002814, 0x40002804
DMA = 0x40020000
DWT_CYCCNT, VTOR, AIRCR, ISER = 0xE0001004, 0xE000ED08, 0xE000ED0C, 0xE000E100


def read_board(path: Path) -> dict[str, tuple[int, int]]:
    """The pins from board_config.h, so that they are written down once."""
    found = re.findall(r"#define\s+(BOARD_\w+_PIN)\s+BOARD_PIN\(PORT_([ABCD]),\s*(\d+)\)", path.read_text(encoding="utf-8"))
    return {name: ("ABCD".index(port), int(n)) for name, port, n in found}


class I2cDevice:
    """Sees only the two wires: follows the edges, acknowledges, keeps its memory."""

    def __init__(self, address: int, address_bytes: int, size: int = 4096):
        self.address, self.address_bytes, self.mem = address, address_bytes, bytearray(size)
        self.scl = self.sda = self.out = True
        self.state, self.after = "idle", "idle"
        self.bits = self.shift = self.pointer = self.got = 0
        self.absent = False
        self.edge = 0.0
        self.low, self.high = [], []   # seconds the clock stayed low and high within a transfer
        self.bit_times, self.rose = [], None  # seconds from one rise of the clock to the next within a transfer

    def line(self) -> bool:
        return self.sda and self.out

    def set(self, scl: bool, sda: bool, now: float = 0.0) -> None:
        if scl != self.scl:
            if self.state != "idle":
                (self.low if scl else self.high).append(now - self.edge)
            if self.state == "idle":
                self.rose = None
            elif scl:
                if self.rose is not None:
                    self.bit_times.append(now - self.rose)
                self.rose = now
            self.edge = now
            self.scl = scl
            (self._rise if scl else self._fall)()
        if sda != self.sda:
            before = self.line()
            self.sda = sda
            if self.scl and before != self.line():
                self.state, self.bits, self.shift, self.out = ("address" if before else "idle"), 0, 0, True

    def _rise(self) -> None:
        if self.state in ("address", "write"):
            self.shift = (self.shift << 1 | self.line()) & 0xFF
            self.bits += 1
        elif self.state == "ack in":
            self.after = "idle" if self.line() else "read"

    def _next(self) -> None:
        self.shift = self.mem[self.pointer % len(self.mem)]
        self.pointer += 1
        self.bits, self.state, self.out = 0, "read", bool(self.shift & 0x80)

    def _fall(self) -> None:
        if self.state == "address" and self.bits == 8:
            if self.absent or self.shift >> 1 != self.address:
                self.state = "idle"
                return
            self.after = "read" if self.shift & 1 else "write"
            if self.after == "write":
                self.got = 0
            self.out, self.state = False, "ack out"
        elif self.state == "write" and self.bits == 8:
            if self.got < self.address_bytes:
                self.pointer = self.shift if self.got == 0 else self.pointer << 8 | self.shift
                self.got += 1
            else:
                self.mem[self.pointer % len(self.mem)] = self.shift
                self.pointer += 1
            self.after, self.out, self.state = "write", False, "ack out"
        elif self.state == "ack out":
            self.out, self.bits, self.shift = True, 0, 0
            if self.after == "read":
                self._next()
            else:
                self.state = self.after
        elif self.state == "read":
            self.bits += 1
            if self.bits < 8:
                self.out = bool(self.shift & 0x80 >> self.bits)
            else:
                self.out, self.state = True, "ack in"
        elif self.state == "ack in":
            if self.after == "read":
                self._next()
            else:
                self.state = "idle"


class Reset(Exception):
    """The program reset the chip, or the watchdog did."""


class Chip:
    def __init__(self, board: Path):
        self.pins = read_board(board)
        self.sensor, self.eeprom = I2cDevice(0x68, 1, 256), I2cDevice(0x50, 2)
        self.sensor.mem[0x75] = 0x68
        self.eeprom.mem[:] = b"\xff" * len(self.eeprom.mem)
        self.crystal_hz = 8e6
        self.battery_mv = 24000
        self.button = False
        self.flash_changes: list[tuple[str, int]] = []   # every page erased and half-word programmed
        self.cut_after: int | None = None                # flash operations until the power fails
        self.cut_rng = None                              # a random generator: the operation that is cut is then left half done, bit by bit
        self._half_done: tuple[int, bytes] | None = None
        self.broken: list[str] = []
        self.reset_flags = 1 << 27                       # power-on
        self.backup: dict[int, int] = {}
        self.cycles = self.instructions = self.longest_lock = 0
        self.bt_out, self.usb_out = bytearray(), bytearray()
        self.uc = None
        self._flash = bytearray(b"\xff" * FLASH_SIZE)
        self._lengths: dict[tuple[int, int], int] = {}
        self._each: tuple[int, int] = (0, 0)
        self._start()

    # ---- memory ----
    def put(self, address: int, data: bytes) -> None:
        """Into the flash, past all rules. Then power_on()."""
        self.uc.mem_write(address, bytes(data))
        self._lengths.clear()
        self.uc.ctl_flush_tb()

    def read(self, address: int, n: int) -> bytes:
        return bytes(self.uc.mem_read(address, n))

    # ---- life ----
    def _start(self) -> None:
        flash = self.read(FLASH, FLASH_SIZE) if self.uc else bytes(self._flash)
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        self.uc.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M3)
        self.uc.mem_map(FLASH, FLASH_SIZE, UC_PROT_ALL)
        self.uc.mem_write(FLASH, flash)
        self.uc.mem_map(RAM, RAM_SIZE)
        self.uc.mem_write(RAM, b"\xa7" * RAM_SIZE)  # whatever was in there
        self.uc.mem_map(RETURN, 4096)
        for base, size in ((0x40000000, 0x30000), (0xE0000000, 0x100000), (0x1FFFF000, 0x1000)):
            self.uc.mmio_map(base, size, self._mmio_read, base, self._mmio_write, base)
        self.uc.hook_add(UC_HOOK_BLOCK, self._block)
        if self._each[1]:
            self.uc.hook_add(UC_HOOK_CODE, self._one_instruction, begin=self._each[0], end=self._each[1] - 1)
        self.uc.hook_add(UC_HOOK_MEM_WRITE, self._flash_write, begin=FLASH, end=FLASH + FLASH_SIZE - 1)
        self.uc.hook_add(UC_HOOK_MEM_INVALID, self._invalid)
        self.reg: dict[int, int] = {RCC: 0x83, RCC + 0x24: self.reset_flags, RCC + 0x14: 0x14, 0x1FFFF7E0: 256, 0xE0042000: 0x10036414,
                                    FLASH_REGS + 0x10: 0x80, AIRCR: 0xFA050000}
        for port in range(4):
            self.reg[GPIO + 0x400 * port] = self.reg[GPIO + 0x400 * port + 4] = 0x44444444
        for n, value in self.backup.items():
            self.reg[BKP + 4 * n] = value
        self._keys = 0
        self._waiting = 0
        self._watchdog = None      # (limit in seconds, last feed)
        self.longest_unfed = 0.0   # seconds between two feeds of the watchdog
        self._sending = {4: 0, 7: 0}
        self._odr = [0, 0, 0, 0]
        self.core_hz = 8e6
        self.seconds = 0.0
        self._rx_at = 0
        self.stopped: str | None = None
        sp, pc = struct.unpack("<II", self.read(FLASH, 8))
        self.uc.reg_write(UC_ARM_REG_SP, sp)
        self.uc.reg_write(UC_ARM_REG_LR, 0xFFFFFFFF)
        self.pc = pc | 1

    def power_on(self) -> None:
        self.reset_flags, self.backup = 1 << 27, {}
        self._start()

    def reset(self, flags: int = 1 << 28) -> None:
        """A software reset, or with flags = 1 << 29 the watchdog's: the backup registers stay."""
        self.reset_flags = self.reg[RCC + 0x24] | flags
        self.backup = {n: self.reg.get(BKP + 4 * n, 0) for n in range(1, 11)}
        self._start()

    # ---- running ----
    def run(self, instructions: int) -> None:
        """The program from where it stands. Raises Reset when it resets the chip."""
        self._limit = self.instructions + instructions
        self._go(self.pc, 0)
        self.pc = self.uc.reg_read(UC_ARM_REG_PC) | 1

    def _go(self, start: int, until: int) -> None:
        self.stopped, self._fresh = None, True
        try:
            self.uc.emu_start(start, until)
        except UcError as error:
            where = self.uc.reg_read(UC_ARM_REG_PC)
            raise RuntimeError(f"the program stopped at {where:#x}: {error}; {self.broken[-3:]}") from error
        if self._half_done:
            self.uc.mem_write(*self._half_done)
            self._half_done = None
        if self.stopped in ("reset", "watchdog", "power"):
            raise Reset(self.stopped)

    def interrupt(self, number: int) -> int:
        """Runs an interrupt's handler to its end, if it is enabled. Returns the instructions it took (0: not enabled).

        If the program has locked interrupts out, it first goes on until it lets them in; `longest_lock` remembers the longest wait."""
        if not self.reg.get(ISER + 4 * (number // 32), 0) >> number % 32 & 1:
            return 0
        asked = self.instructions
        while self.uc.reg_read(UC_ARM_REG_PRIMASK):
            self.run(1)
            if self.instructions - asked > 1_000_000:
                raise RuntimeError("interrupts stay locked out")
        self.longest_lock = max(self.longest_lock, self.instructions - asked)
        table = self.reg.get(VTOR, FLASH)
        handler = struct.unpack("<I", self.read(table + 4 * (16 + number), 4))[0]
        saved, before = self.uc.context_save(), self.instructions
        self.uc.reg_write(UC_ARM_REG_SP, (self.uc.reg_read(UC_ARM_REG_SP) & ~7) - 32)
        self.uc.reg_write(UC_ARM_REG_LR, RETURN | 1)
        self._leave_it_block()
        self._limit = self.instructions + 3_000_000
        self._go(handler | 1, RETURN)
        if self.stopped == "limit":
            raise RuntimeError(f"the handler of interrupt {number} does not end")
        self.uc.context_restore(saved)
        return self.instructions - before

    def _leave_it_block(self) -> None:
        """A handler starts outside any IT block, wherever the program was: the hardware clears that state, Unicorn keeps it and would
        skip the handler's first instructions. context_restore() brings it back."""
        self.uc.reg_write(UC_ARM_REG_XPSR, self.uc.reg_read(UC_ARM_REG_XPSR) & ~0x0600FC00)

    def call(self, function: int, *arguments: int) -> int:
        """Calls a function of the program between two of its instructions; returns r0 as a signed number."""
        saved = self.uc.context_save()
        self.uc.reg_write(UC_ARM_REG_SP, (self.uc.reg_read(UC_ARM_REG_SP) & ~7) - 64)
        self.uc.reg_write(UC_ARM_REG_LR, RETURN | 1)
        self._leave_it_block()
        for register, value in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), arguments):
            self.uc.reg_write(register, value)
        self._limit = self.instructions + 3_000_000
        self._go(function | 1, RETURN)
        result = self.uc.reg_read(UC_ARM_REG_R0)
        self.uc.context_restore(saved)
        return result - (1 << 32) if result >> 31 else result

    def wait(self, seconds: float) -> None:
        """Time in which the program only goes round its idle loop."""
        self._pass(int(seconds * self.core_hz))

    def _pass(self, cycles: int) -> None:
        self.cycles += cycles
        self.seconds += cycles / self.core_hz
        if self._watchdog and self.seconds - self._watchdog[1] > self._watchdog[0]:
            self.stopped = "watchdog"
            self.uc.emu_stop()

    def instructions_in(self, address: int, size: int) -> int:
        n = self._lengths.get((address, size))
        if n is None:
            code, at, n = self.read(address, size), 0, 0
            while at < size:
                at += 4 if code[at + 1] >> 3 in (0x1D, 0x1E, 0x1F) else 2
                n += 1
            self._lengths[address, size] = n
        return n

    def time_each(self, begin: int, size: int) -> None:
        """From the next power_on() or reset() on: the time of the function at `begin` is booked for each instruction by itself. Slow."""
        self._each = (begin, begin + size)

    def _one_instruction(self, _uc, _address, _size, _user) -> None:
        self._pass(CYCLES_PER_INSTRUCTION)

    def _block(self, uc, address, size, _user) -> None:
        n = self.instructions_in(address, size)
        self.instructions += n
        if not self._each[0] <= address < self._each[1]:
            self._pass(n * CYCLES_PER_INSTRUCTION)
        if self._fresh:
            self._fresh = False
        elif self.instructions >= self._limit and not self.stopped:  # this block is done again by the next run()
            self.stopped = "limit"
            self.instructions -= n
            uc.emu_stop()

    # ---- the outside ----
    def battery(self, mv: int) -> None:
        """Changes the voltage while the converter runs: its 16 places in memory."""
        self.battery_mv = mv
        if self.reg.get(DMA + 8, 0) & 1:
            self.uc.mem_write(self.reg[DMA + 0x14], struct.pack("<H", round(mv / 11 / 3300 * 4095)) * self.reg[DMA + 0x0C])

    def bluetooth(self, data: bytes) -> None:
        """Bytes arrive: the DMA puts them into the ring. Lost while the program has not set it up."""
        if not self.reg.get(DMA + 0x08 + 100, 0) & 1:
            return
        base, size = self.reg[DMA + 0x14 + 100], self._ring
        for byte in data:
            self.uc.mem_write(base + self._rx_at, bytes([byte]))
            self._rx_at = (self._rx_at + 1) % size
        self.reg[DMA + 0x0C + 100] = size - self._rx_at

    def mode(self, name: str) -> int:
        port, n = self.pins[name]
        return self.reg[GPIO + 0x400 * port + (4 if n > 7 else 0)] >> 4 * (n & 7) & 15

    def driven(self, name: str) -> int | None:
        """The level the chip gives the pin; 2 = a timer or serial port drives it; None = nobody."""
        port, n = self.pins[name]
        latch = self._odr[port] >> n & 1
        return {2: latch, 5: None if latch else 0, 10: 2, 11: 2}.get(self.mode(name))

    def motors(self, fly_active: int = 0, drive_active: int = 1, measured: bool = False) -> tuple[bool, int, int, int]:
        """(enabled, duty A, B, drive) from the pins; the signs are the invented board's (tests/board/invented_values.h), or the robot's as bench
        day 1 found them (09-open-points, "Measured on the robot"): direction pin high = the raw counter goes up = minus, for both wheels."""
        on = self.driven("BOARD_FLY_ENABLE_PIN") == fly_active and self.driven("BOARD_DRIVE_ENABLE_PIN") == drive_active
        a, b = self.reg.get(TIM1 + 0x34, 0), self.reg.get(TIM1 + 0x40, 0)
        forward, backward = self.reg.get(TIM8 + 0x34, 0), self.reg.get(TIM8 + 0x38, 0)
        if forward and backward:
            self.broken.append("both inputs of the drive bridge on (HW-5)")
        if measured:
            a = -a
        # 3.7.0: the drive's PWM runs at 20 kHz (a period of 3600 counts) or at 10 (7200, command 6B); what the motor sees is the share of the period,
        # given here as it always was, in counts of 7200.
        period = self.reg.get(TIM8 + 0x2C, 7199) + 1
        return on, a if self.driven("BOARD_FLY_A_DIR_PIN") else -a, -b if self.driven("BOARD_FLY_B_DIR_PIN") else b, (backward - forward) * 7200 // period

    def encoders(self, a: int, b: int, drive: int) -> None:
        for timer, change in ((TIM4, a), (TIM5, b), (TIM2, drive)):
            self.reg[timer + 0x24] = (self.reg.get(timer + 0x24, 0) + change) & 0xFFFF

    # ---- registers ----
    def _invalid(self, _uc, _access, address, size, _value, _user) -> bool:
        self.broken.append(f"access to {address:#x} ({size} bytes)")
        return False

    def _level(self, port: int, n: int) -> bool:
        for device, scl, sda in self._wires():
            if (port, n) == sda:
                return device.line()
            if (port, n) == scl:
                return device.scl
        if (port, n) == self.pins["BOARD_BUTTON_PIN"]:
            return not self.button
        return bool(self._odr[port] >> n & 1)

    def _wires(self):
        p = self.pins
        return ((self.sensor, p["BOARD_IMU_SCL_PIN"], p["BOARD_IMU_SDA_PIN"]), (self.eeprom, p["BOARD_EEPROM_SCL_PIN"], p["BOARD_EEPROM_SDA_PIN"]))

    def _mmio_read(self, _uc, offset, _size, base) -> int:
        address = base + offset
        if address == DWT_CYCCNT:
            self._waiting += 1
            if self._waiting > 200:  # a long wait: go through it in larger steps
                self._pass(400)
            return self.cycles & 0xFFFFFFFF
        self._waiting = 0
        if GPIO <= address < GPIO + 0x1000 and address & 0x3FF == 8:
            port = (address - GPIO) >> 10
            return sum(self._level(port, n) << n for n in range(16))
        if address == RTC_DIVL:
            if self.reg.get(RCC + 0x20, 0) & 0x8300 != 0x8300:
                return 0x7FFF
            return 0x7FFF - int(self.seconds * self.crystal_hz / 128) % 0x8000
        if address == RTC_CRL:
            return self.reg.get(address, 0) | 8
        if address in (DMA + 0x0C + 60, DMA + 0x0C + 120):  # what is still to be sent
            channel = 4 if address == DMA + 0x0C + 60 else 7
            return 1 if self.seconds < self._sending[channel] else 0
        return self.reg.get(address, 0)

    def _mmio_write(self, _uc, offset, _size, value, base) -> None:
        address = base + offset
        self._waiting = 0
        if GPIO <= address < GPIO + 0x1000:
            port = (address - GPIO) >> 10
            if address & 0x3FF == 0x10:
                self._odr[port] = self._odr[port] & ~(value >> 16) | value & 0xFFFF
            else:
                self.reg[address] = value
            for device, scl, sda in self._wires():
                if port in (scl[0], sda[0]):
                    device.set(*(not (self.reg[GPIO + 0x400 * q + (4 if n > 7 else 0)] >> 4 * (n & 7) & 15 == 5 and not self._odr[q] >> n & 1)
                                 for q, n in (scl, sda)), self.seconds)
            return
        if address == RCC:
            value = value & ~0x02020002 | (value & 1) << 1 | (value >> 16 & 1) << 17 | (value >> 24 & 1) << 25
        elif address == RCC + 4:
            pll = value & 3 == 2 and self.reg[RCC] >> 25 & 1
            factor = (value >> 18 & 15) + 2
            self.core_hz = (self.crystal_hz if value >> 16 & 1 else 4e6) * factor if pll else 8e6
            value = value & ~12 | (8 if pll else 0)
        elif address == RCC + 0x24 and value >> 24 & 1:
            value = 0
        elif address == RCC + 0x20:
            if value >> 16 & 1:
                for n in range(1, 11):
                    self.reg[BKP + 4 * n] = 0
                value = 1 << 16
            elif self.reg.get(address, 0) & 0x300:
                value = value & ~0x300 | self.reg[address] & 0x300
        elif BKP < address <= BKP + 40 and not self.reg.get(0x40007000, 0) >> 8 & 1:
            self.broken.append("backup register written while protected")
            return
        elif address == 0x40012408:
            value &= ~12
        elif address == EXTI + 0x14:
            value = self.reg.get(address, 0) & ~value
            self.reg[EXTI + 0x10] = 0
        elif address == IWDG:
            if value in (0xCCCC, 0xAAAA) and (value == 0xCCCC or self._watchdog):
                ticks = (self.reg.get(IWDG + 8, 0xFFF) + 1) * (4 << self.reg.get(IWDG + 4, 0))
                if self._watchdog:
                    self.longest_unfed = max(self.longest_unfed, self.seconds - self._watchdog[1])
                self._watchdog = (ticks / 40000, self.seconds)
        elif address == AIRCR and value & 4:
            self.stopped = "reset"
            self.uc.emu_stop()
        elif ISER <= address < ISER + 8:  # writing 1 switches on, 0 does nothing
            value |= self.reg.get(address, 0)
        elif address == DMA + 0x08 + 100 and value & 1:
            self._ring, self._rx_at = self.reg[DMA + 0x0C + 100], 0
        elif address in (DMA + 8 + 60, DMA + 8 + 120) and value & 1:
            channel, out, baud = (4, self.usb_out, 115200) if address == DMA + 8 + 60 else (7, self.bt_out, 9600)
            at = DMA + 20 * (channel - 1)
            n = self.reg[at + 0x0C]
            out += self.read(self.reg[at + 0x14], n)
            self._sending[channel] = self.seconds + n * 10 / baud
        elif address == DMA + 8 and value & 1:
            count = round(self.battery_mv / 11 / 3300 * 4095)
            self.uc.mem_write(self.reg[DMA + 0x14], struct.pack("<H", count) * self.reg[DMA + 0x0C])
        elif FLASH_REGS <= address < FLASH_REGS + 0x24:
            self._flash_register(address - FLASH_REGS, value)
            return
        self.reg[address] = value

    # ---- flash programming (PM0075) ----
    def _flash_register(self, at: int, value: int) -> None:
        cr = FLASH_REGS + 0x10
        if at == 0:
            self.reg[FLASH_REGS] = value
        elif at == 4:
            self._keys = 1 if value == 0x45670123 else 2 if value == 0xCDEF89AB and self._keys == 1 else 0
            if self._keys == 2:
                self.reg[cr] &= ~0x80
        elif at == 8:
            self.broken.append("option bytes unlocked (HW-10)")
        elif at == 0x14:
            self.reg[FLASH_REGS + 0x14] = value
        elif at == 0x10:
            if self.reg[cr] & 0x80:
                self.broken.append("flash control written while locked")
                return
            self.reg[cr] = value & ~0x40
            if value & 0x42 == 0x42:
                page = self.reg[FLASH_REGS + 0x14] & ~(PAGE - 1)
                self.flash_changes.append(("erase", page))
                if self._power_fails():
                    if self.cut_rng is None:
                        self.uc.mem_write(page, b"\xff" * (PAGE // 2))
                    else:  # some bits are 1 already
                        done = self.cut_rng.bytes(PAGE)
                        self.uc.mem_write(page, bytes(x | y for x, y in zip(self.read(page, PAGE), done)))
                    return
                self.uc.mem_write(page, b"\xff" * PAGE)
                self._pass(int(0.025 * self.core_hz))

    def _flash_write(self, uc, _access, address, size, value, _user) -> None:
        old = self.read(address, 2)
        if size != 2 or address & 1 or not self.reg[FLASH_REGS + 0x10] & 1 or self.reg[FLASH_REGS + 0x10] & 0x80 or old != b"\xff\xff":
            self.broken.append(f"flash write of {size} bytes at {address:#x} against the rules")
        self.flash_changes.append(("program", address))
        if self._power_fails() and self.cut_rng is not None:  # some of the bits that should become 0 are still 1
            self._half_done = address, struct.pack("<H", value & 0xFFFF | int.from_bytes(self.cut_rng.bytes(2), "little"))
        self._pass(int(60e-6 * self.core_hz))

    def _power_fails(self) -> bool:
        if self.cut_after is None:
            return False
        self.cut_after -= 1
        if self.cut_after < 0:
            self.stopped = "power"
            self.uc.emu_stop()
            return True
        return False
