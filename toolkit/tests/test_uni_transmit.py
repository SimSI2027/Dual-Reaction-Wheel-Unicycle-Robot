"""Unicycle access path against fakes: only stop, neutral and page can ever be sent."""

import asyncio
import json
from pathlib import Path

import pytest
import yaml
from fakes import FFE1, FFF1, FakeBike, FakeUnicycle, FakeUniPort
from vectors import VECTORS

from stm32bc import cli, uni_transmit
from stm32bc.safety import ListenOnlyPort
from stm32bc.telemetry import watch, watch_port
from stm32bc.uni_drive import UniDriver
from stm32bc.uni_transmit import (
    APPROVED,
    GAINS,
    LIVE_MAX_AGE,
    MIN_GAP,
    UNI_COMMAND_CHAR,
    BleLink,
    ProfileError,
    Refused,
    SppPort,
    UniFrame,
    UniSender,
    load_frames,
    page_of,
    run_uni_send,
    run_uni_tune,
    tuning_step,
)
from stm32bc.unicycle import (
    CUTOFF_VOLTS,
    GAIN_PAGES,
    STATUS_CHAR,
    TILT_CUTOFF,
    ZEROS,
    BlueParser,
    UniTelemetry,
    angle_change,
)

PROFILE = Path(__file__).parents[2] / "protocol" / "devices" / "unicycle.yaml"
STOP, NEUTRAL = bytes.fromhex("7962020A0D"), bytes.fromhex("7964FFFF0A0D")
PAGE = bytes.fromhex("7962080A0D")
TUNE_40 = bytes.fromhex("AAAF020303020234303339303130303235 33300A0D")
TUNE_50 = bytes.fromhex("AAAF020303020235303339303130303235 33300A0D")
PAGE_3 = (50, 390, 100, 25, 30)
PAGE_3_TUNED = (40, 390, 100, 25, 30)
PORTS = [
    {"device": "COM3", "kind": "ch340"},
    {"device": "COM5", "kind": "bluetooth-incoming"},
    {"device": "COM6", "kind": "bluetooth-outgoing"},
]


def send(robot, action="stop", settle=0.05, **options):
    options.setdefault("frames", load_frames(PROFILE))
    return asyncio.run(
        run_uni_send("AA", action, settle=settle, client_factory=lambda _a: robot, **options)
    )


def send_spp(port, action="stop", address="COM6", settle=0.05, **options):
    options.setdefault("frames", load_frames(PROFILE))
    return asyncio.run(
        run_uni_send(
            address,
            action,
            settle=settle,
            port_factory=lambda name, baud: SppPort(name, baud, serial_factory=lambda: port),
            ports=PORTS,
            **options,
        )
    )


def profile(tmp_path, **transmit):
    path = tmp_path / "p.yaml"
    path.write_text(yaml.safe_dump({"transmit": transmit}), encoding="utf-8")
    return path


def entry(data):
    return {"hex": data, "source": "t", "confidence": "low"}


def test_repo_profile_holds_exactly_the_approved_frames():
    frames = load_frames(PROFILE)
    assert {a: f.data for a, f in frames.items()} == {
        "stop": STOP,
        "neutral": NEUTRAL,
        "page": PAGE,
    }
    assert dict(APPROVED) == frames
    with pytest.raises(TypeError):
        APPROVED["start"] = UniFrame("start", b"\x79\x62\x01\x0a\x0d")


FORBIDDEN = {
    **{f"key {n}": f"79 62 {n:02X} 0A 0D" for n in (0, 1, 3, 4, 5, 6, 7, 9)},
    "forward": "79 64 FF 0F 0A 0D",
    "back": "79 64 5A 00 0A 0D",
    "left": "79 64 B4 00 0A 0D",
    "right": "79 64 01 00 0A 0D",
    "forward left": "79 64 DF 00 0A 0D",
    "forward right": "79 64 FF 3B 0A 0D",
    "back left": "79 64 86 00 0A 0D",
    "back right": "79 64 2B 00 0A 0D",
    "slider": "79 76 10 0A 0D",
    "parameters": "AA AF 01 00 00 00 00 35 0A 0D",
    "damping 40": TUNE_40.hex(),
    "damping 50": TUNE_50.hex(),
    "cut stop key": "79 62 02 0A",
    "bike stop": "66 3A 30 2E 30 30 73 3A 30 2E 30 30",
    "empty": "",
}


