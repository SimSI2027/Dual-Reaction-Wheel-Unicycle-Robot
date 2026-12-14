"""Phase 3: READ-ONLY client for the STM32 ROM serial bootloader.

Protocol: ST AN3155 Rev 22 (USART bootloader) and AN2606 Rev 71 section 21 (STM32F10xxx:
USART1 on PA9/PA10, 8 data bits, even parity, 1 stop bit, autobaud on 0x7F, ACK 0x79,
NACK 0x1F). Rules: docs/guides/safety.md, Phase 3.

Read-only by construction:

- the only command opcodes defined here are the four in ``READ_OPCODES`` (Get, Get Version,
  Get ID, Read Memory), plus the 0x7F sync byte. No other command exists in this module;
- every byte leaves through one call site, ``Bootloader._transmit``, which first runs
  ``check_frame``. A bootloader command on the wire is a byte followed by its complement, so
  ``check_frame`` refuses any such pair, anywhere in the stream and across frame boundaries,
  whose first byte is not in ``SAFE_PAIR_FIRST``. Even if host and device fell out of step,
  address or length bytes therefore cannot form any other command;
- Read Memory accepts only the flash and system-memory/option-byte areas, and only sizes
  1-16 or 256;
- a NACK to the Read Memory opcode means readout protection is active: ``ReadProtected`` is
  raised and nothing more is sent. There is no code path that could remove protection;
- DTR/RTS change only in ``_set_lines``, during the entry and exit sequences.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass

import serial

SYNC = 0x7F
ACK = 0x79
NACK = 0x1F

GET = 0x00
GET_VERSION = 0x01
GET_ID = 0x02
READ_MEMORY = 0x11
READ_OPCODES = frozenset({GET, GET_VERSION, GET_ID, READ_MEMORY})
# AN3155 Rev 22 Table 2 assigns every non-read command a code above 0x11, so a byte
# followed by its complement may only start with 0x00-0x11 (the read commands and unused
# codes) or 0xFF (not a command).
SAFE_PAIR_FIRST = frozenset(range(0x00, 0x12)) | {0xFF}

FLASH_BASE = 0x08000000
FLASH_LIMIT = 0x08080000  # 512 KB: the largest F103 of the families met here
PROBE_LIMIT = 0x08020000  # 128 KB: the largest die a part marked C6 might really be
SYSTEM_BASE = 0x1FFFF000  # bootloader ROM, then F_SIZE and the unique ID
SYSTEM_LIMIT = 0x1FFFF810  # end of the 16 option bytes
READ_AREAS = ((FLASH_BASE, FLASH_LIMIT), (SYSTEM_BASE, SYSTEM_LIMIT))
FLASH_SIZE_REG = 0x1FFFF7E0
UNIQUE_ID = 0x1FFFF7E8
OPTION_BYTES = 0x1FFFF800
BLOCK = 256
SMALL_READ = 16
RDP_LEVEL0 = 0xA5  # option byte RDP value when readout protection is off

DEFAULT_BAUD = 115200  # highest rate tested by ST (AN3155 section 2.2)
TIMEOUT = 1.0


class BootloaderError(Exception):
    """The bootloader did not behave as AN3155 describes. Nothing more is sent."""


class NoAnswer(BootloaderError):
    pass


class Refused(BootloaderError):
    """NACK where an ACK was expected."""


class ReadProtected(Refused):
    """Read Memory refused: readout protection is active. Never try to remove it."""


class AddressRejected(Refused):
    pass


class UnsafeFrame(BootloaderError):
    """A frame would put a non-read command on the wire. Should be unreachable."""


def check_frame(previous: int | None, frame: bytes) -> None:
    """Refuse a frame that contains (or completes) a byte followed by its complement,
    unless that byte is in SAFE_PAIR_FIRST."""
    stream = frame if previous is None else bytes((previous,)) + frame
    for first, second in zip(stream, stream[1:], strict=False):
        if first ^ second == 0xFF and first not in SAFE_PAIR_FIRST:
            raise UnsafeFrame(f"refused: {first:#04x} {second:#04x} would be a command")


def command_frame(opcode: int) -> bytes:
    if opcode not in READ_OPCODES:
        raise UnsafeFrame(f"refused: {opcode:#04x} is not a read command")
    return bytes((opcode, opcode ^ 0xFF))


def address_frame(address: int) -> bytes:
    raw = address.to_bytes(4, "big")
    return raw + bytes((raw[0] ^ raw[1] ^ raw[2] ^ raw[3],))


def length_frame(size: int) -> bytes:
    return bytes((size - 1, (size - 1) ^ 0xFF))


def check_read(address: int, size: int) -> None:
    if not (1 <= size <= SMALL_READ or size == BLOCK):
        raise ValueError(f"read size {size} not allowed (1-{SMALL_READ} or {BLOCK})")
    if not any(low <= address and address + size <= high for low, high in READ_AREAS):
        raise ValueError(f"address {address:#010x}+{size} is outside the readable areas")


@dataclass(frozen=True)
class LineSequence:
    """One guess at the board's DTR/RTS -> NRST/BOOT0 wiring. Steps are (dtr, rts, seconds);
    True = asserted (TTL low on the CH340). ``enter`` resets with BOOT0 high, ``leave``
    resets with BOOT0 low and ends with both lines inactive."""

    name: str
    wiring: str
    enter: tuple[tuple[bool, bool, float], ...]
    leave: tuple[tuple[bool, bool, float], ...]


# Tried in this order. A wrong guess only resets the MCU (or does nothing).
SEQUENCES = (
    LineSequence(
        "dtr-reset_rts-boot",
        "DTR asserted = reset, RTS asserted = BOOT0 high",
        ((True, True, 0.1), (False, True, 0.1)),
        ((True, False, 0.1), (False, False, 0.5)),
    ),
    LineSequence(
        "dtr-reset_rts-idle-boot",
        "DTR asserted = reset, RTS inactive = BOOT0 high (FlyMcu default)",
        ((True, False, 0.1), (False, False, 0.1)),
        ((True, True, 0.1), (False, True, 0.5), (False, False, 0.0)),
    ),
    LineSequence(
        "rts-reset_dtr-boot",
        "RTS asserted = reset, DTR asserted = BOOT0 high",
        ((True, True, 0.1), (True, False, 0.1)),
        ((False, True, 0.1), (False, False, 0.5)),
    ),
    LineSequence(
        "rts-reset_dtr-idle-boot",
        "RTS asserted = reset, DTR inactive = BOOT0 high",
        ((False, True, 0.1), (False, False, 0.1)),
        ((True, True, 0.1), (True, False, 0.5), (False, False, 0.0)),
    ),
    LineSequence(
        "cross-dtr-boot",
        "two-transistor cross circuit: RTS-only = reset, DTR-only = BOOT0 high",
        ((False, True, 0.1), (True, False, 0.1), (False, False, 0.0)),
        ((False, True, 0.1), (False, False, 0.5)),
    ),
    LineSequence(
        "cross-rts-boot",
        "two-transistor cross circuit: DTR-only = reset, RTS-only = BOOT0 high",
        ((True, False, 0.1), (False, True, 0.1), (False, False, 0.0)),
        ((True, False, 0.1), (False, False, 0.5)),
    ),
)


# Boards without an auto-download circuit (DOB V1.6: CH340N has no DTR): the owner fits the
# BOOT0-3.3 jumper and presses RST; afterwards removes it and presses RST again.
MANUAL = LineSequence(
    "manual",
    "BOOT0 jumper fitted and RST pressed by hand; DTR/RTS left inactive",
    (),
    (),
)


def open_port(port: str, baud: int = DEFAULT_BAUD, serial_factory: Callable | None = None):
    """8E1 port, created without a name so DTR/RTS are inactive before it opens."""
    handle = (serial_factory or serial.Serial)()
    handle.dtr = False
    handle.rts = False
    handle.rtscts = False
    handle.dsrdtr = False
    handle.xonxoff = False
    handle.baudrate = baud
    handle.bytesize = serial.EIGHTBITS
    handle.parity = serial.PARITY_EVEN
    handle.stopbits = serial.STOPBITS_ONE
    handle.timeout = TIMEOUT
    handle.write_timeout = TIMEOUT
    handle.port = port
    handle.open()
    return handle


class Bootloader:
    def __init__(self, handle, sleep: Callable[[float], None] | None = None) -> None:
        self._port = handle
        self._sleep = sleep or time.sleep
        self._previous: int | None = None
        self.sent = bytearray()  # every byte transmitted, for the record
        self.opcodes: list[int] = []  # every command opcode transmitted

    # Control lines -------------------------------------------------------------------

    def _set_lines(self, dtr: bool, rts: bool) -> None:
        """The only place that changes DTR/RTS."""
        self._port.dtr = dtr
        self._port.rts = rts

    def _run(self, steps: Iterable[tuple[bool, bool, float]]) -> None:
        for dtr, rts, seconds in steps:
            self._set_lines(dtr, rts)
            self._sleep(seconds)

    def release_lines(self) -> None:
        self._set_lines(False, False)

    def enter(self, sequence: LineSequence) -> bool:
        """Reset into the bootloader and sync. True if the bootloader answered."""
        self._run(sequence.enter)
        self._port.reset_input_buffer()
        for _attempt in range(2):
            self._transmit(bytes((SYNC,)))
            reply = self._port.read(1)
            if reply in (bytes((ACK,)), bytes((NACK,))):  # NACK: it was already synced
                return True
        return False

    def leave(self, sequence: LineSequence) -> None:
        """Reset with BOOT0 low (normal run mode). Sends no bytes."""
        self._run(sequence.leave)
        self.release_lines()

    # Bytes ---------------------------------------------------------------------------

    def _transmit(self, frame: bytes) -> None:
        check_frame(self._previous, frame)
        self._port.write(frame)
        self._port.flush()
        self._previous = frame[-1]
        self.sent += frame

    def _receive(self, count: int, stage: str) -> bytes:
        data = self._port.read(count)
        if len(data) != count:
            raise NoAnswer(f"{stage}: expected {count} byte(s), got {len(data)}")
        return bytes(data)

    def _expect_ack(self, stage: str, refused: type[Refused] = Refused) -> None:
        reply = self._receive(1, stage)[0]
        if reply == NACK:
            self._drain()
            raise refused(f"{stage}: NACK")
        if reply != ACK:
            raise BootloaderError(f"{stage}: unexpected byte {reply:#04x}")

    def _drain(self) -> None:
        """Some parts send a second NACK (AN3155 section 3.4 note): discard it."""
        self._sleep(0.05)
        self._port.reset_input_buffer()

    def _command(self, opcode: int, stage: str, refused: type[Refused] = Refused) -> None:
        frame = command_frame(opcode)
        self.opcodes.append(opcode)
        self._transmit(frame)
        self._expect_ack(stage, refused)

    # Read commands -------------------------------------------------------------------

    def get(self) -> tuple[int, list[int]]:
        """Get (0x00): protocol version and the opcodes the bootloader supports."""
        self._command(GET, "Get")
        count = self._receive(1, "Get length")[0] + 1
        payload = self._receive(count, "Get payload")
        self._expect_ack("Get end")
        return payload[0], list(payload[1:])

    def get_version(self) -> tuple[int, int, int]:
        """Get Version (0x01): version and two compatibility bytes."""
        self._command(GET_VERSION, "Get Version")
        version, option1, option2 = self._receive(3, "Get Version payload")
        self._expect_ack("Get Version end")
        return version, option1, option2

    def get_id(self) -> int:
        """Get ID (0x02): product ID, e.g. 0x412 for an STM32F10xxx low-density part."""
        self._command(GET_ID, "Get ID")
        count = self._receive(1, "Get ID length")[0] + 1
        pid = self._receive(count, "Get ID payload")
        self._expect_ack("Get ID end")
        return int.from_bytes(pid, "big")

    def read_memory(self, address: int, size: int) -> bytes:
        """Read Memory (0x11): up to 256 bytes from a readable area."""
        check_read(address, size)
        exchange = command_frame(READ_MEMORY) + address_frame(address) + length_frame(size)
        check_frame(self._previous, exchange)  # vet the whole exchange before its first byte
        self._command(READ_MEMORY, "Read Memory", ReadProtected)
        self._transmit(address_frame(address))
        self._expect_ack(f"Read Memory address {address:#010x}", AddressRejected)
        self._transmit(length_frame(size))
        self._expect_ack("Read Memory length")
        return self._receive(size, f"Read Memory data at {address:#010x}")

    def read_range(
        self, start: int, length: int, progress: Callable[[int], None] | None = None
    ) -> bytes:
        data = bytearray()
        for address in range(start, start + length, BLOCK):
            data += self.read_memory(address, BLOCK)
            if progress:
                progress(len(data))
        return bytes(data)


def find_bootloader(
    client: Bootloader, sequences: Iterable[LineSequence], echo: Callable[[str], None]
) -> LineSequence | None:
    for sequence in sequences:
        echo(f"Trying {sequence.name} ({sequence.wiring})")
        if client.enter(sequence):
            echo(f"Bootloader answered with {sequence.name}")
            return sequence
    client.release_lines()
    return None


def _read_beyond(client: Bootloader, start: int) -> tuple[bytes, str]:
    """Flash past the declared size, in case the die is larger than the marking."""
    data = bytearray()
    for address in range(start, PROBE_LIMIT, BLOCK):
        try:
            data += client.read_memory(address, BLOCK)
        except AddressRejected:
            return bytes(data), f"address {address:#010x} rejected"
        except NoAnswer:
            return bytes(data), f"no answer at {address:#010x}"
    return bytes(data), "read to the 128 KB limit"


def run_dump(
    client: Bootloader,
    sequences: Iterable[LineSequence] = SEQUENCES,
    *,
    id_only: bool = False,
    echo: Callable[[str], None] = lambda text: None,
) -> dict:
    """Enter, identify, read the flash twice, leave. Always ends with the lines released and,
    if the bootloader was entered, a reset into run mode."""
    result: dict = {"sequence": None, "stopped": None}
    entered = None
    try:
        entered = find_bootloader(client, sequences, echo)
        if entered is None:
            result["stopped"] = "no answer from the bootloader with any sequence"
            return result
        result["sequence"] = entered.name
        result["wiring"] = entered.wiring
        version, commands = client.get()
        result["bootloader_version"] = version
        result["commands"] = commands
        result["get_version"] = list(client.get_version())
        result["chip_id"] = client.get_id()
        echo(f"Chip ID {result['chip_id']:#05x}, bootloader {version >> 4}.{version & 15}")
        if id_only:
            return result
        try:
            size_kb = int.from_bytes(client.read_memory(FLASH_SIZE_REG, 2), "little")
        except ReadProtected:
            result["stopped"] = "readout protection active: Read Memory refused"
            return result
        result["flash_size_kb"] = size_kb
        result["unique_id"] = client.read_memory(UNIQUE_ID, 12)
        options = client.read_memory(OPTION_BYTES, SMALL_READ)
        result["option_bytes"] = options
        result["readout_protection"] = options[0] != RDP_LEVEL0
        size = size_kb * 1024 if 16 <= size_kb <= 512 else 32 * 1024
        echo(f"Flash size register: {size_kb} KB. Reading {size} bytes, twice")
        first = client.read_range(FLASH_BASE, size)
        second = client.read_range(FLASH_BASE, size)
        result["image"] = first
        result["image_second"] = second
        result["reads_match"] = first == second
        beyond, note = _read_beyond(client, FLASH_BASE + size)
        result["beyond"] = beyond
        result["beyond_note"] = note
        return result
    finally:
        if entered is not None:
            client.leave(entered)
        else:
            client.release_lines()
        result["opcodes_sent"] = sorted(set(client.opcodes))
        result["bytes_sent"] = len(client.sent)
