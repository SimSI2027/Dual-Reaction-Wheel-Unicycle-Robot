import json
import random
from types import SimpleNamespace

import pytest
from fakes import FakeClock, FakeSerial, factory

from stm32bc import bluetooth, cli
from stm32bc.analysis import (
    analyse,
    classify,
    parse_app_telemetry,
    parse_bike_telemetry,
    score,
)
from stm32bc.capture import baud_scan, capture, safe_label, save_notifications
from stm32bc.diff import diff_captures
from stm32bc.ports import classify_port, list_com_ports
from stm32bc.privacy import scrub
from stm32bc.report import render

NOISE = bytes(random.Random(1).randrange(128, 256) for _ in range(300))
TEXT = b"roll:1.25,speed:0\r\n" * 20
APP = b"A1B2C3D4E5F6G7.5H8I9J10K11;\n"
BINARY = b"".join(bytes([0xAA, 0x55, i, (i * 37) % 256, 3]) for i in range(60))


def test_classify():
    assert classify(b"") == "silent"
    assert classify(TEXT) == "text"
    assert classify(APP * 3) == "app-telemetry"
    assert classify(BINARY) == "binary-framed"
    assert classify(NOISE) == "unstructured"


def test_app_telemetry_fields():
    frame = parse_app_telemetry(APP)[0]
    assert frame["A"] == "1" and frame["G"] == "7.5" and frame["K"] == "11"


def test_bike_telemetry_over_ble(tmp_path):
    def result(payload):
        packets = [b"dx\x00" + payload, b"bpx375.0", b"bat3.581"]
        return {
            "time_utc": "2026-01-01T00:00:00+00:00",
            "notifications": [{"t": i / 10, "hex": p.hex(" ")} for i, p in enumerate(packets * 3)],
        }

    side = save_notifications("side", result(b"-1767000100000"), tmp_path)
    up = save_notifications("up", result(b"08898-0624-173"), tmp_path)
    data = up.with_suffix(".bin").read_bytes()
    assert classify(data) == "bike-telemetry"
    fields = parse_bike_telemetry(data)
    assert fields["roll_deg"][0] == 88.98 and fields["gyro_rate"][0] == -624
    assert fields["wheel"][0] == -173 and fields["balance_p"][0] == 375.0
    changed = {f["field"]: f["changed"] for f in diff_captures([side, up])["fields"]}
    assert changed["roll_deg"] and changed["wheel"] and not changed["balance_p"]
    assert "## Bike telemetry" in render(up)


def test_framing_detection():
    framing = analyse(BINARY)["framing"]
    assert framing["header"] == "aa 55" and framing["length"] == 5


def test_baud_scores_rank_clean_data_first():
    assert score(analyse(TEXT)) > score(analyse(NOISE))
    assert score(analyse(BINARY)) > score(analyse(NOISE))
    assert score(analyse(TEXT)) > score(analyse(bytes(300)))
    assert score(analyse(b"")) == 0


def test_baud_scan_ranks_and_opens_once():
    FakeSerial.instances.clear()
    result = baud_scan(
        "COM9",
        dwell=3,
        bauds=(9600, 115200, 230400),
        serial_factory=factory(data={9600: NOISE, 115200: TEXT}),
        clock=FakeClock(),
    )
    assert result["results"][0]["baud"] == 115200
    assert len(FakeSerial.instances) == 1
    assert result["dtr"] is False and result["rts"] is False


def run_capture(tmp_path, label, data, **options):
    return capture(
        label,
        "COM9",
        115200,
        3,
        tmp_path,
        serial_factory=factory(data=data, **options),
        clock=FakeClock(),
    )


def test_capture_writes_three_files_without_paths(tmp_path):
    path = run_capture(tmp_path, "side idle", TEXT)
    meta = json.loads(path.read_text())
    assert meta["label"] == "side-idle" and meta["bytes"] == len(TEXT)
    assert path.with_suffix(".bin").read_bytes() == TEXT
    assert "|roll:1.25" in path.with_suffix(".log").read_text()
    assert str(tmp_path) not in path.read_text()


def test_capture_survives_ctrl_c(tmp_path):
    path = run_capture(tmp_path, "x", TEXT, interrupt_after=2)
    meta = json.loads(path.read_text())
    assert meta["interrupted"] and 0 < meta["bytes"] < len(TEXT)
    assert not FakeSerial.instances[-1].is_open


def test_safe_label():
    assert safe_label("../up right") == "up-right"
    with pytest.raises(ValueError):
        safe_label("///")