@pytest.mark.parametrize("name", FORBIDDEN)
@pytest.mark.parametrize("action", ["stop", "neutral", "page", "start", "forward"])
def test_start_motion_and_parameter_frames_cannot_be_loaded(tmp_path, name, action):
    with pytest.raises(ProfileError):
        load_frames(profile(tmp_path, **{action: entry(FORBIDDEN[name])}))


def test_swapped_or_malformed_entries_are_refused(tmp_path):
    for bad in (
        {"stop": entry(NEUTRAL.hex())},
        {"stop": "79 62 02 0A 0D"},
        {"stop": {"hex": STOP.hex()}},
        {"stop": entry(12)},
        {"stop": {**entry(STOP.hex()), "confidence": "sure"}},
        {"start": entry(STOP.hex())},
        {},
    ):
        with pytest.raises(ProfileError):
            load_frames(profile(tmp_path, **bad))


@pytest.mark.parametrize("action, data", [("stop", STOP), ("neutral", NEUTRAL), ("page", PAGE)])
def test_send_writes_the_frame_once_with_response(action, data):
    robot, events = FakeUnicycle(), []
    session = send(robot, action, log=events.append)
    assert [(c, d, r) for _t, c, d, r in robot.writes] == [(FFE1, data, True)]
    assert session["refused"] is None and session["trip"] is None and session["sent"] == 1
    assert session["results"][0]["accepted"] and session["results"][0]["after"]["n"] > 0
    assert "off" in session["results"][0]["state"]
    assert not robot.connected
    tx = next(i for i, e in enumerate(events) if e.get("dir") == "tx")  # logged next to the RX
    assert events[tx]["hex"] == data.hex(" ")
    assert any(e.get("dir") == "rx" for e in events[:tx])
    assert any(e.get("dir") == "rx" for e in events[tx:])


def test_a_forged_frame_table_is_refused():
    start = UniFrame("stop", b"\x79\x62\x01\x0a\x0d")
    for action, frames in (("stop", {"stop": start}), ("start", {"start": start}), ("start", {})):
        robot = FakeUnicycle()
        session = send(robot, action, frames=frames)
        assert "not an approved frame" in session["refused"] and not robot.writes


def test_nothing_is_sent_without_live_telemetry(monkeypatch):
    robot = FakeUnicycle(streaming=False)
    assert "no live unicycle status line" in send(robot, timeout=0.1)["refused"]
    assert not robot.writes

    async def goes_silent():
        async with FakeUnicycle() as robot:
            sender = UniSender(BleLink(robot), load_frames(PROFILE))
            with pytest.raises(Refused, match="baseline"):
                await sender.send("stop")
            await sender.start()
            robot.streaming = False
            await asyncio.sleep(0.1)
            with pytest.raises(Refused, match="not live"):
                await sender.send("stop")
            assert not robot.writes

    monkeypatch.setattr(uni_transmit, "LIVE_MAX_AGE", 0.05)
    asyncio.run(goes_silent())


def test_other_devices_are_refused():
    bike = FakeBike()
    assert "not the unicycle" in send(bike)["refused"] and not bike.writes
    read_only = FakeUnicycle(properties=("notify",))
    assert "not the unicycle" in send(read_only)["refused"] and not read_only.writes


@pytest.mark.parametrize("change", [{"wheels": [3, -3, 0]}, {"angles": [3.2, 1.4]}])
def test_only_stop_is_allowed_unless_the_robot_lies_still(change):
    for action, allowed in (("neutral", False), ("page", False), ("stop", True)):
        robot = FakeUnicycle()
        vars(robot).update(change)
        session = send(robot, action)
        assert bool(robot.writes) is allowed
        assert (session["refused"] is None) is allowed


@pytest.mark.parametrize(
    "change, reason",
    [
        ({"wheels": [1, 0, 0]}, "wheel started"),
        ({"wheels": [0, 0, 5]}, "wheel started"),
        ({"gains": [700, 3, 33, 5, 26]}, "gains changed"),
        ({"angles": [1.7, -90.0]}, "moved"),
        ({"streaming": False}, "telemetry stopped"),
    ],
)
def test_watchdog_trips_and_blocks_further_sends(monkeypatch, change, reason):
    monkeypatch.setattr(uni_transmit, "LOST_AFTER", 0.05)

    async def scenario():
        robot = FakeUnicycle(on_write=lambda r, _d: vars(r).update(change))
        async with robot:
            sender = UniSender(BleLink(robot), load_frames(PROFILE))
            await sender.start()
            await sender.send("stop", settle=0.3)
            assert reason in sender.trip
            with pytest.raises(Refused, match="tripped"):
                await sender.send("stop")
            assert len(robot.writes) == 1

    asyncio.run(scenario())


