"""Fakes: serial port and clock (any serial transmit fails the test) and a BLE bike."""

import asyncio
import contextlib
import time

from stm32bc.unicycle import GAIN_PAGES


class FakeSerial:
    instances: list = []

    def __init__(self, *args, data: dict | bytes = b"", interrupt_after=None, **kwargs):
        assert not args and not kwargs, "port must be configured before opening"
        object.__setattr__(self, "events", [])
        self.data = data
        self.interrupt_after = interrupt_after
        self.reads = 0
        self.buffer = b""
        self.is_open = False
        FakeSerial.instances.append(self)

    def __setattr__(self, name, value):
        if name in ("dtr", "rts", "rtscts", "dsrdtr", "xonxoff", "port", "baudrate"):
            self.events.append((name, value))
        object.__setattr__(self, name, value)

    def open(self):
        self.events.append(("open", None))
        self.is_open = True
        self._load()

    def _load(self):
        data = self.data
        self.buffer = data.get(self.baudrate, b"") if isinstance(data, dict) else data

    def reset_input_buffer(self):
        self._load()

    @property
    def in_waiting(self):
        return len(self.buffer)

    def read(self, size=1):
        self.reads += 1
        if self.interrupt_after and self.reads > self.interrupt_after:
            raise KeyboardInterrupt
        chunk, self.buffer = self.buffer[: min(size, 32)], self.buffer[min(size, 32) :]
        return chunk

    def write(self, *_):
        raise AssertionError("transmit attempted")

    send_break = write

    def close(self):
        self.events.append(("close", None))
        self.is_open = False


def factory(**options):
    return lambda: FakeSerial(**options)


class FakeClock:
    def __init__(self, step=0.1):
        self.now = 0.0
        self.step = step

    def __call__(self):
        self.now += self.step
        return self.now


READ_COMMANDS = {0x00, 0x01, 0x02, 0x11}
# Every command AN3155 Rev 22 Table 2 lists apart from the four read commands.
NON_READ_COMMANDS = {0x21, 0x31, 0x43, 0x44, 0x50, 0x51, 0x63, 0x73, 0x82, 0x92, 0xA1}
F1_COMMANDS = [0x00, 0x01, 0x02, 0x11, 0x21, 0x31, 0x43, 0x63, 0x73, 0x82, 0x92]

# (dtr, rts) asserted -> (NRST held low, BOOT0 high)
CIRCUITS = {
    "dtr-reset_rts-boot": lambda d, r: (d, r),
    "dtr-reset_rts-idle-boot": lambda d, r: (d, not r),
    "rts-reset_dtr-boot": lambda d, r: (r, d),
    "rts-reset_dtr-idle-boot": lambda d, r: (r, not d),
    "cross-dtr-boot": lambda d, r: (r and not d, d and not r),
    "cross-rts-boot": lambda d, r: (d and not r, r and not d),
    "none": lambda d, r: (False, False),
}


