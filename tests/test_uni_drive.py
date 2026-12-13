"""``uni drive`` against fakes: what it may send, and everything that must end a run."""

import asyncio
import time
from pathlib import Path

import pytest
import yaml
from fakes import FakeUnicycle, FakeUniPort
from vectors import VECTORS

from stm32bc import cli, uni_drive
from stm32bc.uni_drive import MOVE_FOR, RUN_LIMITS, UniDriver, move_for, run_uni_drive
from stm32bc.uni_transmit import (
    APPROVED,
    SUPERVISED,
    BleLink,
    Refused,
    SppPort,
    UniSender,
    load_frames,
)

PROFILE = Path(__file__).parents[1] / "protocol" / "devices" / "unicycle.yaml"
STOP, NEUTRAL = APPROVED["stop"].data, APPROVED["neutral"].data
START, FORWARD = SUPERVISED["start"].data, SUPERVISED["forward"].data
PORTS = [{"device": "COM6", "kind": "bluetooth-outgoing"}]


class Robot(FakeUnicycle):
    """Near balance, charged. Key 1 turns the flywheels, key 2 stops them."""

    def __init__(self, **options):
        super().__init__(on_write=self._obey, **options)
        self.angles = [3.2, 1.3]
        self.obeys_stop = True

    def _obey(self, _robot, data):
        if bytes(data) == START:
            self.wheels = [4, -4, 0]
        elif bytes(data) == STOP and self.obeys_stop:
            self.wheels = [0, 0, 0]


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(uni_drive, "START_HOLD", 0.1)
    monkeypatch.setattr(uni_drive, "SETTLE_BEFORE_MOVE", 0.1)
    monkeypatch.setattr(uni_drive, "STOP_WATCH", 0.3)
    monkeypatch.setattr(uni_drive, "TURN_MAX_HOLD", 9.0)


class Keys:
    def __init__(self):
        self.held: set | None = set()

    def __call__(self):
        return self.held


def drive(robot, script=None, *, supervised=True, address="AA", **options):
    """Run the controller while ``script(keys)`` presses keys, then press Esc."""
    keys = Keys()
    if address == "AA":
        options["client_factory"] = lambda _a: robot

    async def scenario():
        task = asyncio.create_task(run_uni_drive(address, keys, supervised=supervised, **options))
        await asyncio.sleep(0.3)
        if script:
            await script(keys)
        if not task.done():
            keys.held = {"esc"}
        return await asyncio.wait_for(task, 5.0)

    return asyncio.run(scenario())


def press(*steps):
    """Steps of (keys, seconds)."""

    async def script(keys):
        for held, seconds in steps:
            keys.held = held
            await asyncio.sleep(seconds)

    return script


RUN = (({"enter"}, 0.1), (set(), 0.4))


# ---- the frames ----


def test_the_supervised_table_matches_the_profile_and_the_app():
    shared = {v["name"]: v for v in VECTORS["unicycle"]["frames"]["supervised"]}
    listed = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))["supervised"]
    for table in ({n: v["hex"] for n, v in shared.items()}, listed):
        assert {n: bytes.fromhex(h) for n, h in table.items()} == {
            n: f.data for n, f in SUPERVISED.items()
        }
    for (forward, turn), name in MOVE_FOR.items():
        assert (shared[name]["drive"], shared[name]["turn"]) == (forward, turn)
    forbidden = {bytes.fromhex(v["hex"]) for v in VECTORS["unicycle"]["frames"]["forbidden"]}
    assert not forbidden & {f.data for f in SUPERVISED.values()}