def test_a_failed_write_is_reported_and_not_repeated():
    def fail(_robot, _data):
        raise OSError("gone")

    robot = FakeUnicycle(on_write=fail)
    session = send(robot)
    assert "not accepted" in session["trip"] and not session["results"][0]["accepted"]
    assert len(robot.writes) == 1


@pytest.mark.parametrize("action, data", [("stop", STOP), ("neutral", NEUTRAL), ("page", PAGE)])
def test_spp_sends_the_frame_once_with_the_lines_off(action, data):
    port, events = FakeUniPort(), []
    session = send_spp(port, action, log=events.append)
    assert port.writes == [data] and not port.is_open
    assert session["refused"] is None and session["trip"] is None and session["sent"] == 1
    assert session["results"][0]["after"]["n"] > 0
    opened = port.events.index(("open", None))
    assert {("dtr", False), ("rts", False), ("port", "COM6")} <= set(port.events[:opened])
    assert not {("dtr", True), ("rts", True)} & set(port.events)
    tx = next(i for i, e in enumerate(events) if e.get("dir") == "tx")
    assert any(e.get("dir") == "rx" for e in events[:tx])
    assert any(e.get("dir") == "rx" for e in events[tx:])


@pytest.mark.parametrize("address", ["COM3", "COM5", "COM9", "com3"])
def test_spp_refuses_usb_incoming_and_unknown_ports(address):
    port = FakeUniPort()
    with pytest.raises(ValueError, match="not an outgoing Bluetooth port"):
        send_spp(port, address=address)
    assert not port.writes and ("open", None) not in port.events


def test_spp_needs_live_telemetry_and_trips_like_ble(monkeypatch):
    silent = FakeUniPort(streaming=False)
    assert "no live" in send_spp(silent, timeout=0.1)["refused"] and not silent.writes

    spins = FakeUniPort(on_write=lambda r, _d: setattr(r, "wheels", [9, 0, 0]))
    assert "wheel started" in send_spp(spins, settle=0.3)["trip"]

    def fail(_robot, _data):
        raise OSError("gone")

    broken = FakeUniPort(on_write=fail)
    session = send_spp(broken)
    assert "not accepted" in session["trip"] and session["sent"] == 1 and broken._frame == b"\x79"


def test_spp_port_refuses_frames_that_are_not_the_approved_objects():
    fake = FakeUniPort()
    with SppPort("COM6", 9600, serial_factory=lambda: fake) as port:
        for frame in (UniFrame("start", b"\x79\x62\x01\x0a\x0d"), UniFrame("stop", STOP)):
            with pytest.raises(Refused):
                port.transmit(frame)
    assert not fake.writes


def test_check_goes_once_round_the_pages_and_proves_the_link():
    port = FakeUniPort()
    session = send_spp(port, uni_transmit.CHECK, settle=0.05)
    assert port.writes == [PAGE] * 4 and session["trip"] is None and uni_transmit.proven(session)
    seen = [tuple(r["gains"][1]) for r in session["results"]]
    assert seen == [*GAIN_PAGES[1:], GAIN_PAGES[0]] and port.page == 0
    assert 4 * len(PAGE) < 50  # entries in the firmware's receive buffer


def test_check_is_not_proven_by_a_module_that_only_takes_the_bytes():
    deaf = FakeUniPort(reads_commands=False)
    session = send_spp(deaf, uni_transmit.CHECK, settle=0.02)
    assert len(deaf.writes) == 4 and session["trip"] is None and not uni_transmit.proven(session)
    assert not any(r["answered"] for r in session["results"])
    assert not uni_transmit.proven(send_spp(FakeUniPort(), "page"))  # one step is not a round