def test_diff_finds_changing_field(tmp_path):
    side = run_capture(tmp_path, "side", b"roll:89.9,temp:25\r\n" * 10)
    up = run_capture(tmp_path, "up", b"roll:0.4,temp:25\r\n" * 10)
    result = diff_captures([side, up])
    changed = {f["field"]: f["changed"] for f in result["fields"]}
    assert changed == {"roll:#,temp:# [0]": True, "roll:#,temp:# [1]": False}
    out = tmp_path / "diff.json"
    out.write_text(json.dumps(result))
    assert "**yes**" in render(out)


def test_report_from_capture(tmp_path):
    path = run_capture(tmp_path, "app", APP * 5)
    text = render(path)
    assert "# Capture: app" in text and "App-format telemetry" in text


def test_scrub_removes_identifiers():
    out = scrub(r"C:\Users\someone\x.bin AA:BB:CC:DD:EE:FF BTHENUM\x&001122334455_C000")
    assert "someone" not in out and "BB:CC" not in out and "001122334455" not in out


def test_port_classification():
    assert classify_port(0x1A86, "USB VID:PID=1A86:7523", "USB-SERIAL CH340") == "ch340"
    bt = r"BTHENUM\{00001101-0000-1000-8000-00805F9B34FB}_LOCALMFG&0000\7&1&0&"
    assert classify_port(None, bt + "000000000000_00000000", "") == "bluetooth-incoming"
    assert classify_port(None, bt + "98D331F41234_C00000000", "") == "bluetooth-outgoing"
    fake = SimpleNamespace(
        device="COM4", vid=0x1A86, pid=0x7523, description="CH340", hwid="USB VID:PID=1A86:7523"
    )
    assert list_com_ports([fake])[0]["vid_pid"] == "1A86:7523"


PNP = json.dumps(
    [
        {"FriendlyName": "Radio", "Status": "OK", "InstanceId": "USB\\VID_8087&PID_0026\\5"},
        {"FriendlyName": "HC-05", "Status": "OK", "InstanceId": "BTHENUM\\DEV_98D331F41234\\7"},
    ]
)


class FakeScanner:
    @staticmethod
    async def discover(timeout, return_adv):
        device = SimpleNamespace(address="AA:BB:CC:DD:EE:FF", name="BT05")
        adv = SimpleNamespace(
            local_name="BT05", rssi=-50, service_uuids=["ffe0"], manufacturer_data={76: b"\x01"}
        )
        return {device.address: (device, adv)}


def test_bt_info_with_mocks(tmp_path):
    result = bluetooth.bt_info(1, pnp=lambda: PNP, scanner=FakeScanner)
    assert result["adapter_ok"] and result["paired"][0]["transport"] == "classic"
    assert result["ble_devices"][0]["name"] == "BT05"
    path = tmp_path / "bt.json"
    path.write_text(json.dumps(result))
    text = render(path)
    assert "Working adapter: yes" in text and "HC-05" not in text


class FakeClient:
    def __init__(self, address):
        chars = [
            SimpleNamespace(uuid="ffe1", properties=["notify", "write"]),
            SimpleNamespace(uuid="2a00", properties=["read"]),
        ]
        self.services = [SimpleNamespace(uuid="ffe0", description="UART", characteristics=chars)]

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def read_gatt_char(self, char):
        return bytearray(b"BT05")

    async def start_notify(self, char, callback):
        callback(char, bytearray(b"hello"))

    async def stop_notify(self, char):
        pass

    async def write_gatt_char(self, *args):
        raise AssertionError("transmit attempted")


def test_ble_inspect_reads_and_listens_only(tmp_path):
    import asyncio

    result = asyncio.run(bluetooth.inspect("AA:BB:CC:DD:EE:FF", 0.01, FakeClient))
    assert result["notifications"][0]["hex"] == b"hello".hex(" ")
    assert result["services"][0]["chars"][1]["value_hex"] == b"BT05".hex(" ")
    path = tmp_path / "ble.json"
    path.write_text(json.dumps(result))
    assert "AA:**" in render(path)


@pytest.mark.parametrize(
    "command", ["ports", "bt-info", "ble-inspect", "baud-scan", "log", "diff", "report"]
)
def test_every_subcommand_has_help(command, capsys):
    with pytest.raises(SystemExit) as exit_info:
        cli.main([command, "--help"])
    assert exit_info.value.code == 0
    assert "usage:" in capsys.readouterr().out