def test_the_limits_match_the_app():
    limits = VECTORS["unicycle"]["limits"]
    source = {  # read from the file: the fixture shortens some of them here
        line.split(" = ")[0]: line.split(" = ")[1].split("#")[0].strip()
        for line in Path(uni_drive.__file__).read_text(encoding="utf-8").splitlines()
        if " = " in line and line[0].isupper()
    }
    for name, key in {
        "START_TOLERANCE": "start_tolerance",
        "START_HOLD": "start_hold_s",
        "START_STEP": "start_step",
        "STOP_LEAN": "stop_lean",
        "CUTOFF_LEAN": "cutoff_lean",
        "STOP_WHEEL": "stop_wheel",
        "TURN_STOP_WHEEL": "turn_stop_wheel",
        "TURN_RELEASE_WHEEL": "turn_release_wheel",
        "TURN_MAX_HOLD": "turn_max_hold_s",
        "RESTART_WHEEL": "restart_wheel",
        "STILL_WHEEL": "still_wheel",
        "ARM_BATTERY": "arm_battery",
        "RUN_BATTERY": "run_battery",
        "SETTLE_BEFORE_MOVE": "settle_before_move_s",
    }.items():
        assert float(source[name]) == limits[key], name
    assert list(RUN_LIMITS) == limits["run_limits_s"]


def test_opposite_arrows_cancel():
    assert move_for({"up", "down"}) is None
    assert move_for({"up", "down", "left"}) == "spin_left"
    assert move_for({"down", "right"}) == "back_right"
    assert move_for(set()) is None


def test_uni_send_still_refuses_the_supervised_frames():
    async def scenario():
        robot = Robot()
        sender = UniSender(BleLink(robot), {**load_frames(PROFILE), **SUPERVISED})
        await sender.start()
        for action in SUPERVISED:
            with pytest.raises(Refused, match="not an approved frame"):
                await sender.send(action, settle=0.01)
        await sender.close()
        return robot.payloads

    assert asyncio.run(scenario()) == []


# ---- without --supervised ----


def test_unsupervised_sends_only_the_stop_sequence():
    robot = Robot()
    script = press(*RUN, ({"up"}, 0.3), (set(), 0.1), ({"space"}, 0.6), (set(), 0.1))
    session = drive(robot, script, supervised=False)
    assert robot.payloads == [STOP, NEUTRAL]
    assert not session["started"] and not session["fault"]


def test_unsupervised_frames_are_refused_in_the_driver_too():
    async def scenario():
        robot = Robot()
        driver = UniDriver(BleLink(robot))
        await driver.start()
        for action in ("start", "forward", "neutral"):
            with pytest.raises(Refused):
                await driver.run(action, "test")
        await driver.close()
        return robot.payloads

    assert asyncio.run(scenario()) == []


# ---- a run ----


def test_nothing_is_sent_until_a_key_asks_for_it():
    robot = Robot()
    session = drive(robot, press((set(), 0.5)))
    assert robot.payloads == [] and session["stop_confirmed"] is None


def test_a_run_starts_moves_and_balances_on_release():
    robot = Robot()
    session = drive(robot, press(*RUN, ({"up"}, 0.5), (set(), 0.8)))
    assert robot.payloads[0] == START
    assert robot.payloads[1] == NEUTRAL  # let go: balance
    assert robot.payloads.count(START) == 1 and FORWARD in robot.payloads
    last = len(robot.payloads) - 1 - robot.payloads[::-1].index(FORWARD)
    tail = robot.payloads[last + 1 :]
    assert len(tail) > 4 and tail[-2:] == [STOP, NEUTRAL]
    assert set(tail[:-2]) == {NEUTRAL}  # let go: it keeps balancing until the stop
    assert session["reason"] == "stopped by key" and not session["fault"]
    assert session["stop_confirmed"] and session["stopped"]


def test_released_follows_the_start_and_is_repeated_every_200_ms():
    robot = Robot()
    drive(robot, press(*RUN, (set(), 2.0)))
    assert [data for *_rest, data, _r in robot.writes][:2] == [START, NEUTRAL]
    times = [t for t, _char, data, _r in robot.writes if data in (START, NEUTRAL)][:-1]
    assert len(times) > 9
    gaps = [b - a for a, b in zip(times, times[1:], strict=False)]
    assert all(0.19 < gap < 0.35 for gap in gaps), gaps


@pytest.mark.parametrize(
    ("keys", "reason", "fault"),
    [({"space"}, "stopped by key", False), (None, "no key report", True)],
)
def test_space_and_lost_focus_end_the_run(keys, reason, fault):
    robot = Robot()
    session = drive(robot, press(*RUN, (keys, 0.9)))
    assert robot.payloads[-2:] == [STOP, NEUTRAL]
    assert session["reason"].startswith(reason) and session["fault"] is fault


