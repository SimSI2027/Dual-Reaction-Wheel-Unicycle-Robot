"""Keyboard controller for the unicycle (``stm32bc uni drive``), the fallback for the app.

Same frames and limits as the app (protocol/test-vectors.json, unicycle.limits). It writes only
through ``uni_transmit``'s links and frame tables. The firmware has no command timeout, so this
loop owns safety (docs/devices/unicycle/safety.md):

- the emergency stop is key 2, then the released joystick: Space or Esc, at any time, also without
  ``supervised`` and also before a start. Without ``supervised`` nothing else exists;
- nothing is sent before Enter, Space or Esc. A start needs the calm settings (only looked at: the
  app or ``uni tune`` puts them in), angles that stood still while it was lying, both angles held
  near the balance zeros for 1.5 s, still wheels, a charged battery, live telemetry and all keys
  released;
- one run per session. While it runs, the released joystick or the held direction is resent.
  Letting go of a direction does NOT stop it: it keeps balancing on the spot;
- a robot started with its own button while ``supervised`` counts as that run, with every limit;
- the run ends, stop first, at the time limit, on Space or Esc, without a key report for
  ``INPUT_TIMEOUT`` (the window lost the focus), on a lean, a fast reaction wheel, a low battery,
  changed
  gains, stale or garbled telemetry, a failed write, Ctrl+C or any error;
- a stop that is not accepted is reported after three tries and repeated for ``STOP_PERSIST``;
- afterwards the telemetry is watched: an accepted write does not prove a stopped robot.

What the app has and this tool has not: it cannot measure the balance point, start by itself or
reconnect after a lost link.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable

from .drive import ARROWS, INPUT_TIMEOUT, RESEND, TICK, WRITE_TIMEOUT
from .uni_transmit import (
    APPROVED,
    LIVE_MAX_AGE,
    SUPERVISED,
    Refused,
    UniFrame,
    UniSender,
    open_link,
)
from .unicycle import angle_change

# The app's calm settings (protocol/devices/unicycle.yaml, calm_settings). Never sent from here.
CALM_PAGES = ((700, 3, 33, 5, 13), (32, 9, 3, 1400, 3), (40, 390, 64, 25, 30))

# seconds; the first is the default; 60 and 120: owner's approval 2026-12-20;
# 420: bench day 6's one test pattern (owner's order, 2026-12-20)
RUN_LIMITS = (3, 10, 30, 60, 120, 420)
START_TOLERANCE = 1.0  # degrees from both balance zeros
START_HOLD = 1.5  # seconds within that tolerance
START_STEP = 0.6  # degrees between two status lines; more means it is tipping
STOP_LEAN = 8.0  # degrees; the firmware itself cuts at 15
CUTOFF_LEAN = 15.0
# either reaction wheel, in the status line's own units; from what the motors were measured to do
# (owner's decision 2026-12-20, F3-LOG CD-22; was 72, before that 60)
STOP_WHEEL = 100
TURN_STOP_WHEEL = 100  # turning is done with the reaction wheels
TURN_RELEASE_WHEEL = 30  # a turn is let go of once a reaction wheel is this fast in its direction
TURN_MAX_HOLD = 0.6  # seconds; a status line can come late, so no turn is longer than this
RESTART_WHEEL = 100  # beyond this the firmware may move its own roll zero
STILL_WHEEL = 2
STARTED_WHEEL = 6  # upright with a reaction wheel faster than this: its own button started it
LYING_LEAN = 45.0
SETTLED_FOR = 3.0  # seconds; after switching on, the angles creep for 10 to 20 s
SETTLED_CHANGE = 0.25  # degrees, while it lies
GARBLED_LINES = 3  # unreadable lines within one second
REST_FOR = 1.0  # a balancing robot's wheels pass through zero; only this long still is at rest
ARM_BATTERY = 23.1  # the owner's order F8 (2026-12-24); was 23.5 (bench day 5), before that 24.0
RUN_BATTERY = 23.0
SETTLE_BEFORE_MOVE = 1.5  # seconds after the start
# "Released" goes out every RESEND, so no old joystick value can move it. A held direction: two
# quick repeats, then one a second, so that its release finds the line free.
QUICK_REPEATS = 2
STEADY_RESEND = 1.0
STOP_ATTEMPTS = 3
STOP_PERSIST = 10.0  # seconds; after STOP_ATTEMPTS the stop is repeated once a second
STOP_WATCH = 3.0
# (drive, turn): +1 = forward / left
MOVE_FOR = {
    (1, 0): "forward",
    (-1, 0): "back",
    (0, 1): "spin_left",
    (0, -1): "spin_right",
    (1, 1): "forward_left",
    (1, -1): "forward_right",
    (-1, 1): "back_left",
    (-1, -1): "back_right",
}


def move_for(keys: set[str]) -> str | None:
    """The direction for the arrows held now, or None. Opposite arrows cancel."""
    drive = ("up" in keys) - ("down" in keys)
    turn = ("left" in keys) - ("right" in keys)
    return MOVE_FOR.get((drive, turn))


class UniDriver(UniSender):
    """A link session that may also run the robot, if it is supervised."""

    def __init__(self, link, *, supervised: bool = False, **options) -> None:
        super().__init__(link, dict(APPROVED), **options)
        self.supervised = supervised
        self.started_at: float | None = None
        self.spun_up = False
        self.last_action = "-"
        self.settled = False
        self.stop_ok: bool | None = None  # None: no stop was tried
        self._near_since: float | None = None
        self._last_angles: tuple[float, float] | None = None
        self._rest: tuple[float, float, float] | None = None
        self._still_since: float | None = None
        self._bad_seen = 0
        self._bad_at: deque[float] = deque(maxlen=GARBLED_LINES)

    def _watch(self) -> None:
        """Every status line. While driving, wheels may turn and angles may change."""
        now = self.telemetry.latest
        if now.gains != self._ref.gains:
            self._trip(f"gains changed {self._ref.gains} -> {now.gains}")
        for _ in range(self.telemetry.bad_lines - self._bad_seen):
            self._bad_at.append(self._now())
        self._bad_seen = self.telemetry.bad_lines
        if len(self._bad_at) == GARBLED_LINES and self._now() - self._bad_at[0] <= 1.0:
            self._trip("telemetry garbled: several unreadable lines")
        self._still_since = (self._still_since or self._now()) if self.wheels_still else None
        self._watch_settling(now.roll, now.pitch)
        self.spun_up |= self.peak >= RESTART_WHEEL
        before, self._last_angles = self._last_angles, (now.roll, now.pitch)
        pairs = zip(self._last_angles, before or self._last_angles, strict=True)
        tipping = max(abs(angle_change(a, b)) for a, b in pairs) > START_STEP
        if tipping or self.telemetry.tilt > START_TOLERANCE:
            self._near_since = None
        elif self._near_since is None:
            self._near_since = self._now()

    def _watch_settling(self, roll: float, pitch: float) -> None:
        """Lying down, both angles must stand still once before a start."""
        if self.telemetry.tilt < LYING_LEAN:
            self._rest = None
        elif self._rest is None or any(
            abs(angle_change(a, b)) > SETTLED_CHANGE
            for a, b in zip((roll, pitch), self._rest, strict=False)
        ):
            self._rest = (roll, pitch, self._now())
        elif self._now() - self._rest[2] >= SETTLED_FOR:
            self.settled = True

    @property
    def peak(self) -> int:
        """The faster of the two reaction wheels."""
        r = self.telemetry.latest
        return max(abs(r.encoder_a), abs(r.encoder_b))

    @property
    def wheels_still(self) -> bool:
        return self.peak <= STILL_WHEEL and abs(self.telemetry.latest.encoder_c) <= STILL_WHEEL

    @property
    def at_rest(self) -> bool:
        """It does not balance: past the angle where the firmware cuts, or no wheel turns."""
        still = self._still_since is not None and self._now() - self._still_since >= REST_FOR
        return still or self.telemetry.tilt > CUTOFF_LEAN

    @property
    def looks_active(self) -> bool:
        """Upright with turning reaction wheels: it balances, whoever started it."""
        return self.peak > STARTED_WHEEL and self.telemetry.tilt <= STOP_LEAN

    def adopt(self) -> None:
        """Its own button started it: from now on it is a run like any other."""
        self.started_at = self._now()
        self._event(event="own_button")

    def start_gate(self) -> str | None:
        """Why a start may not be sent now, or None."""
        t = self.telemetry
        if not self.supervised:
            return "start needs --supervised"
        if self.started_at is not None:
            return "one run per session"
        if self.trip:
            return f"session tripped earlier: {self.trip}"
        if not t.live(LIVE_MAX_AGE):
            return f"telemetry not live (last line {t.age():.2f} s ago)"
        if t.latest.volts < ARM_BATTERY:
            return f"battery {t.latest.volts:.2f} V, below {ARM_BATTERY}: charge it"
        if t.latest.gains not in CALM_PAGES:
            return (
                "the calm settings are not in: let the app connect once while it lies, or use "
                "`uni tune`"
            )
        if not self.settled:
            return f"leave it lying still for {SETTLED_FOR:g} s first: its angles are settling"
        if not self.wheels_still:
            return "a wheel is still turning"
        if self.spun_up:
            return "it ran fast before: switch it off for 5 seconds first"
        if t.tilt > START_TOLERANCE:
            return f"hold it within {START_TOLERANCE:g} degree of both zeros (now {t.tilt:.1f} off)"
        if self._near_since is None or self._now() - self._near_since < START_HOLD:
            return f"hold it still there for {START_HOLD:g} seconds"
        return None

    def run_fault(self, turning: bool) -> str | None:
        """Why a run must end now, or None."""
        t = self.telemetry
        if self.trip:
            return self.trip
        if not t.live(LIVE_MAX_AGE):
            return f"telemetry stopped ({t.age():.2f} s since the last line)"
        if t.latest.volts < RUN_BATTERY:
            return f"battery low ({t.latest.volts:.2f} V)"
        limit = TURN_STOP_WHEEL if turning else STOP_WHEEL
        if self.peak > limit:
            return f"a reaction wheel reads {self.peak}, limit {limit}"
        if t.tilt > STOP_LEAN:
            return f"it leans {t.tilt:.1f} degrees, limit {STOP_LEAN:g}"
        return None

    def turn_spent(self, action: str) -> bool:
        """Is a reaction wheel fast enough for this turn? Left drives both negative."""
        if "left" not in action and "right" not in action:
            return False
        # Towards the back left it turns right.
        left = ("left" in action) != action.startswith("back")
        t = self.telemetry.latest
        speeds = (t.encoder_a, t.encoder_b)
        return max(-s if left else s for s in speeds) >= TURN_RELEASE_WHEEL

    async def _put(self, frame: UniFrame, why: str) -> None:
        while (gap := self._last_tx + RESEND - self._now()) > 0:
            await asyncio.sleep(min(gap, self._poll))
        self._last_tx = self._now()
        self._event(dir="tx", hex=frame.data.hex(" "), action=frame.action, why=why)
        self.sent += 1
        self.last_action = frame.action
        await asyncio.wait_for(self._link.transmit(frame), WRITE_TIMEOUT)

    async def run(self, action: str, why: str) -> None:
        """One frame of a run: start, a direction or the released joystick."""
        frame = APPROVED["neutral"] if action == "neutral" else SUPERVISED.get(action)
        if frame is None or not self.supervised:
            raise Refused(f"{action!r} is not allowed here")
        if action == "start":
            if gate := self.start_gate():
                raise Refused(gate)
            self.started_at = self._now()  # before the write: a failed one may still have arrived
        elif self.started_at is None:
            raise Refused("not started")
        await self._put(frame, why)

    async def stop(self, why: str) -> bool:
        """The e-stop: key 2, then the released joystick, each until the link accepted it."""
        self.stop_ok = False  # until shown otherwise, also if this is cancelled
        deadline = self._now() + STOP_PERSIST
        failures = 0
        for frame in (APPROVED["stop"], APPROVED["neutral"]):
            while True:
                try:
                    await self._put(frame, why)
                    break
                except Exception as error:  # any link error: try again, and say so
                    text = f"{type(error).__name__}: {error}"
                    self._event(event="tx_error", action=frame.action, error=text)
                failures += 1
                if failures == STOP_ATTEMPTS:
                    self._event(event="stop_not_confirmed", why=why)
                    self._echo("STOP NOT CONFIRMED: SWITCH IT OFF NOW. Still trying.")
                if failures >= STOP_ATTEMPTS:
                    if self._now() >= deadline:
                        return False
                    await asyncio.sleep(min(1.0, STOP_PERSIST))
        self._event(event="stop_confirmed", why=why)
        self.stop_ok = True
        return True

    async def stopped(self, timeout: float = STOP_WATCH) -> bool:
        """Does the telemetry show a robot that no longer balances?"""
        since = self._now()
        while self._now() < since + timeout:
            fresh = self.telemetry.last_time is not None and self.telemetry.last_time > since
            if fresh and self.at_rest:
                return True
            await asyncio.sleep(self._poll)
        return False


async def _control(
    driver: UniDriver,
    read_keys: Callable[[], set[str] | None],
    limit: float,
    status: Callable[[UniDriver, str], None],
) -> tuple[str, bool]:
    """Run until the end of the one run, Esc or a fault. Returns why, and whether it was a fault."""
    now = asyncio.get_running_loop().time
    keys: set[str] = set()
    seen = now()
    ready = False  # a key counts only after every key was seen released once
    space_held = False
    sent = ""
    spent = False  # this turn is used up: nothing moves until every key is released
    turn_since: float | None = None
    repeats = 0
    note = "Space = stop, Esc = stop and quit"
    if driver.supervised:
        note = f"Enter = start, {note}"
    while True:
        report = read_keys()
        if report is not None:
            keys, seen = set(report), now()
        lost = now() - seen > INPUT_TIMEOUT
        if lost:
            keys, ready = set(), False
        elif not keys:
            ready = True

        if driver.started_at is None:
            if driver.trip:
                return driver.trip, True
            if not driver.telemetry.live(LIVE_MAX_AGE):
                return f"telemetry stopped ({driver.telemetry.age():.2f} s)", True
            if "esc" in keys:
                ok = await driver.stop("Esc")
                return ("quit", False) if ok else ("quit, but the stop was not accepted", True)
            if driver.supervised and driver.looks_active:
                driver.adopt()
                note = "running: started with its own button"
                continue
            if "space" in keys:
                if not space_held:
                    ok = await driver.stop("Space")
                    note = "stop sent" if ok else "STOP NOT CONFIRMED: switch it off"
            elif ready and keys == {"enter"}:
                ready = False
                try:
                    await driver.run("start", "Enter")
                    sent, note = "start", "running: let go now"
                except Refused as refused:
                    note = f"no start: {refused}"
            elif keys & ARROWS:
                note = "not started from here: nothing sent"
            space_held = "space" in keys
        else:
            action = move_for(keys) or "neutral"
            if action == "neutral":
                spent = False
            elif driver.turn_spent(action):
                spent = True
            if "left" not in action and "right" not in action:
                turn_since = None
            elif turn_since is None:
                turn_since = now()
            elif now() - turn_since >= TURN_MAX_HOLD:
                spent = True
            if spent or now() < driver.started_at + SETTLE_BEFORE_MOVE:
                action = "neutral"
            turning = any(side in f"{sent} {action}" for side in ("left", "right"))
            if fault := driver.run_fault(turning):
                return fault, True
            if keys & {"space", "esc"}:
                return "stopped by key", False
            if lost:
                return "no key report for 300 ms, or the window lost the focus", True
            if now() - driver.started_at >= limit:
                return f"time limit ({limit:g} s)", False
            quick = action == "neutral" or repeats < QUICK_REPEATS
            pause = RESEND if quick else STEADY_RESEND
            # A frame that has to wait for its turn is decided again when the line is free.
            free = now() - driver._last_tx >= RESEND
            if free and (action != sent or now() - driver._last_tx >= pause):
                await driver.run(action, "key" if action != sent else "resend")
                repeats = 0 if action != sent else repeats + 1
                sent = action
        status(driver, note)
        await asyncio.sleep(TICK)


async def run_uni_drive(
    address: str,
    read_keys: Callable[[], set[str] | None],
    *,
    supervised: bool = False,
    limit: float = RUN_LIMITS[0],
    timeout: float = 6.0,
    log: Callable[[dict], None] | None = None,
    echo: Callable[[str], None] | None = None,
    status: Callable[[UniDriver, str], None] | None = None,
    **link_options,
) -> dict:
    """Connect, at most one run, stop, watch, disconnect."""
    if limit not in RUN_LIMITS:
        raise ValueError(f"the run limit must be one of {RUN_LIMITS} s")
    session: dict = {"reason": "interrupted", "fault": True, "stop_confirmed": None}
    async with open_link(address, **link_options) as link:
        driver = UniDriver(link, supervised=supervised, log=log, echo=echo)
        try:
            session["baseline"] = await driver.start(timeout)
            session["reason"], session["fault"] = await _control(
                driver, read_keys, limit, status or (lambda *_: None)
            )
        except Refused as refused:
            session["reason"] = str(refused)
        except Exception as error:  # link errors come in many types; all end in a stop
            session["reason"] = f"link error: {type(error).__name__}: {error}"
        finally:
            try:
                # A session that only watched must not drop a robot started at its own button.
                if driver.started_at is not None:
                    session["ran_s"] = round(driver._now() - driver.started_at, 1)
                    await driver.stop("end of run")
                elif driver.stop_ok is False:
                    await driver.stop("stop still owed")
                if driver.stop_ok is not None:
                    session["stopped"] = driver.stop_ok and await driver.stopped()
            finally:
                session.update(
                    started=driver.started_at is not None,
                    sent=driver.sent,
                    stop_confirmed=driver.stop_ok,
                )
                driver._event(event="ended", **{k: session[k] for k in ("reason", "fault")})
                await driver.close()
    return session
