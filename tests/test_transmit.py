"""Phase 2 transmit safety: whitelist, gates, dead-man stop, e-stop and watchdog."""

import asyncio
import inspect
import time
from pathlib import Path

import pytest
import yaml
from fakes import FFF2, FakeBike
from vectors import FRAMES

from stm32bc import transmit
from stm32bc.transmit import (
    MAX_FAMILIES,
    MAX_FRAMES,
    Refused,
    Sender,
    WhitelistError,
    forbidden_reason,
    load_whitelist,
    run_session,
)

REPO_WHITELIST = Path(__file__).parents[1] / "protocol" / "candidates.yaml"
LEFT, STOP = bytes.fromhex("47"), bytes.fromhex("5A")


def base_doc():
    return {
        "schema": 1,
        "families": [
            {
                "id": "test",
                "rank": 1,
                "source": "unit test",
                "confidence": "low",
                "frames": {
                    "stop": {"hex": "5A", "source": "t", "confidence": "low"},
                    "steer_left": {"hex": "47", "source": "t", "confidence": "low"},
                },
            }
        ],
    }


def write(tmp_path, doc):
    path = tmp_path / "w.yaml"
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return path


@pytest.fixture
def family(tmp_path):
    return load_whitelist(write(tmp_path, base_doc()))["test"]


def run(coro):
    return asyncio.run(coro)


# ---- whitelist -------------------------------------------------------------------


def test_repository_whitelist_is_valid_and_small():
    families = load_whitelist(REPO_WHITELIST)
    assert 1 <= len(families) <= MAX_FAMILIES
    ranks = [f.rank for f in families.values()]
    assert ranks == sorted(ranks)
    for fam in families.values():
        assert "stop" in fam.frames and len(fam.frames) <= MAX_FRAMES
        assert all(forbidden_reason(frame.data) is None for frame in fam.frames.values())


def mutate(doc, change):
    change(doc)
    return doc


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["families"][0]["frames"].update(
            set_pid={"hex": "01", "source": "t", "confidence": "low"}
        ),
        lambda d: d["families"][0]["frames"]["stop"].update(value=375),
        lambda d: d["families"][0]["frames"].pop("stop"),
        lambda d: d["families"].extend([dict(d["families"][0], id=f"f{i}") for i in range(4)]),
        lambda d: d["families"][0]["frames"]["stop"].update(hex="5G"),
        lambda d: d["families"][0]["frames"]["stop"].update(hex="41 " * 21),
        lambda d: d["families"][0]["frames"]["steer_left"].update(hex="5A"),
        lambda d: d["families"][0].update(params={"bpx": 1}),
        lambda d: d.update(raw_frames=["01"]),
    ],
    ids=[
        "unknown-action",
        "extra-frame-key",
        "missing-stop",
        "too-many-families",
        "bad-hex",
        "too-long",
        "duplicate-bytes",
        "extra-family-key",
        "extra-top-key",
    ],
)
def test_schema_rejects_anything_outside_it(tmp_path, change):
    with pytest.raises(WhitelistError):
        load_whitelist(write(tmp_path, mutate(base_doc(), change)))


@pytest.mark.parametrize(
    "hex_text",
    [v["hex"] for v in FRAMES["forbidden"] if "text" not in v],
    ids=[v["why"] for v in FRAMES["forbidden"] if "text" not in v],
)
def test_settings_frames_cannot_be_loaded(tmp_path, hex_text):
    doc = base_doc()
    doc["families"][0]["frames"]["stop"]["hex"] = hex_text
    with pytest.raises(WhitelistError, match="forbidden"):
        load_whitelist(write(tmp_path, doc))


def test_sender_accepts_only_action_names():
    params = list(inspect.signature(Sender.command).parameters)
    assert params == ["self", "action", "hold", "settle"]
    assert not [n for n in dir(Sender) if "raw" in n.lower() or "bytes" in n.lower()]


# ---- gates -----------------------------------------------------------------------