@pytest.mark.real_time  # the status line is read between the bytes of a frame
def test_gains_may_change_only_once_and_only_after_a_page_key():
    def twice(robot, _byte):
        robot.gains = [1, 2, 3, 4, len(robot.writes) + len(robot._frame)]

    session = send_spp(FakeUniPort(on_write=twice), "page", settle=0.3)
    assert "gains changed" in session["trip"]
    changed = FakeUniPort(on_write=lambda r, _d: setattr(r, "gains", list(GAIN_PAGES[1])))
    assert "gains changed" in send_spp(changed, "stop", settle=0.3)["trip"]
    spins = FakeUniPort(on_write=lambda r, _d: setattr(r, "wheels", [9, 0, 0]))
    session = send_spp(spins, uni_transmit.CHECK, settle=0.3)
    assert "wheel started" in session["trip"] and spins.writes == [PAGE]


def test_port_monitor_reads_only():
    port, events = FakeUniPort(), []
    t = watch_port(
        "COM6",
        0.1,
        lambda *_: None,
        events.append,
        decoder=UniTelemetry,
        opener=lambda name, baud: ListenOnlyPort(name, baud, serial_factory=lambda: port),
    )
    assert t.count > 2 and t.latest.volts == 24.6 and not port.writes and not port.is_open
    assert [e for e in events if e.get("dir") == "rx"]


def test_frames_keep_their_distance(monkeypatch):
    async def scenario():
        async with FakeUnicycle() as robot:
            sender = UniSender(BleLink(robot), load_frames(PROFILE))
            await sender.start()
            for _ in range(3):
                await sender.send("stop", settle=0.01)
            times = [t for t, *_ in robot.writes]
            assert all(b - a >= 0.19 for a, b in zip(times, times[1:], strict=False))

    asyncio.run(scenario())


def test_monitor_reads_only():
    robot, events = FakeUnicycle(), []
    t = asyncio.run(
        watch(
            "AA",
            0.1,
            lambda *_: None,
            events.append,
            lambda _a: robot,
            0.02,
            char=STATUS_CHAR,
            decoder=UniTelemetry,
        )
    )
    assert t.count > 2 and t.latest.volts == 24.6 and t.state.startswith("off")
    assert not robot.writes and not any(e.get("unknown") for e in events)
    assert FFF1 != STATUS_CHAR == FFE1


def test_state_is_only_called_off_when_still_and_tilted():
    t = UniTelemetry(lambda: 0.0)
    assert t.state == "unknown" and not t.lying and not t.still
    line = "  A:{}B:{}C:24.60VD:{}E:0F:0G700H3I33J5K25; "
    for a, b, d, expected in (
        (1.7, -99.0, 0, "off"),
        (3.0, 1.0, 0, "unknown: wheels still"),
        (1.7, -99.0, 4, "WHEELS TURNING"),
    ):
        t.feed(line.format(a, b, d).encode())
        assert t.state.startswith(expected)
    assert angle_change(-179.0, 179.0) == 2.0 and angle_change(179.0, -179.0) == -2.0


