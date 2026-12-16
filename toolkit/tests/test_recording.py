"""Recordings: the published example, the USB stream, and that recording never sends."""

import json
import math
import struct
from pathlib import Path

import pytest
from fakes import FakeClock, FakeSerial, factory

from stm32bc import recording
from stm32bc.recording import (
    RecordingError,
    UsbParser,
    pack_leftovers,
    read_recording,
    record_usb,
    require_usb_port,
)

ROOT = Path(__file__).parents[2]
EXAMPLE = ROOT / "protocol" / "recording-example.jsonl"
STEP = (3.1, -12.25, 40.0, 1, -2, 3, 12, -4, 2, 120, -3500, 0)


def frame(kind: int, payload: bytes) -> bytes:
    raw = bytes([0xAA, 0xAA, kind, len(payload)]) + payload
    return raw + bytes([sum(raw) & 0xFF])


def f1(*values) -> bytes:
    return frame(0xF1, struct.pack(">12f", *(values or STEP)))


STATE_1 = frame(0xF2, struct.pack(">12f", 100, 2, 0, 2, 3.0, 1.0, 5, 80, 900, 24.6, 12345, 0))
STATE_2 = frame(
    0xF2,
    struct.pack(
        ">HBBHhhhhHHHHIHHHH",
        200, 2, 7, 1026, 350, -100, 312, 95, 5, 900, 850, 24600, 70000, 1, 9, 2, 0,
    ),
)  # fmt: skip
EVENT = frame(0xF3, struct.pack(">BIhhh", 3, 70001, 7, 4, -300))


def test_the_published_example_is_read():
    lines = list(read_recording(EXAMPLE))
    assert (lines[0]["format"], lines[0]["source"], len(lines)) == (1, "app", 97)
    assert lines[-1]["k"] == "end" and lines[-1]["lines"] == 97
    assert any(line["k"] == "something_new" for line in lines)


def test_every_frame_of_the_usb_stream():
    lines = UsbParser().feed(f1() + STATE_1 + STATE_2 + EVENT)
    assert [line["k"] for line in lines] == ["f1", "f2", "f2", "f3"]
    assert lines[0]["v"] == list(STEP)  # 3.1, not 3.0999999046325684
    assert lines[1] == {
        "k": "f2", "layout": 1, "version": 100, "mode": 2, "reason": 0, "flags": 2, "zero_roll": 3,
        "zero_pitch": 1, "features": 5, "deadzone": 80, "tick_us_max": 900, "battery_v": 24.6,
        "ticks": 12345, "imu_missing": 0,
    }  # fmt: skip
    assert lines[2] == {
        "k": "f2", "layout": 2, "version": 200, "mode": 2, "reason": 7, "flags": 1026,
        "zero_roll": 3.5, "zero_pitch": -1.0, "est_roll": 3.12, "est_pitch": 0.95, "features": 5,
        "tick_us_max": 900, "tick_us_last": 850, "battery_v": 24.6, "ticks": 70000, "imu_late": 1,
        "frames_ok": 9, "link_errors": 2, "watchdog_resets": 0,
    }  # fmt: skip
    assert lines[3] == {"k": "f3", "event": 3, "tick": 70001, "args": [7, 4, -300]}


def test_the_names_are_those_of_the_format():
    text = (ROOT / "protocol" / "recording-format.md").read_text(encoding="utf-8")
    for name in (*recording.STATE_1, *(name for name, _ in recording.STATE_2)):
        assert f"`{name}`" in text, name


@pytest.mark.parametrize("size", [1, 7, 64])
def test_split_and_damaged_input(size):
    broken = bytearray(f1())
    broken[20] ^= 1
    stream = b"\xaa\xaaxx" + f1() + bytes(broken) + STATE_2 + b"\xaa" + EVENT + f1()
    parser = UsbParser()
    lines = [x for i in range(0, len(stream), size) for x in parser.feed(stream[i : i + size])]
    assert [line["k"] for line in lines] == ["f1", "f2", "f3", "f1"]
    assert (parser.frames, parser.bad_checksums) == (2, 1)


def test_a_float_that_is_no_number_is_left_out():
    parser = UsbParser()
    assert parser.feed(f1(math.nan, *STEP[1:]) + f1(math.inf, *STEP[1:])) == []
    assert parser.bad_checksums == 2


def test_recording_a_port_listens_only_and_packs_the_file(tmp_path):
    data = f1() * 50 + STATE_2
    serial = factory(data=data, interrupt_after=200)  # its write() fails the test
    result = record_usb("COM3", tmp_path, clock=FakeClock(0.01), serial_factory=serial)
    assert result["frames"] == 50 and result["why"] == "closed"
    path = result["path"]
    assert path.name.endswith("-usb.jsonl.gz") and list(tmp_path.iterdir()) == [path]
    lines = list(read_recording(path))
    assert (lines[0]["source"], lines[0]["robot"]) == ("usb", recording.UNICYCLE)
    assert lines[0]["start_utc"].endswith("Z")
    assert [line["k"] for line in lines].count("f1") == 50
    assert lines[-1]["lines"] == len(lines)
    times = [line["t"] for line in lines]
    assert times == sorted(times)
    assert "COM3" not in json.dumps(lines)
    events = FakeSerial.instances[-1].events
    assert ("dtr", True) not in events and ("rts", True) not in events
    assert events[-1] == ("close", None)


def test_a_port_that_goes_away_keeps_what_came(tmp_path):
    class Unplugged(FakeSerial):
        def read(self, size=1):
            chunk = super().read(size)
            if not chunk:
                raise OSError("gone")
            return chunk

    result = record_usb(
        "COM3", tmp_path, clock=FakeClock(), serial_factory=lambda: Unplugged(data=f1() * 3)
    )
    assert (result["why"], result["frames"]) == ("lost", 3)
    assert list(read_recording(result["path"]))[-1]["why"] == "lost"


def test_what_is_no_recording_is_refused(tmp_path):
    path = tmp_path / "x"
    for text in ("", "roll,pitch\n", '{"k":"recording","t":0,"format":2}\n', "[]\n", '{"k":"s"}\n'):
        path.write_text(text, encoding="utf-8")
        with pytest.raises(RecordingError):
            list(read_recording(path))
    path.write_text('{"k":"recording","t":0,"format":1}\n{"k":"f1","t":1}\n{"k":"f', "utf-8")
    assert len(list(read_recording(path))) == 2


def test_leftovers_are_packed_unless_still_written(tmp_path):
    (tmp_path / "20261216-120000-usb.jsonl").write_text("{}\n", encoding="utf-8")
    assert pack_leftovers(tmp_path) == []
    assert [p.name for p in pack_leftovers(tmp_path, older_than=-1)] == [
        "20261216-120000-usb.jsonl.gz"
    ]


def test_only_a_usb_port_is_recorded():
    ports = [
        {"device": "COM3", "kind": "ch340"},
        {"device": "COM6", "kind": "bluetooth-outgoing"},
    ]
    require_usb_port("com3", ports)
    for port in ("COM6", "COM9"):
        with pytest.raises(ValueError):
            require_usb_port(port, ports)
