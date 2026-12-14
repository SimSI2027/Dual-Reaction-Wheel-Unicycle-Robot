"""Keyboard controller safety, against the fake BLE bike."""

import asyncio
from pathlib import Path

import pytest
from fakes import FakeBike

from stm32bc.drive import ACTION_FOR, action_for, run_drive
from stm32bc.transmit import MAX_DRIVE, MAX_STEER, forbidden_reason, load_whitelist

FAMILY = load_whitelist(Path(__file__).parents[2] / "protocol" / "candidates.yaml")["firmware"]
STOP = FAMILY.stop.data
FORWARD = FAMILY.frames["forward_slow"].data


class Keys:
    """What the keyboard reports: a set of held keys, or None for no report at all."""

    def __init__(self):
        self.held: set | None = set()

    def __call__(self):
        return self.held


def drive(bike, script, **options):
    """Run the controller while ``script(keys)`` presses keys, then press Esc."""
    keys = Keys()

    async def scenario():
        task = asyncio.create_task(
            run_drive("x", FAMILY, keys, client_factory=lambda _a: bike, **options)
        )
        await asyncio.sleep(0.2)
        await script(keys)
        keys.held = {"esc"}
        return await asyncio.wait_for(task, 3.0)

    return asyncio.run(scenario())


def hold(*names, seconds=0.5):
    async def script(keys):
        keys.held = set(names)
        await asyncio.sleep(seconds)

    return script


def test_every_key_combination_is_a_whitelisted_frame_within_the_caps():
    for (speed, turn), action in ACTION_FOR.items():
        data = FAMILY.frames[action].data
        assert forbidden_reason(data) is None
        _f, middle, steering = data.decode().split(":")
        v, s = float(middle[:-1]), float(steering)
        assert abs(v) <= MAX_DRIVE and abs(s) <= MAX_STEER
        assert (v > 0) - (v < 0) == speed and (s > 0) - (s < 0) == turn


@pytest.mark.parametrize(
    ("keys", "action"),
    [
        (set(), "stop"),
        ({"up"}, "forward_slow"),
        ({"down"}, "back_slow"),
        ({"left"}, "steer_left"),
        ({"right"}, "steer_right"),
        ({"up", "left"}, "forward_left"),
        ({"down", "right"}, "back_right"),
        ({"up", "down"}, "stop"),
        ({"up", "space"}, "stop"),
    ],
)
def test_key_mapping(keys, action):
    assert action_for(keys) == action


def test_held_key_is_resent_and_release_stops():
    bike = FakeBike()

    async def script(keys):
        await hold("up", seconds=0.7)(keys)
        keys.held = set()
        await asyncio.sleep(0.5)

    session = drive(bike, script)
    assert session["reason"] == "quit" and session["stop_confirmed"]
    moves = [t for t, _c, data, _r in bike.writes if data == FORWARD]
    assert 3 <= len(moves) <= 5  # sent at once, then every 200 ms
    last_move = max(i for i, data in enumerate(bike.payloads) if data == FORWARD)
    assert set(bike.payloads[last_move + 1 :]) == {STOP}
    times = [t for t, *_ in bike.writes]
    assert min(b - a for a, b in zip(times, times[1:], strict=False)) >= 0.045
    assert set(bike.payloads) == {STOP, FORWARD}


def test_no_input_for_300_ms_stops():
    bike = FakeBike()
    marks = {}

    async def script(keys):
        await hold("up", seconds=0.3)(keys)
        keys.held = None  # the key reports stop arriving while Up was down
        marks["silent"] = asyncio.get_running_loop().time()
        await asyncio.sleep(0.8)

    drive(bike, script)
    stops = [t for t, _c, data, _r in bike.writes if data == STOP and t > marks["silent"]]
    assert stops[0] - marks["silent"] < 0.45
    assert not [1 for t, _c, data, _r in bike.writes if data == FORWARD and t > stops[0]]


def test_space_stops_until_all_keys_are_released():
    bike = FakeBike()
    marks = {}

    async def script(keys):
        await hold("up", seconds=0.3)(keys)
        marks["space"] = asyncio.get_running_loop().time()
        await hold("up", "space", seconds=0.2)(keys)
        await hold("up", seconds=0.4)(keys)  # still held after Space: stays stopped

    drive(bike, script)
    after = [data for t, _c, data, _r in bike.writes if t > marks["space"] + 0.03]
    assert after and set(after) == {STOP}


@pytest.mark.parametrize(
    ("bike_options", "drive_options"),
    [({}, {"floor": True}), ({"battery": "3.600"}, {})],
    ids=["on-side-with-floor", "low-battery"],
)
def test_wrong_posture_or_low_battery_never_moves(bike_options, drive_options):
    bike = FakeBike(**bike_options)
    drive(bike, hold("up"), **drive_options)
    assert set(bike.payloads) == {STOP}


def test_standing_bike_without_floor_is_told_to_lie_down():
    bike = FakeBike(roll=88.0, wheel=12)
    session = asyncio.run(run_drive("x", FAMILY, Keys(), client_factory=lambda _a: bike))
    assert "Lay it flat on its side" in session["reason"]
    assert bike.payloads == [STOP]


def test_floor_mode_stops_when_the_bike_tips_over():
    bike = FakeBike(roll=88.0)

    async def script(keys):
        await hold("up", seconds=0.3)(keys)
        bike.roll = 40.0
        await asyncio.sleep(0.4)

    drive(bike, script, floor=True)
    assert FORWARD in bike.payloads and bike.payloads[-1] == STOP
    assert bike.payloads[-3:] == [STOP] * 3


def test_ble_error_sends_stop_and_ends():
    failed = []

    def on_write(_bike, data):
        if data == FORWARD and not failed:
            failed.append(data)
            raise OSError("link error")

    bike = FakeBike(on_write=on_write)
    session = drive(bike, hold("up"))
    assert "Bluetooth error" in session["reason"] and session["stop_confirmed"]
    assert bike.payloads[bike.payloads.index(FORWARD) + 1 :] == [STOP]


def test_dead_link_reports_that_stop_was_not_confirmed():
    dead = []

    def on_write(_bike, data):
        if data == FORWARD or dead:
            dead.append(data)
            raise OSError("link lost")

    bike = FakeBike(on_write=on_write)
    session = drive(bike, hold("up"))
    assert session["stop_confirmed"] is False
    assert dead.count(STOP) == 3  # kept trying


@pytest.mark.parametrize(
    ("fault", "reason"),
    [
        (lambda bike: setattr(bike, "streaming", False), "telemetry stopped"),
        (lambda bike: bike.tags.update(bpx="380.0"), "PID value changed"),
    ],
    ids=["telemetry-lost", "pid-changed"],
)
def test_fault_while_moving_sends_stop_and_ends(fault, reason):
    bike = FakeBike()

    async def script(keys):
        await hold("up", seconds=0.3)(keys)
        fault(bike)
        await asyncio.sleep(0.6)

    session = drive(bike, script)
    assert reason in session["reason"]
    assert bike.payloads[-1] == STOP and bike.connected is False


def test_ctrl_c_sends_stop_before_disconnecting():
    bike = FakeBike()
    keys = Keys()

    async def scenario():
        task = asyncio.create_task(run_drive("x", FAMILY, keys, client_factory=lambda _a: bike))
        await asyncio.sleep(0.2)
        keys.held = {"up"}
        await asyncio.sleep(0.2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(scenario())
    # FakeBike refuses writes after disconnect, so a final STOP was sent while connected.
    assert FORWARD in bike.payloads and bike.payloads[-1] == STOP
    assert bike.connected is False