def test_cli_offers_only_the_approved_actions(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(PROFILE.parents[2])
    for action in ("start", "forward", "79620A0D", "tune", "pitch_d"):
        with pytest.raises(SystemExit):
            cli.main(["uni", "send", "AA", action])
    robot = FakeUnicycle()
    real = run_uni_send

    def fake_run(*args, **options):
        return real(*args, **{**options, "client_factory": lambda _a: robot})

    monkeypatch.setattr(cli, "run_uni_send", fake_run)
    assert cli.main(["uni", "send", "AA", "stop", "--settle", "1", "--out", str(tmp_path)]) == 0
    assert robot.payloads == [STOP]
    assert "Write accepted" in capsys.readouterr().out
    (log,) = tmp_path.glob("*_uni-send-stop.jsonl")
    rows = [json.loads(line) for line in log.read_text("utf-8").splitlines()]
    assert sum(r.get("dir") == "tx" for r in rows) == 1


def test_the_shared_vectors_match_the_toolkit():
    shared = VECTORS["unicycle"]
    always = {v["name"]: bytes.fromhex(v["hex"]) for v in shared["frames"]["always"]}
    assert always == {name: APPROVED[name].data for name in ("stop", "neutral")}
    assert shared["gatt"]["data"] == UNI_COMMAND_CHAR
    page, *gains = shared["frames"]["setup"]  # what the app sends after a switch-on
    assert bytes.fromhex(page["hex"]) == APPROVED["page"].data
    for number, vector in enumerate(gains):
        values = tuple(vector["gains"])
        assert bytes.fromhex(vector["hex"]) == uni_transmit._parameter_bytes(values)
        assert page_of(values) == number and values != GAIN_PAGES[number]
    limits = shared["limits"]
    assert (limits["zero_roll"], limits["zero_pitch"]) == ZEROS
    assert limits["cutoff_lean"] == TILT_CUTOFF
    assert limits["cutoff_battery"] == CUTOFF_VOLTS
    assert (limits["telemetry_max_age_s"], limits["min_frame_gap_s"]) == (LIVE_MAX_AGE, MIN_GAP)
    assert tuple(tuple(page) for page in shared["gain_pages"]) == GAIN_PAGES
    for vector in shared["telemetry"]:
        (reading,) = BlueParser().feed(vector["text"].encode())
        assert (reading.roll, reading.pitch, reading.volts) == (
            vector["roll"],
            vector["pitch"],
            vector["volts"],
        )
        assert (reading.encoder_a, reading.encoder_b, reading.encoder_c) == (
            vector["flywheel_a"],
            vector["flywheel_b"],
            vector["drive"],
        )
        assert list(reading.gains) == vector["gains"]


def tune(robot, gain="pitch_d", value=40, address="COM6", settle=0.05, **options):
    """Over the COM port, or over BLE when ``robot`` is a BLE stand-in."""
    if isinstance(robot, FakeUnicycle):
        address, options["client_factory"] = "AA", lambda _a: robot
    factory = lambda name, baud: SppPort(name, baud, serial_factory=lambda: robot)  # noqa: E731
    return asyncio.run(
        run_uni_tune(
            address, gain, value, settle=settle, port_factory=factory, ports=PORTS, **options
        )
    )


class BlePages(FakeUnicycle):
    """Answers the page key and parameter frames like the COM port stand-in."""

    take_parameters = FakeUniPort.take_parameters

    def __init__(self, **options):
        super().__init__(**options)
        self.mtu_size = 136  # what the link to the robot reports
        self.page, self.pages = 0, [list(page) for page in GAIN_PAGES]

    async def write_gatt_char(self, char, data, response=False):
        await super().write_gatt_char(char, data, response=response)
        if bytes(data) == PAGE:
            self.page = (self.page + 1) % len(GAIN_PAGES)
            self.gains = list(self.pages[self.page])
        elif data[0] == 0xAA:
            self.take_parameters(bytes(data))


def test_the_gains_that_may_be_changed_and_their_places():
    assert {name: GAIN_PAGES[page][slot] for name, (page, slot) in GAINS.items()} == {
        "roll_p": 700, "roll_i": 3, "roll_d": 33, "turn_p": 5, "turn_i": 25,
        "turn_d": 40, "wheel_p": 8, "wheel_i": 3, "pitch_p": 1550, "pitch_i": 3,
        "pitch_d": 50, "drive_p": 390, "drive_i": 100,
    }  # fmt: skip
    with pytest.raises(TypeError):
        GAINS["roll_zero"] = (3, 0)
    for name in ("roll_zero", "heading_p", "79620A0D", ""):
        with pytest.raises(Refused, match="may be changed"):
            tuning_step(name, 1, GAIN_PAGES[0])


def test_the_frame_matches_the_one_that_worked_on_the_robot():
    assert tuning_step("pitch_d", 40, PAGE_3).frame.data == TUNE_40
    back = tuning_step("pitch_d", 50, PAGE_3_TUNED)  # 25 % of 40, but one step to factory
    assert back.frame.data == TUNE_50 and back.after == PAGE_3
    vectors = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))["tuning"]["examples"]
    assert [bytes.fromhex(h) for h in vectors.values()] == [TUNE_40, TUNE_50]


@pytest.mark.parametrize(
    "gain, value, shown, reason",
    [
        ("pitch_d", 39, PAGE_3, "more than 20%"),
        ("pitch_d", 61, PAGE_3, "more than 20%"),
        ("pitch_d", 49, PAGE_3_TUNED, "more than 20%"),
        ("pitch_d", 50, PAGE_3, "already"),
        ("pitch_d", 24, (26, 390, 100, 25, 30), "outside"),
        ("pitch_d", 76, (70, 390, 100, 25, 30), "outside"),
        ("pitch_d", 0, PAGE_3, "outside"),
        ("pitch_d", 45.0, PAGE_3, "whole number"),
        ("wheel_i", 2, GAIN_PAGES[1], "more than 20%"),
        ("wheel_p", 9, GAIN_PAGES[2], "not shown"),
        ("turn_i", 16, GAIN_PAGES[0], "more than 20%"),
    ],
)
def test_steps_beyond_the_approval_are_refused(gain, value, shown, reason):
    with pytest.raises(Refused, match=reason):
        tuning_step(gain, value, shown)