class FakeBootloaderSerial:
    """Device side of the AN3155 USART bootloader behind a DTR/RTS reset circuit.

    BOOT0 is sampled at the first sleep or I/O after NRST is released (the NRST capacitor
    delays the rising edge). Receiving any command other than the four read commands fails
    the test at once."""

    instances: list = []

    def __init__(
        self,
        *args,
        flash: bytes = b"",
        flash_kb: int = 32,
        physical_kb: int | None = None,
        circuit: str = "dtr-reset_rts-boot",
        protected: bool = False,
        double_nack: bool = False,
        chip_id: int = 0x412,
        corrupt_second_read: bool = False,
        **kwargs,
    ):
        assert not args and not kwargs, "port must be configured before opening"
        object.__setattr__(self, "events", [])
        object.__setattr__(self, "dtr", False)
        object.__setattr__(self, "rts", False)
        physical = (physical_kb or flash_kb) * 1024
        self.flash = flash.ljust(physical, b"\xff")[:physical]
        self.flash_kb = flash_kb
        self.circuit = CIRCUITS[circuit]
        self.protected = protected
        self.double_nack = double_nack
        self.chip_id = chip_id
        self.corrupt_second_read = corrupt_second_read
        self.flash_reads = 0
        self.mode = "app"  # app | reset | releasing | bootloader
        self.synced = False
        self.pending = bytearray()
        self.state = "command"
        self.address = 0
        self.received = bytearray()  # everything the host sent
        self.commands: list[int] = []  # every command opcode the device accepted
        self.out = bytearray()
        self.is_open = False
        FakeBootloaderSerial.instances.append(self)

    # Lines and reset -----------------------------------------------------------------

    def __setattr__(self, name, value):
        if name in ("dtr", "rts", "rtscts", "dsrdtr", "xonxoff", "port", "baudrate", "parity"):
            self.events.append((name, value))
        object.__setattr__(self, name, value)
        if name in ("dtr", "rts"):
            self._lines_changed()

    def _lines_changed(self):
        reset, _boot0 = self.circuit(self.dtr, self.rts)
        if reset:
            self.mode = "reset"
        elif self.mode == "reset":
            self.mode = "releasing"

    def elapse(self, _seconds=0.0):
        """Use as the client's sleep: lets NRST rise and BOOT0 be sampled."""
        if self.mode == "releasing":
            _reset, boot0 = self.circuit(self.dtr, self.rts)
            self.mode = "bootloader" if boot0 else "app"
            self.synced = False
            self.state = "command"
            self.pending.clear()
            self.out.clear()

    # Serial API ----------------------------------------------------------------------

    def open(self):
        self.events.append(("open", None))
        self.is_open = True

    def close(self):
        self.events.append(("close", None))
        self.is_open = False

    def flush(self):
        pass

    def reset_input_buffer(self):
        self.out.clear()

    @property
    def in_waiting(self):
        return len(self.out)

    def read(self, size=1):
        self.elapse()
        chunk, self.out = bytes(self.out[:size]), self.out[size:]
        return chunk

    def write(self, data):
        self.elapse()
        self.received += data
        for byte in bytes(data):
            self._byte(byte)
        return len(data)

    # Device protocol -----------------------------------------------------------------

    def _reply(self, *values):
        self.out += bytes(values)

    def _byte(self, byte):
        if self.mode != "bootloader":
            return  # the application ignores it (USART1 has always been silent)
        if not self.synced:
            if byte == 0x7F:
                self.synced = True
                self._reply(0x79)
            return
        self.pending.append(byte)
        if self.state == "command" and len(self.pending) == 2:
            self._command(*self.pending)
        elif self.state == "address" and len(self.pending) == 5:
            self._address()
        elif self.state == "length" and len(self.pending) == 2:
            self._length(*self.pending)

    def _nack(self):
        self._reply(0x1F)
        self.pending.clear()
        self.state = "command"

    def _command(self, opcode, check):
        self.pending.clear()
        if opcode ^ check != 0xFF:
            return self._nack()
        assert opcode in READ_COMMANDS, f"device received non-read command {opcode:#04x}"
        self.commands.append(opcode)
        if opcode == 0x00:
            self._reply(0x79, len(F1_COMMANDS), 0x22, *F1_COMMANDS, 0x79)
        elif opcode == 0x01:
            self._reply(0x79, 0x22, 0x00, 0x00, 0x79)
        elif opcode == 0x02:
            self._reply(0x79, 0x01, self.chip_id >> 8, self.chip_id & 0xFF, 0x79)
        elif self.protected:
            self._nack()
            if self.double_nack:
                self._reply(0x1F)
        else:
            self._reply(0x79)
            self.state = "address"

    def _readable(self, address):
        flash = 0x08000000 <= address < 0x08000000 + len(self.flash)
        return flash or 0x1FFFF000 <= address < 0x1FFFF810

    def _address(self):
        raw = bytes(self.pending)
        self.pending.clear()
        address = int.from_bytes(raw[:4], "big")
        if raw[0] ^ raw[1] ^ raw[2] ^ raw[3] != raw[4] or not self._readable(address):
            return self._nack()
        self.address = address
        self.state = "length"
        self._reply(0x79)

    def _length(self, n, check):
        if n ^ check != 0xFF:
            return self._nack()
        self.pending.clear()
        self.state = "command"
        self._reply(0x79)
        self.out += self.memory(self.address, n + 1)

    def memory(self, address, size):
        if address == 0x08000000:
            self.flash_reads += 1
        if 0x08000000 <= address < 0x08000000 + len(self.flash):
            offset = address - 0x08000000
            data = bytearray(self.flash[offset : offset + size])
            if self.corrupt_second_read and self.flash_reads == 2 and offset == 0:
                data[0] ^= 0x01
            return bytes(data)
        system = bytearray(b"\xaa" * 0x810)  # 0x1FFFF000 ...
        system[0x7E0:0x7E2] = self.flash_kb.to_bytes(2, "little")
        system[0x7E8:0x7F4] = bytes(range(1, 13))
        system[0x800:0x810] = bytes.fromhex("a55aff00ff00ff00ff00ff00ff00ff00")
        offset = address - 0x1FFFF000
        return bytes(system[offset : offset + size])