def test_no_telemetry_means_no_transmission(family):
    bike = FakeBike(streaming=False)
    session = run(run_session("x", family, ["stop"], timeout=0.3, client_factory=lambda _a: bike))
    assert "no live telemetry" in session["refused"]
    assert bike.writes == []


def test_stale_telemetry_blocks_commands(family):
    async def scenario():
        bike = FakeBike()
        async with bike:
            sender = Sender(bike, family)
            await sender.start(1.0)
            bike.streaming = False
            await asyncio.sleep(0.4)
            with pytest.raises(Refused, match="not live"):
                await sender.command("stop")
        return bike

    assert run(scenario()).writes == []


@pytest.mark.parametrize(
    ("kwargs", "upright", "match"),
    [
        ({"battery": "3.550"}, False, "battery"),
        ({"roll": 88.0}, False, "not lying on its side"),
        ({"roll": -17.7}, True, "did not stay"),
        ({}, False, "not whitelisted"),
    ],
)
def test_gates_refuse_without_sending(family, kwargs, upright, match):
    bike = FakeBike(**kwargs)
    action = "centre" if not kwargs else "stop"
    session = run(
        run_session(
            "x",
            family,
            [action],
            upright=upright,
            timeout=1.0,
            wait_upright=0.3,
            client_factory=lambda _a: bike,
        )
    )
    assert match in session["refused"]
    assert bike.writes == []


def test_upright_test_sends_when_inside_band(family):
    bike = FakeBike(roll=88.0)
    session = run(
        run_session(
            "x",
            family,
            ["stop"],
            upright=True,
            from_side=False,
            settle=0.1,
            client_factory=lambda _a: bike,
        )
    )
    assert session["refused"] is None and bike.payloads == [STOP]


# ---- dead-man, e-stop ------------------------------------------------------------


def test_movement_is_followed_by_stop_within_hold(family):
    bike = FakeBike()
    session = run(
        run_session(
            "x", family, ["steer_left"], hold=0.2, settle=0.1, client_factory=lambda _a: bike
        )
    )
    assert session["trip"] is None
    assert bike.payloads == [LEFT, STOP]
    assert all(char == FFF2 and response is True for _t, char, _d, response in bike.writes)
    gap = bike.writes[1][0] - bike.writes[0][0]
    assert 0.15 <= gap <= 0.95


def test_hold_above_one_second_is_refused(family):
    bike = FakeBike()
    session = run(
        run_session("x", family, ["steer_left"], hold=1.5, client_factory=lambda _a: bike)
    )
    assert "hold" in session["refused"] and bike.writes == []


def test_ctrl_c_sends_stop_then_disconnects(family):
    bike = FakeBike()
    events = []

    async def scenario():
        task = asyncio.create_task(
            run_session(
                "x",
                family,
                ["steer_left"],
                hold=1.0,
                log=events.append,
                client_factory=lambda _a: bike,
            )
        )
        while not bike.writes:
            await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    run(scenario())
    assert bike.payloads == [LEFT, STOP]
    assert bike.writes[1][0] - bike.writes[0][0] < 0.5
    assert [e["why"] for e in events if e.get("dir") == "tx"] == ["command", "estop"]
    assert bike.connected is False


def test_ctrl_c_while_settling_sends_one_stop(family):
    bike = FakeBike()

    async def scenario():
        task = asyncio.create_task(
            run_session(
                "x", family, ["steer_left"], hold=0.1, settle=5.0, client_factory=lambda _a: bike
            )
        )
        while len(bike.writes) < 2:
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    run(scenario())
    assert bike.payloads == [LEFT, STOP, STOP]
    assert bike.connected is False


# ---- frame gap, failed stop ------------------------------------------------------