def test_pages_are_recognised_also_when_tuned():
    assert [page_of(page) for page in GAIN_PAGES] == [0, 1, 2, 3]
    assert page_of(PAGE_3_TUNED) == 2 and page_of((700, 3, 33, 5, 16)) == 0
    assert page_of((40, 9, 3, 1550, 3)) == 1
    for strange in ((1, 2, 3, 4, 5), (50, 390, 100, 25, 31), (300, 110, 0, 0, 0)):
        assert page_of(strange) is None


def test_tune_changes_one_gain_once_and_returns_to_the_first_page():
    port, events = FakeUniPort(), []
    session = tune(port, log=events.append)
    assert session["done"] and session["trip"] is None and session["refused"] is None
    assert port.writes == [PAGE, PAGE, TUNE_40, PAGE, PAGE] and not port.is_open
    assert port.page == 0 and port.gains == list(GAIN_PAGES[0])
    assert port.pages == [
        list(GAIN_PAGES[0]),
        list(GAIN_PAGES[1]),
        list(PAGE_3_TUNED),
        [*GAIN_PAGES[3]],
    ]
    assert session["results"][2]["gains"] == [list(PAGE_3), list(PAGE_3_TUNED)]
    assert [e["hex"] for e in events if e.get("dir") == "tx"][2] == TUNE_40.hex(" ")

    session = tune(port, "pitch_d", 50)  # and back
    assert session["done"] and port.pages == [list(page) for page in GAIN_PAGES]
    assert port.writes[7] == TUNE_50 and port.writes.count(TUNE_40) == 1


def test_steps_on_several_pages_add_up():
    port = FakeUniPort()
    for gain, value in (("pitch_d", 40), ("turn_i", 20), ("turn_i", 16), ("wheel_p", 9)):
        assert tune(port, gain, value)["done"], (gain, value)
    assert port.pages == [
        [700, 3, 33, 5, 16],
        [40, 9, 3, 1550, 3],
        list(PAGE_3_TUNED),
        [*GAIN_PAGES[3]],
    ]
    assert port.page == 0 and not {0x03, 0x09} & {f[2] for f in port.writes if f[0] == 0x79}


@pytest.mark.parametrize("page", [1, 2, 3])
def test_tune_finds_the_page_from_any_page(page):
    port = FakeUniPort()
    port.page, port.gains = page, list(GAIN_PAGES[page])
    assert tune(port)["done"]
    assert port.writes.count(TUNE_40) == 1 and port.pages[2] == list(PAGE_3_TUNED)
    assert port.page == 0


def test_a_refused_step_sends_no_parameter_frame():
    port = FakeUniPort()
    session = tune(port, "pitch_d", 30)
    assert "more than 20%" in session["refused"] and not session["done"]
    assert set(port.writes) == {PAGE} and port.page == 0

    other = FakeUniPort()
    other.pages[2] = [50, 390, 100, 25, 31]
    session = tune(other)
    assert "expected page 3" in session["trip"] and other.writes == [PAGE, PAGE]

    unknown = FakeUniPort()
    unknown.gains = [1, 2, 3, 4, 5]
    assert "unknown gains" in tune(unknown)["refused"] and not unknown.writes


def test_nothing_follows_a_parameter_frame_that_was_not_taken():
    deaf = FakeUniPort(reads_parameters=False)
    session = tune(deaf)
    assert "did not take" in session["trip"] and not session["done"]
    assert deaf.writes == [PAGE, PAGE, TUNE_40]

    def misread(robot, _byte):
        if robot.gains[0] == 40 and robot.page == 2:
            robot.gains = [40, 389, 100, 25, 30]

    wrong = FakeUniPort(on_write=misread)
    session = tune(wrong, settle=0.2)
    assert "gains changed" in session["trip"] and wrong.writes[-1] == TUNE_40


@pytest.mark.parametrize(
    "change", [{"wheels": [3, 0, 0]}, {"angles": [3.0, 1.0]}, {"streaming": False}]
)
def test_tune_needs_a_robot_that_lies_still_and_reports(change):
    port = FakeUniPort()
    vars(port).update(change)
    assert tune(port, timeout=0.1)["refused"] and not port.writes


