"""Unicycle parsers, with sample frames built from the vendor source's layout. Listen only."""

import struct
from pathlib import Path

import pytest
import yaml
from fakes import FakeSerial, factory

from stm32bc.capture import capture
from stm32bc.cli import main
from stm32bc.unicycle import ANO_FIELDS, AnoParser, BlueParser, summarize

# roll 1.5 (3F C0 00 00), every other field 0; checksum worked out by hand
HAND_FRAME = bytes.fromhex("AAAAF130 3FC00000".replace(" ", "")) + bytes(44) + b"\x74"
BLUE_LINE = b"  A:1.2B:-0.3C:24.1VD:5E:-6F:0G700H33I25J30K0; "
# recorded from the robot lying on its side, 2026-12-12 (BLE notifications, motors off)
ROBOT_LINE = b"  A:1.7B:-99.0C:24.60VD:0E:0F:0G700H3I33J5K25; "


def ano(*values: float) -> bytes:
    body = b"\xaa\xaa\xf1\x30" + struct.pack(">12f", *values)
    return body + bytes([sum(body) % 256])


def test_hand_written_frame():
    (frame,) = AnoParser().feed(HAND_FRAME)
    assert frame.roll == 1.5 and frame.motor_c == 0.0


def test_field_order_and_split_delivery():
    parser = AnoParser()
    data = ano(*range(12)) * 2
    frames = [f for i in range(0, len(data), 7) for f in parser.feed(data[i : i + 7])]
    assert len(frames) == 2
    assert [getattr(frames[0], name) for name in ANO_FIELDS] == list(range(12))
    assert parser.bad_checksums == parser.skipped_bytes == 0


def test_boot_zeros_noise_and_bad_checksum_are_skipped():
    parser = AnoParser()
    damaged = HAND_FRAME[:-1] + b"\x00"
    frames = parser.feed(bytes(53) + b"\xaa\xaa\x01" + damaged + HAND_FRAME)
    assert len(frames) == 1
    assert parser.bad_checksums == 1
    assert parser.skipped_bytes == 53 + 3 + 53


def test_blue_line_split_and_partial_first_line():
    parser = BlueParser()
    data = b"3I25J30K0; " + BLUE_LINE * 2
    readings = [r for i in range(0, len(data), 5) for r in parser.feed(data[i : i + 5])]
    assert len(readings) == 2
    first = readings[0]
    assert (first.roll, first.pitch, first.volts) == (1.2, -0.3, 24.1)
    assert (first.encoder_a, first.encoder_b, first.encoder_c) == (5, -6, 0)
    assert first.gain_set == "angle"


def test_line_recorded_from_the_robot_after_a_lost_chunk():
    damaged = ROBOT_LINE[:27] + ROBOT_LINE[47:]  # one BLE notification missing
    readings = BlueParser().feed(ROBOT_LINE + damaged + ROBOT_LINE)
    assert len(readings) >= 2
    assert all(r.gain_set == "robot" and r.volts == 24.6 and r.pitch == -99.0 for r in readings)


@pytest.mark.parametrize(
    "gains, expected",
    [(b"G8H3I5J20K40", "velocity-yaw"), (b"G8H3I5J91K40", None), (b"G375H0I0J0K0", None)],
)
def test_blue_gain_sets(gains, expected):
    (reading,) = BlueParser().feed(BLUE_LINE.replace(b"G700H33I25J30K0", gains))
    assert reading.gain_set == expected


def test_summary_of_a_listen_only_capture(tmp_path: Path):
    FakeSerial.instances.clear()
    clock = iter(x / 10 for x in range(100)).__next__
    path = capture("uni", "COM9", 9600, 1.0, tmp_path, factory(data=BLUE_LINE), clock)
    result = summarize("bt", path.with_suffix(".bin").read_bytes(), 1.0, [[0.2, len(BLUE_LINE)]])
    assert result["frames"] == 1 and result["gain_sets"] == ["angle"]
    assert result["longest_gap_s"] == 0.8
    assert result["fields"]["volts"]["last"] == 24.1
    events = FakeSerial.instances[0].events
    assert all(value is False for key, value in events if key in ("dtr", "rts"))


def test_summary_without_data_and_bad_link():
    assert summarize("usb", b"", 2.0)["frames"] == 0
    with pytest.raises(ValueError):
        summarize("ble", b"", 1.0)


def test_uni_decode_command(tmp_path: Path, capsys):
    file = tmp_path / "x.bin"
    file.write_bytes(HAND_FRAME)
    assert main(["uni-decode", str(file), "--link", "usb"]) == 0
    assert '"frames": 1' in capsys.readouterr().out


def test_profile_stays_out_of_the_bike_whitelist():
    root = Path(__file__).parents[1]
    profile = yaml.safe_load((root / "protocol" / "devices" / "unicycle.yaml").read_text("utf-8"))
    assert set(profile["transmit"]) == {"stop", "neutral", "page"}
    assert [f["name"] for f in profile["telemetry"]["usb"]["fields"]] == list(ANO_FIELDS)
    assert "unicycle" not in (root / "protocol" / "candidates.yaml").read_text("utf-8").lower()


def test_unreadable_lines_are_counted_but_not_the_first_cut_one():
    good = b"  A:1.7B:-99.0C:24.60VD:0E:0F:0G700H3I33J5K25; "
    parser = BlueParser()
    assert len(parser.feed(good[20:] + good)) == 1
    assert parser.bad_lines == 0  # cut by connecting in the middle of a line
    parser.feed(good + good[:20] + good[30:] + good)
    assert parser.bad_lines == 1
    parser.feed(good * 3)
    assert parser.bad_lines == 1
