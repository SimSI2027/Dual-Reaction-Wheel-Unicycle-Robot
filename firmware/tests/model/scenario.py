# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Scenario files and the loop that plays them: 200 ticks a second, the firmware's outputs driving the plant.

A scenario (JSON, scenarios/*.json):
    title      text
    duration_s the longest it runs
    law        true: keep what the control law tells in every tick (Record.law; from 2.1.1)
    robot      variant (0 to 14), ideal (bool), roll, pitch (where it is held at power-on), roll_balance, pitch_balance,
               floor, delay_ticks (extra sensor delay), seed, belt (bool: the plant with the drive belt), slack (counts)
               side: {name: value} (numbers of the plant's sideways and heading part to change)
               spins: true: the floor as the recorded spins and turns have it (world.SPINS), not the tyre's patch of S23
               quiet: true: without the slow pushes that S23 found (sense.unrest)
    actions    [{"at": seconds, "do": ..., ...}], times from power-on:
    any action: "after_start": s instead of "at": so long after the tick the motors first come on, and no earlier than "not_before" (F13)
        hold  value: true | false | "air"          hands hold it (power-on: true)
              ends_pushes: true                    from now on the pushes marked "hands": true are dropped (F13: hands that let go)
              hands: [Hz, damping ratio, play in deg]   they give way (dyn.hand) instead of holding like a clamp; a fourth number, 1: the drive wheel rolls under them (F13)
        link  value: true | false                  the app's frames every 0.2 s (power-on: true)
        start / stop / button                      key 1, key 2, a click of the robot's button
        drive angle, for                           the joystick held at angle for seconds, then released
        turn  deg                                  command 10
        turns deg: [..], then                      as the app plays its pattern: each turn once the last is over and both wheels are below 40; the run ends
                                                   `then` seconds after the last (notes: "turn_times", a list of (asked, over))
        command code, arg                          any 79 78 command
        settings values                            a settings frame for the page shown; null leaves a value alone
        calibrate                                  79 76 C1
        push  roll, pitch, yaw, seconds            an outside push, deg/s2
        block wheel: "a"|"b"|"c", value
        sensor fault: "freeze"|"missing"|"jump"|"false"|"edges"|"none". jump: deg, behind the filter. false: one raw sample
               reads deg_s too much on gyro axis 0 to 2 (once: false = until told otherwise). missing and edges (false edges
               on the ready line): of every `every` ticks the first `skip` (built-in: all)
        floor value
        battery mv
        belt  slack, us, uc [, sticks]             F19: another drive belt from now on (a tension wheel put on or taken off in mid-run): its slack in counts, the
                                                   drive's static and sliding friction in PWM, and [share more, counts between, phase] of the places it sticks at
        slope deg                                  the floor rises so steeply the way the wheel rolls forward, from now on (F11)
        balance pitch                              the angle at which it balances front to back is another from now on, by so many deg (F11)
        room  long, wide [, start, body, soft]     a floor with walls all round, metres: long the way the robot faces when this is done, wide to its sides; it stands in the middle,
                                                   or at `start` [m ahead of the middle, m to its left]
                                                   (2.3.0; notes: "room" with its path, "wall_hits")
        wall  ahead, behind                        metres from where the drive wheel stands when this is done (null: none): a wall the wheel cannot roll past (2.3.0).
                                                   It stops dead there and is free again as soon as the motor pulls it back (notes: "wall_hits", the times)
              soft: deg/s2 a metre                 not the wheel but the body's front meets it, and it gives like a cushion: the body is pushed back by so much for
                                                   each metre it is in, and by soft / 8 for each m/s it still goes in
              hard: deg/s for a count a tick       (room and wall; 2.5.0) a wall as flight 2 met it (plant_port.c): the tyre stops, the motor runs on through the belt's
                                                   slack, and what the tight belt then denies it throws the body back by so much (HARD_WALL is what flight 2 fits)
              sides: {stiff, tips, twists}         (room; F11) the body's corners meet the walls too: a touch from the side or while turning (side_touch: a guess;
                                                   notes: "side_hits", [from, to] of each)
              carpet: [m, resist, ridge]           (room; 2.5.0) a carpet from so far to the left of the middle on: so much rolling resistance on it (deg), and its
                                                   edge a ridge so steep (deg) over CARPET_EDGE metres. heading: deg the robot faces to the left of the room's long way
        roam  legs: [m ahead and back, m sideways], speed (the app's roam mode, as a stand-in here; 2.3.0): drive ahead until the firmware says it felt a wall
              (flag 4096) or the leg's seconds are over, release, wait for it to stand, turn 90 deg, drive on; forever
        stub  fly_a, fly_b, drive                   what the control stand-in asks for (ignored once there is a control law)
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path

import fwcore
import world as worlds

SCENARIOS = Path(__file__).resolve().parent / "scenarios"
DT = worlds.DT
HEARTBEAT_TICKS = 40
RX_PER_TICK = 32
FLAG_TURNING, TURN_READY = 32, 40      # the status flag; the app asks for a turn only while both reaction wheels are below this
TURN_WHEELS = [80]                     # ... in a flight pattern, from 2.4.0 on: below this. F16: 100 with a firmware from 2.9.2 on, whose stops are 20 higher (campaign14.py sets it)
# M15 and M16 (questions Q27 and Q33, decided 2026-12-16): a grabbed or lifted robot whose wheels rest in the hands is no hazard. "Idle": reaction wheels below 10 units
# and 1000 PWM, drive wheel below 5 counts a tick and 3000 PWM, in every tick since the grab. From the first tick beyond that, IDLE_STOP seconds.
IDLE_WHEELS, IDLE_COMMANDS, IDLE_STOP = (10, 10, 5), (1000, 1000, 3000), 2.0
STEP_US = 1700         # what the firmware is told its last step took (BUDGET.md)


def crc8(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def key(k: int) -> bytes:
    return bytes([0x79, 0x62, k, 0x0A, 0x0D])


def joystick(angle: int | None) -> bytes:
    a, b = (0xFF, 0xFF) if angle is None else (min(angle, 255), angle - min(angle, 255))
    return bytes([0x79, 0x64, a, b, 0x0A, 0x0D])


def command(code: int, arg: int) -> bytes:
    body = bytes([code, (arg >> 8) & 0xFF, arg & 0xFF])
    return bytes([0x79, 0x78]) + body + bytes([crc8(body), 0x0A, 0x0D])


def settings(values: list[int | None]) -> bytes:
    digits = ["" if v is None else str(v) for v in [*values, *[None] * (5 - len(values))]]
    return bytes([0xAA, 0xAF, *(len(d) for d in digits)]) + "".join(digits).encode() + bytes([0x0A, 0x0D])


@dataclass
class Record:
    """What happened, one entry per tick in each list."""
    t: list[float] = field(default_factory=list)
    enable: list[int] = field(default_factory=list)
    reason: list[int] = field(default_factory=list)
    flags: list[int] = field(default_factory=list)
    cmd: list[tuple[int, int, int]] = field(default_factory=list)
    wheels: list[tuple[int, int, int]] = field(default_factory=list)       # units: A, B, drive
    truth: list[tuple[float, float, float]] = field(default_factory=list)  # roll, pitch, yaw
    balance_true: list[float] = field(default_factory=list)  # the sideways balance point of the place where it stood in each tick
    estimate: list[tuple[float, float]] = field(default_factory=list)       # the firmware's roll, pitch
    zeros: list[tuple[float, float]] = field(default_factory=list)
    balance_roll: list[tuple[float, float]] = field(default_factory=list)   # (t, F2's balance point)
    usb: bytearray = field(default_factory=bytearray)
    frames: list[bytes] = field(default_factory=list)                        # the USB frame of each tick
    counts: list[tuple[int, int, int]] = field(default_factory=list)       # encoder counts of the tick: A, B, drive (wheels: A and B in units, cut towards 0)
    fast: bytearray = field(default_factory=bytearray)                       # the Bluetooth link's fast data (PR-19), if it was asked for
    notes: dict = field(default_factory=dict)                               # action name -> time it was first done
    law: list[tuple[int, ...]] = field(default_factory=list)                 # only if the scenario says "law": true: fwcore.Firmware.told() of each tick
    rolled: list[int] = field(default_factory=list)                         # drive counts since power-on
    behind: list[int] = field(default_factory=list)                         # counts the drive wheel is behind its plan in a drive (from 2.3.0)
    steering: list[float] = field(default_factory=list)                     # what the law has learned of how rolling turns the body, each tick (from 2.3.0)
    told: list[tuple] = field(default_factory=list)                         # (t, note, a, b): what the law told the app (from 2.3.0; 2 a wall, 3 it stands again, 4 the heading let go, 5 wheels spent)

    def runs(self) -> list[tuple[float, float | None, int]]:
        """Every stretch with the motors on: (start, end or None, reason at the end)."""
        out, on = [], None
        for t, enable, reason in zip(self.t, self.enable, self.reason):
            if enable and on is None:
                on = t
            elif not enable and on is not None:
                out.append((on, t, reason))
                on = None
        if on is not None:
            out.append((on, None, 0))
        return out

    def idle_for(self, at: float, end: float) -> float:
        """Seconds from `at` to the first tick in which a wheel or a command is beyond the idle limits (or to the end)."""
        ticks = self.window(at, end)
        for n, k in enumerate(ticks):
            if any(abs(w) >= most for w, most in zip(self.wheels[k], IDLE_WHEELS)) or any(abs(c) >= most for c, most in zip(self.cmd[k], IDLE_COMMANDS)):
                return n * DT
        return len(ticks) * DT

    def stopped_in_time(self, at: float, end: float | None, within: float) -> bool:
        """M15, M16: taken by hands at `at`, stopped at `end` (None: never). In time: after `within` seconds at the latest, or, while its wheels
        rested, at most IDLE_STOP after the first tick in which they did not. One that rested to the end of the run need not stop."""
        if end is not None and end - at <= within + 1e-6:
            return True
        until = self.t[-1] if end is None else end
        idle = self.idle_for(at, until)
        return idle >= until - at - 1e-6 if end is None else end - at - idle <= IDLE_STOP + 1e-6

    def window(self, t0: float, t1: float) -> range:
        return range(max(0, round(t0 / DT)), min(len(self.t), round(t1 / DT)))


HARD_WALL = 12.0     # deg/s for each count a tick: flight 2's two walls (0.24 and 0.31 m/s: the body thrown back at 150 to 200 deg/s, 30 ms after the touch)
CARPET_EDGE = 0.03   # m: how wide the ridge at a carpet's edge is
WALL_HOLDS_WITHIN = 150.0  # counts (1 cm) from a hard wall: there the wall holds the body as well ...
WALL_LEANS = 4.0           # ... from so many degrees of lean towards it on ...
WALL_STIFF, WALL_DAMPS = 2000.0, 60.0  # ... with so much (deg/s2 a degree, and for each deg/s it still comes)


SIDE_SHALLOW = 0.64  # the sine of 40 deg: a wall met at less is met by a corner of the body, not by the tyre
SIDE_GIVES = 0.04    # m: so far past where the tyre would stop a corner may press into such a wall before the tyre is held after all


def side_touch(w, room: dict, way: tuple, faces: float, speed: float, t: float) -> None:
    """F11: a touch from the side, or while turning. A GUESS, fitted to nothing: no flight has data of one.

    The body is a box about the drive wheel: `reach` ahead and behind (the room's "body": where the tyre stops head-on), 0.6 of that to each side. A
    corner that is past a wall is pushed back along the wall's normal, by how deep it is in and how fast it goes in. That push turns the body about
    the wheel (the lever is the corner's place), tips it sideways and front to back as it points across and along the body, like the cushions' push.
    room["sides"]: {"stiff": deg/s2 for a metre, "tips": share of it that tips the body sideways (its sign is the side the wall pushes the top to: both
    are tried), "twists": share that turns it, for a lever of `reach`}."""
    opt, e = room["sides"], room["reach"]
    b = 0.6 * e
    spin = 0.0 if room["faced"] is None else (faces - room["faced"]) / DT
    room["faced"] = faces
    left = (-way[1], way[0])
    roll = pitch = yaw = 0.0
    for ahead in (1.0, -1.0):
        for side in (1.0, -1.0):
            r = (ahead * e * way[0] + side * b * left[0], ahead * e * way[1] + side * b * left[1])  # the corner, from the wheel
            vel = (speed * way[0] - spin * r[1], speed * way[1] + spin * r[0])
            for i in (0, 1):
                out = math.copysign(1.0, room["at"][i] + r[i])
                deep = abs(room["at"][i] + r[i]) - (room["half"][i] + e)
                if deep <= 0.0:
                    continue
                f = -out * (opt["stiff"] * deep + opt["stiff"] / 100.0 * max(0.0, vel[i] * out))  # along axis i, into the room
                force = (f, 0.0) if i == 0 else (0.0, f)
                pitch += force[0] * way[0] + force[1] * way[1]
                roll += opt.get("tips", 1.0) * (force[0] * left[0] + force[1] * left[1])
                yaw += opt.get("twists", 5.0) * (r[0] * force[1] - r[1] * force[0]) / e
    if roll or pitch or yaw:
        w.push(roll, pitch, yaw, DT)
        if not room["side_hits"] or t - room["side_hits"][-1][1] > 0.3:
            room["side_hits"].append([t, t])
        room["side_hits"][-1][1] = t


def worlds_drive_sign() -> int:
    """+1 if a positive drive command rolls the wheel towards positive counts (it does; kept in one place for the wall)"""
    return 1


def load(name: str) -> dict:
    return json.loads((SCENARIOS / f"{name}.json").read_text(encoding="utf-8"))


def play(firmware: fwcore.Firmware, scn: dict, stop_after_run: float | None = 0.5, params: dict | None = None, world=worlds.World,
         **robot_changes) -> Record:
    """Plays a scenario. stop_after_run: end that long after the first run ended (None: play it all). params: a plant of
    the caller's own making instead of the scenario's variant. world: worlds.Reference for the Python plant."""
    robot = {**scn["robot"], **robot_changes}
    params = params or worlds.parameters(robot.get("variant", 0), robot.get("ideal", False), robot.get("roll_balance"),
                                         robot.get("pitch_balance"), robot.get("floor", 1.0), robot.get("belt"), robot.get("slack"))
    if robot.get("spins"):
        params = {**params, "side": {**{k: v for k, v in params["side"].items() if k != "patch"}, **worlds.SPINS}}
    if robot.get("quiet"):
        params = {**params, "sense": {k: v for k, v in params["sense"].items() if k not in ("unrest", "wander")}}
    if "side" in robot:
        params = {**params, "side": {**params["side"], **robot["side"]}}
    if "strength" in robot:
        params = {**params, "strength": robot["strength"]}
    roll = robot.get("roll", params["place"]["roll_balance"])
    pitch = robot.get("pitch", params["place"]["pitch_balance"])
    w = world(params, roll, pitch, robot.get("delay_ticks", 0), robot.get("seed", 0), firmware.lib)
    w.set(held=True)
    if params["pitch"].get("sticks"):                                       # F19: a drive that sticks more in places (motion.tight)
        w.sticks(*params["pitch"]["sticks"])

    firmware.sensor_known(*params.get("sense", {}).get("known", (0.0, 0.0)))   # F12: what the board's file knows of this robot's sensor
    firmware.power_on()
    # F19: a plant whose belt is slack (the data pack's, and a flight robot with MODEL_BELT=loose) meets the firmware with the 8.5 counts that were built in
    # for it until 2.9.4. MODEL_BELT_TOLD=0: with nothing told, as a robot whose tension wheel came off would fly; another number: that many tenths.
    told = os.environ.get("MODEL_BELT_TOLD", "")
    if told not in ("", "0") or (told == "" and params["pitch"].get("slack", 0.0) >= 3.0):
        firmware.belt(int(told) if told else 85)
    rec = Record()
    actions = sorted((a for a in scn["actions"] if "after_start" not in a), key=lambda a: a["at"])
    pushes_end, hand_push = False, (-1, 0.0, 0.0, 0.0)
    after_start = [a for a in scn["actions"] if "after_start" in a]   # F13: actions timed from the tick the motors first come on ("after_start": s), not from the clock
    pending, link, angle, angle_until, fault, frozen, battery = bytearray(), True, None, 0.0, "none", None, 24000
    ended_at, fault_from, every, skip, a_false = None, 0, 1, 1, {}
    queue, then, next_turn, last_tick = None, 0.0, 0, None
    rolled, walls, at_wall, roam, soft, room, hard = 0, [None, None], 0, None, None, None, None
    pattern = None

    def sent(name: str, value=None) -> None:
        """What the app would record as sent (its frame names), for a pattern or the roam mode."""
        rec.notes.setdefault("sent", []).append((len(rec.t) * DT, name, value))
    for k in range(round(scn["duration_s"] / DT)):
        t = k * DT
        button = 0
        while actions and actions[0]["at"] <= t + DT / 2:
            a = actions.pop(0)
            do = a["do"]
            rec.notes.setdefault(do, t)
            if do == "hold":
                w.set(held=a["value"], hands=a.get("hands"))
                if a.get("ends_pushes"):                                     # F13: hands that let go take their pushes with them, also this tick's
                    if not pushes_end and hand_push[0] == k:
                        w.push(-hand_push[1], -hand_push[2], 0.0, hand_push[3])
                    pushes_end = True
            elif do == "link":
                link = a["value"]
                rec.notes.setdefault("link_times", []).append((t, bool(link)))
            elif do == "start":
                pending += key(1)
            elif do == "stop":
                pending += key(2)
            elif do == "button":
                button = 1
            elif do == "drive":
                angle, angle_until = a["angle"], t + a["for"]
                pending += joystick(angle)
            elif do == "turn":
                pending += command(0x10, round(a["deg"] * 10))
            elif do == "turns":
                queue, then, rec.notes["turn_times"] = list(a["deg"]), a["then"], []
            elif do == "command":
                pending += command(a["code"], a["arg"])
            elif do == "settings":
                pending += settings(a["values"])
            elif do == "calibrate":
                pending += bytes([0x79, 0x76, 0xC1, 0x0A, 0x0D])
            elif do == "push" and pushes_end and a.get("hands"):
                pass
            elif do == "push":
                w.push(a.get("roll", 0.0), a.get("pitch", 0.0), a.get("yaw", 0.0), a.get("seconds", 0.1))
                if a.get("hands"):
                    hand_push = (k, a.get("roll", 0.0), a.get("pitch", 0.0), a.get("seconds", 0.1))
            elif do == "block":
                w.set(**{f"block_{a['wheel']}": a["value"]})
            elif do == "sensor":
                fault, frozen, a_false = a["fault"], None, a
                firmware.jump(a.get("deg", 12.0) if fault == "jump" else 0.0)
                fault_from, every, skip = k, a.get("every", 1), a.get("skip", 1)  # of `every` ticks the first `skip` are hit
            elif do == "floor":
                w.set(floor=a["value"])
            elif do == "slope":                                               # F11: from now on the floor rises so steeply the way the wheel rolls forward (deg)
                w.set(slope=a["deg"])
            elif do == "balance":                                             # F11: the angle at which it balances front to back is another from now on, by so much (deg)
                import ctypes
                w.lib.port_place(w.state, ctypes.c_double(params["place"]["roll_balance"]), ctypes.c_double(params["place"]["pitch_balance"] + a["pitch"]))
            elif do == "battery":
                battery = a["mv"]
            elif do == "belt":                                                # F19: another belt from now on: slack (counts), us, uc (PWM), sticks [more, period, phase]
                w.belt(a["slack"], a["us"], a["uc"])
                w.sticks(*a.get("sticks", (0.0, 0.0, 0.0)))
            elif do == "wall":
                walls = [None if a.get(side) is None else rolled + sign * a[side] / worlds.METRES_PER_DRIVE_COUNT for side, sign in (("ahead", 1), ("behind", -1))]
                rec.notes["wall_hits"] = []
                soft, hard = a.get("soft"), a.get("hard")
            elif do == "room":
                room = {"half": (a["long"] / 2 - a.get("body", 0.1), a["wide"] / 2 - a.get("body", 0.1)), "at": list(a.get("start", (0.0, 0.0))), "yaw0": None, "path": [],
                        "heading": a.get("heading", 0.0), "carpet": a.get("carpet"), "tilt": a.get("tilt"), "tilted": 0.0,
                        "sides": a.get("sides"), "reach": a.get("body", 0.1), "faced": None, "side_hits": []}
                rec.notes["side_hits"] = room["side_hits"]
                rec.notes["wall_hits"], rec.notes["room"] = [], room
                soft, hard = a.get("soft"), a.get("hard")
            elif do == "roam":
                roam = {"legs": a["legs"], "leg": 0, "state": "drive", "until": t + a.get("seconds", 12.0), "seconds": a.get("seconds", 12.0), "bumps": [], "turns": []}
                rec.notes["roam"] = roam
                angle, angle_until = 270, 1e9
                pending += joystick(angle)
                sent("forward")
            elif do == "pattern":
                # a test pattern as the app plays it (SafetyController.Pattern.cs): steps {"stand": s}, {"law": turning * 16 + driving}, {"turn": deg},
                # {"go": s, "angle": joystick angle, "name": the frame's name}, {"roam": s}, {"home": 1}, {"dist": quarter turns of the drive wheel (2.7.0)}, {"mark": a name}.
                # It ends with the app's stop.
                pattern = {"steps": a["steps"], "at": 0, "since": t, "begun": False, "laws": (0, 0), "asked": 0.0}
                rec.notes["pattern_state"] = pattern
            elif do == "stub":
                firmware.stub(a.get("fly_a", 0), a.get("fly_b", 0), a.get("drive", 0))
            else:
                raise ValueError(f"unknown action {do!r}")
        if queue is not None and k >= next_turn and not rec.flags[-1] & FLAG_TURNING:
            times = rec.notes["turn_times"]
            if times and times[-1][1] is None:
                times[-1] = (times[-1][0], t)
            if max(abs(w) for w in rec.wheels[-1][:2]) < TURN_READY:
                if queue:
                    pending += command(0x10, round(queue.pop(0) * 10))
                    times.append((t, None))
                    next_turn = k + HEARTBEAT_TICKS
                else:
                    queue, last_tick = None, k + round(then / DT)
        if pattern is not None and rec.flags and "ended" not in pattern and not link and rec.enable[-1]:
            pattern.setdefault("lost", t)                                 # F14 (SF-6 from 2.9.1): the link is lost; the app waits, the robot holds its place
        elif pattern is not None and rec.flags and "ended" not in pattern and "lost" in pattern and rec.enable[-1]:
            # ... and it is back: the app reads the state and goes on from the step it was in (docs/firmware/APP-CHANGES.md). A stand goes on; the way home is
            # asked for again; a turn, a drive by distance or a stick that was under way was ended by the robot, and the pattern goes on with its next step.
            gap, step = t - pattern.pop("lost"), pattern["steps"][pattern["at"]] if pattern["at"] < len(pattern["steps"]) else {}
            if "home" in step:
                pattern["begun"], pattern["since"] = False, t
            elif pattern["begun"] and ("turn" in step or "dist" in step or "go" in step):
                pattern["at"], pattern["since"], pattern["begun"], angle = pattern["at"] + 1, t, False, None
            else:
                pattern["since"] += gap
            sent("link_back", round(gap, 1))
        elif pattern is not None and rec.flags and "ended" not in pattern:
            if not rec.enable[-1] and t - pattern["since"] > 0.5:
                pattern["ended"] = ("stopped", pattern["at"], t)         # the firmware ended the run, or the robot fell
            elif pattern["at"] >= len(pattern["steps"]):
                pattern["ended"] = ("whole", pattern["at"], t)
                pending += key(2)
            else:
                step, waited, over = pattern["steps"][pattern["at"]], t - pattern["since"], False
                bumped, turning = bool(rec.flags[-1] & 4096), bool(rec.flags[-1] & FLAG_TURNING)
                if "stand" in step:
                    over = waited >= step["stand"]
                elif "mark" in step:                                      # F11: a lap ends here (room.py and flight4.py look where the robot is then)
                    rec.notes.setdefault("marks", []).append((t, step["mark"]))
                    over = True
                elif "law" in step:
                    if not pattern["begun"]:
                        pending += command(0x63, step["law"])
                        pattern["begun"], pattern["laws"] = True, (step["law"] >> 4, step["law"] & 15)
                        sent(f"law_{step['law'] >> 4}{step['law'] & 15}")
                    over = waited >= 0.4
                elif "turn" in step:
                    if not pattern["begun"]:
                        if waited >= 0.2 and (pattern.get("answers") or max(abs(x) for x in rec.wheels[-1][:2]) < TURN_WHEELS[0]):  # 2.4.0: every turning law keeps its wheels and looks after them (until 2.3.0: 40 with law 0)
                            pending += command(0x10, round(step["turn"] * 10))
                            pattern["begun"], pattern["asked"] = True, t
                            sent("turn_by", step["turn"])
                    else:
                        over = t - pattern["asked"] > 0.6 and not turning
                    if waited > 75.0:                                     # the app: "test pattern stuck", and it stops the run
                        pattern["ended"] = ("stuck", pattern["at"], t)
                        pending += key(2)
                elif "dist" in step:                                      # 2.7.0: a drive by distance (command 65), so many quarter turns of the drive wheel; flag 16384 as below
                    homing = bool(rec.flags[-1] & 16384)
                    if not pattern["begun"]:
                        if waited >= step.get("after", 0.2) and not turning and not bumped:
                            pending += command(0x65, step["dist"] & 0xFFFF)
                            pattern["begun"], pattern["asked"], pattern["homing"], pattern["asks"] = True, t, False, 1
                            sent("forward_by" if step["dist"] > 0 else "back_by", step["dist"])
                    elif not pattern["homing"] and not homing and t - pattern["asked"] > 1.0 and pattern["asks"] < 5:
                        pending += command(0x65, step["dist"] & 0xFFFF)   # not taken (it still rolled, or a turn was under way): asked again
                        pattern["asked"], pattern["asks"] = t, pattern["asks"] + 1
                        sent("forward_by" if step["dist"] > 0 else "back_by", step["dist"])
                    else:
                        pattern["homing"] = pattern["homing"] or homing
                        over = t - pattern["asked"] > 0.4 and not homing and (pattern["homing"] or pattern["asks"] >= 5)
                elif "hold" in step:                                      # 3.1.0 (F20): the hold's set, by hand (command 67 01 SS)
                    if not pattern["begun"]:
                        pending += command(0x67, 0x0100 | step["hold"])
                        pattern["begun"], pattern["answers"] = True, step["hold"] >= 4  # (3.3.0: with it the app asks for a turn whatever the wheels do; 3.4.0: set 5 too)
                        sent(f"hold_{step['hold']}")
                    over = waited >= 0.4
                elif "radius" in step:                                    # 3.1.0 (F20): the radius of the arcs to come, cm (command 67 02 RR)
                    if not pattern["begun"]:
                        pending += command(0x67, 0x0200 | step["radius"])
                        pattern["begun"] = True
                        sent(f"radius_{step['radius']}")
                    over = waited >= 0.4
                elif "limit" in step:                                     # 3.7.0 (F28): the limit run (command 69 KK VV): (what, value); (0, 0) ends it
                    if not pattern["begun"]:
                        pending += command(0x69, (step["limit"][0] << 8) | step["limit"][1])
                        pattern["begun"] = True
                        sent(f"limit_{step['limit'][0]}_{step['limit'][1]}")
                    over = waited >= step.get("then", 0.4)
                elif "pwm" in step:                                       # 3.7.0 (F28): the drive's PWM at 10 or 20 kHz (command 6B)
                    if not pattern["begun"]:
                        pending += command(0x6B, step["pwm"])
                        pattern["begun"] = True
                        sent(f"pwm_{step['pwm']}")
                    over = waited >= 0.4
                elif "truth" in step:                                     # 3.7.0 (F28): the true place and heading (command 6A, three frames): (cm ahead, cm left, deg)
                    if not pattern["begun"]:
                        ahead, left, heading = step["truth"]
                        for which, value in ((0, round(ahead)), (1, round(left)), (2, round(heading * 10))):
                            pending += command(0x6A, (which << 14) | (value & 0x3FFF))
                        pattern["begun"] = True
                        sent("truth", step["truth"])
                    over = waited >= step.get("then", 0.4)
                elif "lab" in step:                                       # 3.1.0 (F20): the lab (command 67 00 PP); flag 16384 is up while it lasts
                    homing = bool(rec.flags[-1] & 16384)
                    if not pattern["begun"]:
                        if waited >= 0.2 and not turning and not bumped:
                            pending += command(0x67, step["lab"])
                            pattern["begun"], pattern["asked"], pattern["homing"] = True, t, False
                            sent("lab", step["lab"])
                    else:
                        pattern["homing"] = pattern["homing"] or homing
                        over = t - pattern["asked"] > 0.6 and not homing
                elif "push" in step:                                      # 3.3.0 (F24): one small known push in the middle of a drive by distance (command 67 00 02); it waits for nothing
                    if not pattern["begun"]:
                        pending += command(0x67, 2)
                        pattern["begun"] = True
                        sent("push", 1)
                    over = waited >= step.get("then", 0.4)
                elif "roll" in step:                                      # 3.1.0 (F20): a drive by distance that the pattern does not wait for: arcs follow while it rolls
                    if not pattern["begun"]:
                        if waited >= 0.2 and not turning and not bumped:
                            pending += command(0x65, step["roll"] & 0xFFFF)
                            pattern["begun"], pattern["asked"] = True, t
                            sent("forward_by", step["roll"])
                    else:
                        over = t - pattern["asked"] >= step.get("then", 1.0)   # so long after its order the next step is taken (it rolls by then)
                elif "arc" in step:                                       # 3.1.0 (F20): a turn asked for while it rolls (command 10): an arc. "more": the next is asked at once
                    if not pattern["begun"]:
                        pending += command(0x10, round(step["arc"] * 10))
                        pattern["begun"], pattern["asked"] = True, t
                        sent("turn_by", step["arc"])
                        rec.notes.setdefault("arcs", []).append([t, step["arc"], None])
                    elif step.get("more"):                                # (a number: so many seconds after it the next is asked, whatever it has turned by then)
                        over = t - pattern["asked"] >= (0.2 if step["more"] is True else step["more"])
                    else:
                        over = t - pattern["asked"] > 0.4 and not turning
                        if over:
                            rec.notes["arcs"][-1][2] = t
                    if waited > 75.0:
                        pattern["ended"] = ("stuck", pattern["at"], t)
                        pending += key(2)
                elif "rolled" in step:                                    # ... and the drive it was made in has ended (flag 16384 is out)
                    over = waited > 0.4 and not bool(rec.flags[-1] & 16384)
                elif "home" in step:                                      # 2.5.0: "Come home" (command 64); the app waits for flag 16384 to go out
                    homing = bool(rec.flags[-1] & 16384)
                    if not pattern["begun"]:
                        if waited >= 0.2 and not turning and not bumped:
                            pending += command(0x64, 0)
                            pattern["begun"], pattern["asked"], pattern["homing"], pattern["asks"] = True, t, False, 1
                            sent("come_home")
                    elif not pattern["homing"] and not homing and t - pattern["asked"] > 1.0 and pattern["asks"] < 5:
                        pending += command(0x64, 0)                       # not taken (it still rolled, or a turn was under way): asked again, as the app does
                        pattern["asked"], pattern["asks"] = t, pattern["asks"] + 1
                        sent("come_home")
                    else:
                        pattern["homing"] = pattern["homing"] or homing
                        over = t - pattern["asked"] > 0.6 and not homing and not turning and (pattern["homing"] or pattern["asks"] >= 5)
                    if waited > 75.0:
                        pattern["ended"] = ("stuck", pattern["at"], t)
                        pending += key(2)
                elif "go" in step:
                    if not pattern["begun"] and waited < 10.0 and max(abs(x) for x in rec.wheels[-1][:2]) >= TURN_READY:
                        pass                                              # the app: a drive of a flight pattern waits for calm reaction wheels, 10 s at most
                    elif not pattern["begun"]:
                        angle, angle_until, pattern["begun"], pattern["go"] = step["angle"], 1e9, True, t
                        pending += joystick(angle)
                        sent(step["name"])
                    waited = t - pattern["go"] if pattern["begun"] else 0.0  # its time counts from its first frame
                    over = waited >= step["go"] or (waited > 0.4 and bumped)
                    if over:
                        angle = None
                        pending += joystick(None)
                        sent("neutral")
                elif "roam" in step:
                    if not pattern["begun"]:
                        legs = step.get("legs", [8.0, 2.5])                # seconds of the long and the short leg ({"roam": s, "legs": [5, 5]}: the app's, from flight 2 on)
                        roam = {"legs": legs, "leg": 0, "state": "drive", "until": t + legs[0], "seconds": legs[0], "bumps": [], "turns": [],
                                "ready": 80}
                        rec.notes["roam"], pattern["begun"] = roam, True
                        angle, angle_until = 270, 1e9
                        pending += joystick(angle)
                        sent("forward")
                    elif waited >= step["roam"] and roam["state"] not in ("drive", "turn"):
                        over, roam = True, None
                if over:
                    pattern["at"], pattern["since"], pattern["begun"] = pattern["at"] + 1, t, False
        if roam is not None and rec.flags:
            # the app's roam mode: known commands only (the joystick, a turn by 90 deg). The firmware feels the wall and rolls back by itself.
            bumped, turning = bool(rec.flags[-1] & 4096), bool(rec.flags[-1] & FLAG_TURNING)
            if roam["state"] == "drive" and (bumped or t >= roam["until"]):
                roam["bumps"].append((t, bumped))
                roam["state"], roam["since"], angle = "settle", t, None
                pending += joystick(None)
                sent("neutral")
            elif (roam["state"] == "settle" and t - roam["since"] > 2.5 and not bumped and max(abs(x) for x in rec.wheels[-1][:2]) < roam.get("ready", TURN_READY + 20)
                  and abs(rec.wheels[-1][2]) < 2):
                pending += command(0x10, 900)
                sent("turn_by", 90)
                roam["turns"].append(t)
                roam["state"], roam["since"] = "turn", t
            elif roam["state"] == "turn" and t - roam["since"] > 0.4 and not turning:
                roam["leg"] += 1
                roam["state"], roam["since"] = "rest", t
            elif roam["state"] == "rest" and t - roam["since"] > 1.5:
                roam["state"], roam["until"] = "drive", t + roam["seconds"] * (1.0 if roam["leg"] % 2 == 0 else roam["legs"][1] / roam["legs"][0])
                angle, angle_until = 270, 1e9
                pending += joystick(angle)
                sent("forward")
        if last_tick is not None and k >= last_tick:
            break
        if angle is not None and t >= angle_until:
            angle = None
            if link:
                pending += joystick(None)
        if not link:  # whatever is asked for now never arrives
            pending.clear()
        if link and k % HEARTBEAT_TICKS == 0 and not pending:
            pending += joystick(angle)

        imu, encoders = w.sensors()
        if fault == "freeze":
            frozen = frozen or imu
            imu = frozen
        hit = fault in ("missing", "false", "edges") and (k - fault_from) % every < skip
        if fault == "false" and hit:  # in the raw data: one axis reads deg_s too much
            imu = list(imu)
            imu[a_false["axis"]] = max(-32768, min(32767, imu[a_false["axis"]] + round(a_false["deg_s"] * 16.4)))
            if a_false.get("once", True):
                fault = "none"
        rx, pending = bytes(pending[:RX_PER_TICK]), pending[RX_PER_TICK:]
        out, usb = firmware.tick([*imu, *encoders, battery, 0 if fault == "missing" and hit else 1, STEP_US, 0, button + 2 * (fault == "edges" and hit)], rx)

        if after_start and out[3]:
            actions = sorted([{**a, "at": max(t + DT + a["after_start"], a.get("not_before", 0.0)) - DT / 4} for a in after_start] + actions, key=lambda a: a["at"])   # before what the clock has for the same tick
            after_start = []
        rec.t.append(t)
        rec.enable.append(out[3])
        rec.reason.append(out[5])
        rec.flags.append(out[6])
        rec.cmd.append((out[0], out[1], out[2]))
        rec.wheels.append((int(encoders[0] / 20), int(encoders[1] / 20), encoders[2]))
        rec.counts.append(tuple(encoders))
        s = w.sensed
        rec.truth.append((s["roll"], s["pitch"], s["yaw"]))
        rec.estimate.append((out[9] / 100, out[10] / 100))
        rec.zeros.append((out[7] / 100, out[8] / 100))
        rec.usb += usb
        rec.frames.append(usb)
        rec.fast += firmware.fast()
        if scn.get("law"):
            rec.law.append(firmware.told() or ())
        box = firmware.box()
        if box is not None:
            rec.steering.append(box[9] / 100)
            rec.behind.append(box[10])
            if box[3]:
                rec.told.append((t, box[3], box[4], box[5]))
            if box[8]:
                rec.notes.setdefault("moments", []).append((t, box[8]))   # what the black box would keep from this tick on (BB_KIND_: 3 a turn's sweep, 5 a drive)
        if len(usb) == 39 and usb[2] == 0xF2:
            rec.balance_roll.append((t, int.from_bytes(usb[14:16], "big", signed=True) / 100))

        rolled += encoders[2]
        if room is not None:  # where the wheel stands in the room, and how far its walls are along the way it faces
            if room["yaw0"] is None:
                room["yaw0"] = s["yaw"]
            faces = math.radians(s["yaw"] - room["yaw0"] + room["heading"])
            way = (math.cos(faces), math.sin(faces))
            for i in (0, 1):
                room["at"][i] += encoders[2] * worlds.METRES_PER_DRIVE_COUNT * way[i]
            gives = [SIDE_GIVES if room["sides"] is not None and abs(way[i]) < SIDE_SHALLOW else 0.0 for i in (0, 1)]  # a wall met at a slant meets a corner first
            reach = [min((math.copysign(room["half"][i] + gives[i], sign * way[i]) - room["at"][i]) / (sign * way[i]) if abs(way[i]) > 1e-6 else 1e9 for i in (0, 1))
                     for sign in (1, -1)]  # ahead, behind
            if room["sides"] is not None:
                side_touch(w, room, way, faces, encoders[2] * worlds.METRES_PER_DRIVE_COUNT / DT, t)
            walls = [rolled + max(0.0, reach[0]) / worlds.METRES_PER_DRIVE_COUNT, rolled - max(0.0, reach[1]) / worlds.METRES_PER_DRIVE_COUNT]
            if k % 20 == 0:
                room["path"].append((t, room["at"][0], room["at"][1], math.degrees(faces)))
            if room["tilt"] is not None:  # F11: the whole floor slopes a little, (deg, the direction it rises in): what the wheel feels of it turns with the body
                tilted = room["tilt"][0] * math.cos(faces - math.radians(room["tilt"][1]))
                if abs(tilted - room["tilted"]) > 0.01:
                    room["tilted"] = tilted
                    w.set(slope=tilted)
            if room["carpet"] is not None:  # the carpet beside the floor: more to roll against, and a ridge at its edge, up towards the carpet
                edge, resist, ridge = room["carpet"]
                over = room["at"][1] - edge
                w.set(resist=resist if over > 0.0 else 0.0, slope=ridge * way[1] if abs(over) < CARPET_EDGE / 2 else 0.0)
        if hard is not None and (walls[0] is not None or walls[1] is not None):  # 2.5.0: the wall as flight 2 met it
            side = w.walls(-1.0 if walls[0] is None else max(0.0, walls[0] - rolled), -1.0 if walls[1] is None else max(0.0, rolled - walls[1]), hard)
            # the wall holds the body too: it meets the frame above the axle (flight 2: thrown back at the speed it came with over 8 cm), so nothing falls through it
            for near, way_there in ((walls[0], 1.0), (walls[1], -1.0)):
                if near is not None and abs(near - rolled) < WALL_HOLDS_WITHIN:
                    leans = way_there * s["pitch"] - WALL_LEANS
                    if leans > 0.0:
                        comes = way_there * (s["pitch"] - rec.truth[-2][1]) / DT if len(rec.truth) > 1 else 0.0
                        w.push(0.0, -way_there * (WALL_STIFF * leans + WALL_DAMPS * max(0.0, comes)), 0.0, DT)
            if side and at_wall != side:
                rec.notes["wall_hits"].append(t)
            at_wall = side
        elif room is not None and soft is not None:  # cushions all round: each pushes the body back into the room, by how deep it is in and how fast it comes
            push, speed = 0.0, encoders[2] * worlds.METRES_PER_DRIVE_COUNT / DT
            for i in (0, 1):
                deep = abs(room["at"][i]) - room["half"][i]
                if deep > 0.0:
                    out_there = way[i] * math.copysign(1.0, room["at"][i])  # how much of "ahead" points out of the room
                    push -= (soft * deep + soft / 8 * max(0.0, speed * out_there)) * out_there
            if push != 0.0:
                w.push(0.0, push, 0.0, DT)
            side = 1 if push < 0.0 else -1 if push > 0.0 else 0
            if side and at_wall != side:
                rec.notes["wall_hits"].append(t)
            at_wall = side
        elif soft is not None and (walls[0] is not None or walls[1] is not None):  # a cushion at the body's front (or back)
            side = 1 if walls[0] is not None and rolled >= walls[0] else -1 if walls[1] is not None and rolled <= walls[1] else 0
            if side:
                deep = abs(rolled - walls[0 if side > 0 else 1]) * worlds.METRES_PER_DRIVE_COUNT
                going = max(0.0, encoders[2] * side) * worlds.METRES_PER_DRIVE_COUNT / DT
                w.push(0.0, -side * (soft * deep + soft / 8 * going), 0.0, DT)
                if at_wall != side:
                    rec.notes["wall_hits"].append(t)
            at_wall = side
        elif walls[0] is not None or walls[1] is not None:  # the wheel is held at a wall while it is there and the motor does not pull it away
            side = 1 if walls[0] is not None and rolled >= walls[0] else -1 if walls[1] is not None and rolled <= walls[1] else 0
            held_there = side != 0 and (encoders[2] * side > 0 or (at_wall == side and out[2] * side * worlds_drive_sign() >= 0))
            if held_there and at_wall != side:
                rec.notes["wall_hits"].append(t)
            if (side if held_there else 0) != at_wall:
                at_wall = side if held_there else 0
                w.set(block_c=bool(at_wall))
        rec.rolled.append(rolled)
        w.step(out[0], out[1], out[2], bool(out[3]))
        rec.balance_true.append(w.balance_roll)
        if stop_after_run is not None:
            if ended_at is None and k > 0 and rec.enable[-2] and not rec.enable[-1]:
                ended_at = t
            if ended_at is not None and t - ended_at >= stop_after_run:
                break
    return rec