FFF1 = "0000fff1-0000-1000-8000-00805f9b34fb"
FFF2 = "0000fff2-0000-1000-8000-00805f9b34fb"
FFE1 = "0000ffe1-0000-1000-8000-00805f9b34fb"
FFE2 = "0000ffe2-0000-1000-8000-00805f9b34fb"
TUNING = {
    "bpx": "375.0",
    "bix": "0.000",
    "bdx": "-2.20",
    "spx": "65.00",
    "six": "0.050",
    "sdx": "0.000",
}


class FakeChar:
    def __init__(self, uuid, properties):
        self.uuid = uuid
        self.properties = properties


class FakeServices:
    def __init__(self, *chars):
        self._chars = {c.uuid: c for c in chars}

    def get_characteristic(self, uuid):
        return self._chars.get(str(uuid))


class FakeBike:
    """BLE bike stand-in with the real GATT layout: streams telemetry on FFF1 and records
    every write. ``on_write(bike, data)`` lets a test change behaviour after a write."""

    notify_char = FFF1

    def __init__(self, *, roll=-17.7, wheel=0, battery="3.900", streaming=True, on_write=None):
        self.roll = roll
        self.wheel = wheel
        self.tags = {**TUNING, "bat": battery}
        self.streaming = streaming
        self.on_write = on_write
        self.writes = []
        self.connected = False
        self.mtu_size = 23
        self.services = FakeServices(
            FakeChar(FFF1, ["notify", "read", "write", "write-without-response"]),
            FakeChar(FFF2, ["write", "write-without-response"]),
        )
        self._task = None

    async def __aenter__(self):
        self.connected = True
        return self

    async def __aexit__(self, *exc):
        await self.stop_notify(self.notify_char)
        self.connected = False

    async def start_notify(self, char, callback):
        assert str(char) == self.notify_char
        self._task = asyncio.create_task(self._stream(callback))

    async def stop_notify(self, char):
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    async def write_gatt_char(self, char, data, response=None):
        assert self.connected, "write while disconnected"
        self.writes.append((asyncio.get_running_loop().time(), str(char), bytes(data), response))
        if self.on_write:
            result = self.on_write(self, bytes(data))
            if asyncio.iscoroutine(result):
                await result

    @property
    def payloads(self):
        return [data for _t, _char, data, _response in self.writes]

    async def _stream(self, callback):
        index = 0
        while True:
            if self.streaming:
                roll = round(self.roll * 100)
                fast = f"{roll:05d}{10:05d}{self.wheel:04d}".encode()
                callback(None, bytearray(b"dx\x00" + fast))
                tag = list(self.tags)[index % len(self.tags)]
                index += 1
                callback(None, bytearray(tag.encode() + self.tags[tag].encode()))
            await asyncio.sleep(0.005)