def test_frames_are_at_least_50_ms_apart(family):
    bike = FakeBike()

    async def scenario():
        task = asyncio.create_task(
            run_session("x", family, ["steer_left"], hold=1.0, client_factory=lambda _a: bike)
        )
        while not bike.writes:
            await asyncio.sleep(0.001)
        task.cancel()  # e-stop right after the command frame
        with pytest.raises(asyncio.CancelledError):
            await task

    run(scenario())
    assert bike.payloads == [LEFT, STOP]
    assert bike.writes[1][0] - bike.writes[0][0] >= 0.045


def fail_stops(count):
    failures = []

    def on_write(bike, data):
        if data == STOP and len(failures) < count:
            failures.append(data)
            raise OSError("link error")

    return on_write


def test_failed_stop_is_retried(family):
    bike = FakeBike(on_write=fail_stops(2))
    session = run(
        run_session(
            "x", family, ["steer_left"], hold=0.1, settle=0.1, client_factory=lambda _a: bike
        )
    )
    assert session["trip"] is None
    assert bike.payloads == [LEFT, STOP, STOP, STOP]


def test_unacknowledged_stop_is_tried_again_before_disconnect(family):
    bike = FakeBike(on_write=fail_stops(3))
    session = run(
        run_session(
            "x", family, ["steer_left"], hold=0.1, settle=0.1, client_factory=lambda _a: bike
        )
    )
    assert "stop frame not acknowledged" in session["trip"]
    assert bike.payloads == [LEFT, STOP, STOP, STOP, STOP]
    assert bike.connected is False


def hang_stops(count):
    """The first ``count`` stop writes never return (a radio stack that stalls)."""
    hung = []

    def on_write(bike, data):
        if data == STOP and len(hung) < count:
            hung.append(data)
            return asyncio.sleep(3600)
        return None

    return on_write


def test_a_stop_write_that_hangs_is_abandoned_and_tried_again(family, monkeypatch):
    monkeypatch.setattr(transmit, "STOP_TRY_TIMEOUT", 0.05)
    bike = FakeBike(on_write=hang_stops(1))
    session = run(
        run_session(
            "x", family, ["steer_left"], hold=0.1, settle=0.1, client_factory=lambda _a: bike
        )
    )
    assert session["trip"] is None
    assert bike.payloads == [LEFT, STOP, STOP]


def test_stop_writes_that_all_hang_trip_and_end_within_the_time_limit(family, monkeypatch):
    monkeypatch.setattr(transmit, "STOP_TRY_TIMEOUT", 0.05)
    bike = FakeBike(on_write=hang_stops(99))
    start = time.monotonic()
    session = run(
        run_session(
            "x", family, ["steer_left"], hold=0.1, settle=0.1, client_factory=lambda _a: bike
        )
    )
    assert "stop frame not acknowledged (TimeoutError)" in session["trip"]
    assert bike.payloads[0] == LEFT
    assert bike.payloads[1:] == [STOP] * (len(bike.payloads) - 1)
    assert len(bike.payloads) >= 1 + transmit.STOP_TRIES
    assert time.monotonic() - start < 5.0
    assert bike.connected is False


# ---- watchdog --------------------------------------------------------------------


def changes_pid(bike, data):
    bike.tags["bpx"] = "380.0"


@pytest.mark.parametrize(
    ("on_write", "match"),
    [
        (changes_pid, "PID value changed: bpx 375.0 -> 380.0"),
        (lambda bike, data: setattr(bike, "streaming", False), "telemetry stopped"),
        (lambda bike, data: setattr(bike, "wheel", 150), "reaction-wheel"),
        (lambda bike, data: setattr(bike, "roll", 40.0), "roll moved"),
    ],
    ids=["pid", "telemetry-lost", "wheel-on-side", "roll-moved"],
)
def test_watchdog_stops_movement_once_then_halts(family, on_write, match):
    bike = FakeBike(on_write=lambda b, d: on_write(b, d) if d == LEFT else None)
    session = run(
        run_session(
            "x",
            family,
            ["steer_left", "stop", "steer_left"],
            hold=1.0,
            settle=0.2,
            client_factory=lambda _a: bike,
        )
    )
    assert match in session["trip"]
    assert bike.payloads == [LEFT, STOP]
    assert bike.writes[1][0] - bike.writes[0][0] < 0.6  # stopped early, not after the hold


