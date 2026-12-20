"""The delay test's write path: five kinds of line, to an outgoing Bluetooth port, nothing else."""

import pytest
from fakes import FakeSerial

from stm32bc import bench_push
from stm32bc.bench_push import BenchLine, PushPort, Refused, bench_line, require_kind

GOOD = ["enable 0", "stop", "go 10", "go 99"] + [
    f"pulse {w} {d} 300 400" for w in "ab" for d in (0, 1)
]
BAD = [
    "",
    "enable 1",
    "pulse d 1 300 400",
    "pulse a 1 301 400",
    "pulse a 1 300 500",
    "pulse a 2 300 400",
    "pulse a 1 300",
    "go 9",
    "go 100",
    "go 01",
    "stop\rgo 10",
    "stop ",
    "STOP",
    "eeprom",
    "yb\x02\n",
    "pulse a 1 300 400\n",
    "g\u00f6 10",
]


def test_the_lines_of_the_delay_test_and_no_others():
    assert [bench_line(x).data for x in GOOD] == [x.encode() + b"\r" for x in GOOD]
    for text in BAD:
        with pytest.raises(Refused):
            bench_line(text)


class Writable(FakeSerial):
    """Only here a write is allowed, and noted."""

    def write(self, data):
        self.events.append(("write", data))


def test_the_port_checks_again_and_writes_the_line_once():
    FakeSerial.instances.clear()
    with PushPort("COM9", bench_push.BAUD, serial_factory=Writable) as port:
        port.transmit(bench_line("go 42"))
        for wrong in (BenchLine(b"go 42"), BenchLine(b"pulse d 1 800 500\r"), b"stop\r", "stop"):
            with pytest.raises(Refused):
                port.transmit(wrong)
        assert port.line_state == {"dtr": False, "rts": False}
    (handle,) = FakeSerial.instances
    assert [value for key, value in handle.events if key == "write"] == [b"go 42\r"]


def test_only_an_outgoing_bluetooth_port_may_be_typed_to():
    ports = [
        {"device": "COM3", "kind": "ch340"},
        {"device": "COM5", "kind": "bluetooth-incoming"},
        {"device": "COM6", "kind": "bluetooth-outgoing"},
    ]
    require_kind("com6", "bluetooth-outgoing", ports)
    require_kind("COM3", "ch340", ports)
    for port in ("COM3", "COM5", "COM7"):
        with pytest.raises(ValueError, match="not bluetooth-outgoing"):
            require_kind(port, "bluetooth-outgoing", ports)