class FakeUniPort:
    """The unicycle behind a COM port: one status line per read, every write recorded.

    Stands in for the pyserial object, so ListenOnlyPort and SppPort run for real."""

    def __init__(
        self, *, streaming=True, on_write=None, reads_commands=True, reads_parameters=True
    ):
        object.__setattr__(self, "events", [])
        self.streaming = streaming
        self.on_write = on_write
        self.angles = [1.7, -99.0]
        self.wheels = [0, 0, 0]
        self.gains = [700, 3, 33, 5, 25]
        self.page = 0
        self.pages = [list(page) for page in GAIN_PAGES]  # RAM: back to this at power-on
        self.reads_commands = reads_commands
        self.reads_parameters = reads_parameters
        self.writes = []  # whole frames, reassembled from single bytes
        self._frame = b""
        self.is_open = False
        self.in_waiting = 0

    def __setattr__(self, name, value):
        if name in ("dtr", "rts", "port"):
            self.events.append((name, value))
        object.__setattr__(self, name, value)

    def open(self):
        self.events.append(("open", None))
        self.is_open = True

    def close(self):
        self.events.append(("close", None))
        self.is_open = False

    def read(self, _size=1):
        assert self.is_open
        time.sleep(0.005)
        return uni_line(self) if self.streaming else b""

    def write(self, data):
        assert self.is_open
        assert len(data) == 1, "the vendor's app sends single bytes"
        self._frame += data
        if self._frame.endswith(b"\x0a\x0d"):
            self.writes.append(self._frame)
            if self._frame == b"\x79\x62\x08\x0a\x0d" and self.reads_commands:
                self.page = (self.page + 1) % len(GAIN_PAGES)
                self.gains = list(self.pages[self.page])
            if self._frame[0] == 0xAA and self.reads_parameters:
                self.take_parameters(self._frame)
            self._frame = b""
        if self.on_write:
            self.on_write(self, bytes(data))
        return len(data)

    def take_parameters(self, frame):
        """What the robot's own program does with AA AF: a length per value, then the digits."""
        lengths, digits = frame[2:7], frame[7:]
        assert frame[1] == 0xAF and len(digits) == sum(lengths) + 2
        assert digits[-2:] == b"\x0a\x0d" and len(frame) < 50  # entries in its buffer
        at = 0
        for slot, length in enumerate(lengths):
            if length:
                value = sum(
                    (d - 48) * 10 ** (length - 1 - i)
                    for i, d in enumerate(digits[at : at + length])
                )
                if self.page < 3:  # the program ignores the frame on page 4
                    self.pages[self.page][slot] = value
            at += length
        self.gains = list(self.pages[self.page])


def uni_line(robot):
    a, b = robot.angles
    d, e, f = robot.wheels
    gains = "".join(f"{tag}{v}" for tag, v in zip("GHIJK", robot.gains, strict=True))
    return f"  A:{a:.1f}B:{b:.1f}C:24.60VD:{d}E:{e}F:{f}{gains}; ".encode()


class FakeUnicycle(FakeBike):
    """Unicycle stand-in: the status text in 12-byte pieces on FFE1, as the real module does."""

    notify_char = FFE1

    def __init__(self, *, streaming=True, on_write=None, properties=("notify", "write")):
        super().__init__(streaming=streaming, on_write=on_write)
        self.angles = [1.7, -99.0]
        self.wheels = [0, 0, 0]
        self.gains = [700, 3, 33, 5, 25]
        self.services = FakeServices(
            FakeChar(FFE1, list(properties)), FakeChar(FFE2, ["write-without-response", "write"])
        )

    async def _stream(self, callback):
        while True:
            if self.streaming:
                line = uni_line(self)
                for i in range(0, len(line), 12):
                    callback(None, bytearray(line[i : i + 12]))
            await asyncio.sleep(0.005)