def test_the_time_limit_ends_the_run(monkeypatch):
    monkeypatch.setattr(uni_drive, "RUN_LIMITS", (1,))
    session = drive(Robot(), press(*RUN, (set(), 1.5)), limit=1)
    assert session["reason"] == "time limit (1 s)" and 0.9 < session["ran_s"] < 1.4


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda r: setattr(r, "angles", [12.0, 1.0]), "it leans"),
        (lambda r: setattr(r, "wheels", [10, -70, 0]), "a flywheel reads 70"),
        (lambda r: setattr(r, "gains", [40, 8, 3, 1550, 3]), "gains changed"),
        (lambda r: setattr(r, "streaming", False), "telemetry stopped"),
    ],
)
def test_faults_end_the_run_with_a_stop(change, reason):
    robot = Robot()

    async def script(keys):
        await press(*RUN)(keys)
        change(robot)
        await asyncio.sleep(1.4)

    session = drive(robot, script)
    assert robot.payloads[-2:] == [STOP, NEUTRAL]
    assert session["fault"] and session["reason"].startswith(reason)


def test_a_robot_that_ignores_the_stop_is_reported():
    robot = Robot()
    robot.obeys_stop = False
    session = drive(robot, press(*RUN, ({"space"}, 1.2)))
    assert session["stop_confirmed"] and not session["stopped"]


def test_a_dead_link_never_reports_a_confirmed_stop():
    robot = Robot()

    def fail(_robot, data):
        if bytes(data) != START:
            raise OSError("link gone")

    robot.on_write = fail
    session = drive(robot, press(*RUN, (set(), 2.5)))
    assert session["started"] and session["fault"]
    assert session["stop_confirmed"] is False


def test_ctrl_c_sends_the_stop_first():
    robot = Robot()
    keys = Keys()

    async def scenario():
        task = asyncio.create_task(
            run_uni_drive("AA", keys, supervised=True, client_factory=lambda _a: robot)
        )
        await asyncio.sleep(0.3)
        await press(*RUN)(keys)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(scenario())
    assert robot.payloads[-2:] == [STOP, NEUTRAL]


# ---- the start gate ----


@pytest.mark.parametrize(
    "change",
    [
        lambda r: setattr(r, "angles", [1.7, -99.0]),
        lambda r: setattr(r, "angles", [4.2, 1.0]),
        lambda r: setattr(r, "wheels", [5, 0, 0]),
        lambda r: setattr(r, "wheels", [0, 0, -5]),
    ],
)
def test_no_start_unless_it_is_held_still_near_balance(change):
    robot = Robot()
    change(robot)
    session = drive(robot, press(*RUN))
    assert robot.payloads == [] and not session["started"]


def test_no_start_on_a_low_battery(monkeypatch):
    monkeypatch.setattr(uni_drive, "ARM_BATTERY", 24.7)  # the fake reads 24.60
    robot = Robot()
    drive(robot, press(*RUN))
    assert robot.payloads == []


def test_enter_held_from_the_command_line_does_not_start():
    robot = Robot()

    async def scenario():
        keys = Keys()
        keys.held = {"enter"}  # still down from typing the command
        task = asyncio.create_task(
            run_uni_drive("AA", keys, supervised=True, client_factory=lambda _a: robot)
        )
        await asyncio.sleep(0.7)
        keys.held = {"esc"}
        return await asyncio.wait_for(task, 3.0)

    asyncio.run(scenario())
    assert robot.payloads == []


@pytest.mark.parametrize(
    ("keys", "wheels", "ends"),
    [
        ({"left"}, [-20, -31, 0], True),
        ({"left"}, [31, 40, 0], False),
        ({"right"}, [31, 5, 0], True),
        ({"right"}, [-40, -31, 0], False),
        ({"down", "left"}, [31, 5, 0], True),
        ({"up"}, [-31, 31, 0], False),
    ],
)
def test_a_turn_is_let_go_of_once_a_flywheel_is_fast_enough(keys, wheels, ends):
    robot = Robot()

    async def script(held):
        await press(*RUN, (keys, 0.5))(held)
        robot.wheels = wheels
        await asyncio.sleep(0.6)
        robot.wheels = [4, -4, 0]  # slow again, but the key is still down
        before = len(robot.writes)
        await asyncio.sleep(0.6)
        later = {bytes(data) for _time, _char, data, _response in robot.writes[before:]}
        assert (later == {NEUTRAL}) == ends

    session = drive(robot, script)
    assert session["reason"] == "stopped by key"