def test_pid_change_after_a_stop_frame_halts_without_more_tx(family):
    bike = FakeBike(on_write=changes_pid)
    session = run(
        run_session("x", family, ["stop", "steer_left"], settle=0.3, client_factory=lambda _a: bike)
    )
    assert "PID value changed" in session["trip"]
    assert bike.payloads == [STOP]
    assert session["final_tuning"]["bpx"] == "380.0"


# ---- hands-free upright ----------------------------------------------------------


@pytest.fixture
def quick_steady(monkeypatch):
    monkeypatch.setattr("stm32bc.transmit.STEADY_UPRIGHT", 0.2)


def test_upright_waits_for_steady_band_then_sends_one_frame(family, quick_steady):
    bike = FakeBike()  # starts lying on its side
    signals = []

    async def scenario():
        async def lift():
            await asyncio.sleep(0.3)
            bike.roll = 120.0  # passing through, not yet in the band
            await asyncio.sleep(0.1)
            bike.roll = 88.0

        lifter = asyncio.create_task(lift())
        session = await run_session(
            "x",
            family,
            ["steer_left"],
            upright=True,
            wait_upright=3.0,
            hold=0.2,
            settle=0.1,
            signal=signals.append,
            client_factory=lambda _a: bike,
        )
        await lifter
        return session

    session = run(scenario())
    assert session["refused"] is None and session["trip"] is None
    assert bike.payloads == [LEFT, STOP]
    assert signals == ["waiting", "armed", "stopped"]


def test_upright_gives_up_without_sending(family, quick_steady):
    bike = FakeBike()
    session = run(
        run_session(
            "x",
            family,
            ["steer_left"],
            upright=True,
            wait_upright=0.4,
            client_factory=lambda _a: bike,
        )
    )
    assert "did not stay" in session["refused"]
    assert bike.writes == []


def test_laying_it_down_stops_the_movement_at_once(family, quick_steady):
    bike = FakeBike(
        roll=88.0, on_write=lambda b, d: setattr(b, "roll", -17.7) if d == LEFT else None
    )
    session = run(
        run_session(
            "x",
            family,
            ["steer_left"],
            upright=True,
            from_side=False,
            hold=1.0,
            settle=0.1,
            client_factory=lambda _a: bike,
        )
    )
    assert session["trip"] is None
    assert bike.payloads == [LEFT, STOP]
    assert bike.writes[1][0] - bike.writes[0][0] < 0.3


def test_cli_upright_allows_one_action_only(tmp_path):
    from stm32bc.cli import main

    assert main(["send", "x", "--family", "bluev6", "--action", "stop", "stop", "--upright"]) == 1


def test_free_standing_bike_cannot_arm_an_upright_send(family, quick_steady):
    bike = FakeBike(roll=88.0)  # balancing on its own, never seen lying down
    session = run(
        run_session(
            "x",
            family,
            ["steer_left"],
            upright=True,
            wait_upright=0.5,
            client_factory=lambda _a: bike,
        )
    )
    assert "never seen lying down" in session["refused"]
    assert bike.writes == []


@pytest.mark.parametrize(
    "text",
    # Shared vectors, plus a tag letter other than "s" (the firmware ignores the tag; the app
    # only ever sends "s:").
    [v["text"] for v in FRAMES["valid"]] + ["f:-0.50t:-2.00"],
)
def test_firmware_drive_frames_within_caps_are_allowed(text):
    assert forbidden_reason(text.encode()) is None


@pytest.mark.parametrize(
    "text",
    [v["text"] for v in FRAMES["forbidden"] if "text" in v],
    ids=[v["why"] for v in FRAMES["forbidden"] if "text" in v],
)
def test_other_colon_or_minus_frames_stay_forbidden(text):
    assert forbidden_reason(text.encode()) is not None