def test_a_wheel_that_turns_stops_the_tuning():
    port = FakeUniPort(on_write=lambda r, _d: setattr(r, "wheels", [9, 0, 0]))
    session = tune(port)
    assert "wheel started" in session["trip"] and port.writes == [PAGE]


def test_over_ble_the_frame_goes_out_whole_in_one_write():
    robot = BlePages()
    session = tune(robot)
    assert session["done"] and robot.pages[2] == list(PAGE_3_TUNED)
    assert [d for _t, _c, d, _r in robot.writes] == [PAGE, PAGE, TUNE_40, PAGE, PAGE]
    assert all(c == FFE1 and r for _t, c, _d, r in robot.writes)

    small = BlePages()
    small.mtu_size = 23  # 20 bytes per packet: it would be cut
    session = tune(small)
    assert "does not fit" in session["refused"]
    assert {d for _t, _c, d, _r in small.writes} == {PAGE}


def test_parameter_frames_never_go_to_another_port():
    for address in ("COM3", "COM5", "COM9"):
        port = FakeUniPort()
        with pytest.raises(ValueError, match="not an outgoing Bluetooth port"):
            tune(port, address=address)
        assert not port.writes


BAD_PARAMETER_FRAMES = (
    b"\xaa\xaf\x03\x03\x03\x02\x025003901002530\x0a\x0d",  # 500
    b"\xaa\xaf\x02\x03\x03\x02\x02503901002531\x0a\x0d",  # heading gain changed
    b"\xaa\xaf\x03\x03\x01\x01\x01310100000\x0a\x0d",  # the zeros
    b"\xaa\xaf\x02\x03\x03\x02\x025039010025\x0a\x0d",  # cut
    TUNE_40 + b"\x00",
    TUNE_40[:-2],
    b"\xaa",
)


def test_both_links_check_the_bytes_of_a_parameter_frame_again():
    async def over_ble(frame):
        robot = BlePages()
        async with robot:
            with pytest.raises(Refused):
                await BleLink(robot).transmit(frame)
        assert not robot.writes

    fake = FakeUniPort()
    with SppPort("COM6", 9600, serial_factory=lambda: fake) as port:
        for data in BAD_PARAMETER_FRAMES:
            with pytest.raises(Refused):
                port.transmit(UniFrame("tune", data))
            asyncio.run(over_ble(UniFrame("tune", data)))
        with pytest.raises(Refused):
            port.transmit(UniFrame("pitch_d", TUNE_40))
    assert not fake.writes


def test_only_the_tuner_sends_parameter_frames():
    async def scenario():
        async with FakeUnicycle() as robot:
            step = tuning_step("pitch_d", 40, PAGE_3)
            for sender in (
                UniSender(BleLink(robot), {"tune": step.frame}),
                UniDriver(BleLink(robot), supervised=True),
            ):
                for name in ("tune", "pitch_d"):
                    with pytest.raises(Refused, match="not an approved frame"):
                        await sender.send(name)
            assert not robot.writes

    asyncio.run(scenario())


def test_cli_tune(monkeypatch, tmp_path, capsys):
    for wrong in (["40"], ["roll_zero", "3"], ["pitch_d", "x"], ["pitch_d"]):
        with pytest.raises(SystemExit):
            cli.main(["uni", "tune", "COM6", *wrong])
    port = FakeUniPort()
    real = run_uni_tune

    def fake_run(*args, **options):
        factory = lambda name, baud: SppPort(name, baud, serial_factory=lambda: port)  # noqa: E731
        return real(*args, **{**options, "settle": 0.05, "port_factory": factory, "ports": PORTS})

    monkeypatch.setattr(cli, "run_uni_tune", fake_run)
    to_40 = ["uni", "tune", "COM6", "pitch_d", "40", "--out", str(tmp_path)]
    assert cli.main(to_40) == 0
    assert "pitch_d is now 40" in capsys.readouterr().out and port.writes.count(TUNE_40) == 1
    assert cli.main(to_40) == 2  # already 40
    assert port.writes.count(TUNE_40) == 1
    port.reads_parameters = False
    assert cli.main(["uni", "tune", "COM6", "pitch_d", "50", "--out", str(tmp_path)]) == 3
    assert "Send nothing more" in capsys.readouterr().out