def test_no_turn_is_held_longer_than_the_limit(monkeypatch):
    monkeypatch.setattr(uni_drive, "TURN_MAX_HOLD", 0.3)
    robot = Robot()
    drive(robot, press(*RUN, ({"left"}, 1.5), (set(), 0.3)))
    sent = [bytes(data) for _time, _char, data, _response in robot.writes]
    spin = SUPERVISED["spin_left"].data
    assert 1 <= sent.count(spin) <= 2
    assert set(sent[len(sent) - sent[::-1].index(spin) :]) == {NEUTRAL, STOP}


def test_only_the_offered_run_limits():
    with pytest.raises(ValueError, match="run limit"):
        asyncio.run(run_uni_drive("AA", Keys(), supervised=True, limit=60))


# ---- classic SPP ----


def test_a_run_over_the_com_port():
    port = FakeUniPort()
    port.angles = [3.2, 1.3]

    def factory(name, baud):
        return SppPort(name, baud, serial_factory=lambda: port)

    script = press(*RUN, ({"right"}, 0.6), (set(), 1.0))
    session = drive(port, script, address="COM6", port_factory=factory, ports=PORTS)
    assert port.writes[0] == START and SUPERVISED["spin_right"].data in port.writes
    assert port.writes[-2:] == [STOP, NEUTRAL] and session["stop_confirmed"]
    assert set(port.writes) <= {f.data for f in (*APPROVED.values(), *SUPERVISED.values())}


def test_ctrl_c_in_the_middle_of_a_frame_never_cuts_it():
    """A cut or mixed frame can lock the robot's parser until it is switched off."""
    port = FakeUniPort()
    port.open()
    spp = SppPort("COM6", 9600, serial_factory=lambda: port)

    async def scenario():
        first = asyncio.create_task(asyncio.to_thread(spp.transmit, SUPERVISED["forward"]))
        await asyncio.sleep(0.03)
        first.cancel()
        await asyncio.to_thread(spp.transmit, APPROVED["stop"])

    asyncio.run(scenario())
    time.sleep(0.05)
    assert port.writes == [FORWARD, STOP]


# ---- the command ----


def test_the_command_needs_the_typed_confirmation(monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(PROFILE.parents[2])
    monkeypatch.setattr(cli, "run_uni_drive", lambda *a, **k: pytest.fail("must not connect"))
    for answer in ("", "yes", "supervised"):
        monkeypatch.setattr("builtins.input", lambda _prompt, answer=answer: answer)
        assert not cli._confirm_supervised(lambda _p, answer=answer: answer)
    assert cli._confirm_supervised(lambda _p: "SUPERVISED")

    def nobody(_prompt):
        raise EOFError

    assert not cli._confirm_supervised(nobody)
    monkeypatch.setattr(cli, "_confirm_supervised", lambda: False)
    command = ["uni", "drive", "AA", "--supervised", "--out", str(tmp_path)]
    assert cli.main(command) == 2
    assert "Nothing was sent" in capsys.readouterr().out


def test_the_command_reports_a_run(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(cli, "_confirm_supervised", lambda: True)
    monkeypatch.setattr(cli, "_forget_typed_keys", lambda: None)
    monkeypatch.setattr(cli, "windows_key_reader", lambda *a, **k: None)
    seen = {}

    async def fake_run(address, _keys, **options):
        seen.update(options, address=address)
        return {
            "reason": "time limit (3 s)",
            "fault": False,
            "started": True,
            "sent": 9,
            "ran_s": 3.0,
            "stop_confirmed": True,
            "stopped": False,
        }

    monkeypatch.setattr(cli, "run_uni_drive", fake_run)
    command = ["uni", "drive", "COM6", "--supervised", "--out", str(tmp_path)]
    assert cli.main(command) == 3
    assert seen["supervised"] is True and seen["limit"] == 3
    assert "MAY STILL BE RUNNING" in capsys.readouterr().out
