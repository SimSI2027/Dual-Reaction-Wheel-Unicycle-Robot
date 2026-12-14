"""Transmit path: the ONLY code in this package that writes to the bike.

Enforced here (see docs/guides/safety.md):

- one target: the bike's command characteristic FFF2, written with response;
- only frames from the whitelist protocol/candidates.yaml, picked by family and action name.
  No method accepts raw bytes; frames that look like tuning, parameter, calibration, key or
  save frames are rejected when the whitelist is loaded;
- a command is sent only after a PID and battery baseline was recorded, while telemetry is
  live (last fast frame < 300 ms old), with the battery at or above 3.7 V/cell and the bike
  in the expected posture (lying on its side, or inside the upright band with ``upright``);
- every movement frame is followed by the family's stop frame within ``MAX_HOLD`` seconds.
  That stop is sent even when telemetry has gone stale: withholding a stop is less safe;
- watchdog: a changed PID value, lost telemetry or an abnormal roll/wheel reading trips the
  session. A pending movement gets its stop frame once; after that nothing is sent;
- Ctrl+C (task cancellation) sends the stop frame once, then the client disconnects;
- frames are at least ``MIN_GAP`` apart (the firmware ends a frame after 20 ms of silence;
  a stop sent sooner would merge into the previous frame and be ignored);
- a stop that fails is retried, and a connection is never closed while the last frame the
  bike acknowledged was not a stop. The firmware has no timeout of its own;
- held-upright tests are hands-free: wait until roll has stayed in the upright band for
  ``STEADY_UPRIGHT`` seconds (give up after the wait limit), send one frame, stop it, and
  stop at once if roll leaves the band (the owner lays the bike down as an e-stop).
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .telemetry import (
    TELEMETRY_CHAR,
    TUNING_TAGS,
    UPRIGHT_BAND,
    Telemetry,
    posture,
)

COMMAND_CHAR = "0000fff2-0000-1000-8000-00805f9b34fb"
ACTIONS = (
    "stop",
    "steer_left",
    "steer_right",
    "centre",
    "forward_slow",
    "back_slow",
    "forward_left",
    "forward_right",
    "back_left",
    "back_right",
)
MOVEMENT = frozenset(ACTIONS) - {"stop"}
CONFIDENCE = ("very-low", "low", "medium", "high")
MAX_FAMILIES = 4
MAX_FRAMES = 10
MAX_FRAME_BYTES = 20
MAX_HOLD = 1.0
STOP_MARGIN = 0.1  # time allowed for the stop write itself
STEADY_UPRIGHT = 1.0  # seconds roll must stay in the upright band before an upright send
MAX_WAIT_UPRIGHT = 30.0
LIVE_MAX_AGE = 0.3
MIN_GAP = 0.05  # seconds between frames; each frame is one BLE write
STOP_TRIES = 3
STOP_TIMEOUT = 2.0  # all tries together
STOP_TRY_TIMEOUT = 0.6  # one try; a write that hangs must not use up the other tries
MIN_BATTERY = 3.7
SIDE_WHEEL_LIMIT = 10  # wheel value read exactly 0 whenever the bike lay on its side
SIDE_ROLL_DRIFT = 20.0  # degrees the roll may move while lying on its side

_FORBIDDEN_PREFIXES = {
    b"\xaa\xaf": "BLUEV6 parameter update",
    b"\x79\x62": "BLUEV6 KEY1-9",
}
_FORBIDDEN_BYTES = b"+-=:#{}"
_FORBIDDEN_WORDS = (
    *TUNING_TAGS,
    "bat",
    "pid",
    "kp",
    "ki",
    "kd",
    "set",
    "save",
    "cal",
    "offset",
    "key",
    "param",
    "eeprom",
    "flash",
)
# Balance-Tech style "a120\n" / "c\n" and remrc style "p+" / "c-" tuning letters.
_TUNING_LETTER = re.compile(rb"[acdfiops](?:[0-9.+\-\r\n]|$)")
# Firmware-derived drive frame (docs/devices/bike/protocol.md; BLE parser at 0x08000AC0):
# "f:", speed,
# a two-character tag, steering; each value "d.dd" with an optional "-". The firmware sends
# any frame containing "f:" to the drive parser, never to the tuning parser, so exactly
# this shape may contain ":" and "-". Values are capped far below full scale.
_DRIVE_FRAME = re.compile(rb"f:(-?[0-9]\.[0-9]{2})[a-z]:(-?[0-9]\.[0-9]{2})")
# Raised from 1.00 to 3.00, then 7.00, with the owner's approval (2026-12-11): up to 31 % duty
# did not start the motor.
MAX_DRIVE = 7.0  # speed 7.00 -> drive PWM 5220 of 7200 (72 % duty)
# Raised from 2.00 with the owner's approval (2026-12-12): the front wheel hardly turned.
MAX_STEER = 3.0  # steering 3.00 -> servo pulse 1.25 ms -/+ 0.18 ms


class WhitelistError(ValueError):
    """The whitelist file is malformed or lists a forbidden frame."""


class Refused(Exception):
    """A safety gate refused the command. Nothing was sent for it."""


@dataclass(frozen=True)
class Frame:
    family: str
    action: str
    data: bytes
    source: str
    confidence: str


@dataclass(frozen=True)
class Family:
    id: str
    rank: int
    name: str
    source: str
    confidence: str
    notes: str
    frames: dict[str, Frame] = field(hash=False)

    @property
    def stop(self) -> Frame:
        return self.frames["stop"]


def forbidden_reason(data: bytes) -> str | None:
    """Why a frame must never be sent, or None if it does not look like a settings frame."""
    for prefix, name in _FORBIDDEN_PREFIXES.items():
        if data.startswith(prefix):
            return f"starts like a {name} frame"
    drive = _DRIVE_FRAME.fullmatch(data)
    if drive:
        speed, steer = (abs(float(value)) for value in drive.groups())
        if speed > MAX_DRIVE or steer > MAX_STEER:
            return f"drive frame above the caps (speed {MAX_DRIVE}, steering {MAX_STEER})"
    bad = sorted({chr(b) for b in data if b in _FORBIDDEN_BYTES})
    if bad and not drive:
        return f"contains {''.join(bad)!r}, used by tuning and parameter frames"
    text = data.lower()
    if text.startswith(b"at"):
        return "looks like an AT command"
    for word in _FORBIDDEN_WORDS:
        if word.encode() in text:
            return f"contains {word!r}"
    if _TUNING_LETTER.search(data):
        return "a lowercase command letter followed by a value, as in tuning frames"
    return None


def _check_keys(where: str, value, required: tuple, optional: tuple = ()) -> dict:
    if not isinstance(value, dict):
        raise WhitelistError(f"{where}: expected a mapping")
    unknown = set(value) - set(required) - set(optional)
    if unknown:
        raise WhitelistError(f"{where}: keys not in the schema: {sorted(map(str, unknown))}")
    missing = set(required) - set(value)
    if missing:
        raise WhitelistError(f"{where}: missing {sorted(missing)}")
    return value


def _text(where: str, value) -> str:
    if not isinstance(value, str) or not value.strip():
        raise WhitelistError(f"{where}: expected non-empty text")
    return value.strip()


def _confidence(where: str, value) -> str:
    if value not in CONFIDENCE:
        raise WhitelistError(f"{where}: confidence must be one of {CONFIDENCE}")
    return value


def _frame(family_id: str, action: str, entry) -> Frame:
    where = f"{family_id}.{action}"
    _check_keys(where, entry, ("hex", "source", "confidence"), ("note",))
    if not isinstance(entry["hex"], str):
        raise WhitelistError(f"{where}: hex must be quoted text")
    try:
        data = bytes.fromhex(entry["hex"])
    except ValueError as error:
        raise WhitelistError(f"{where}: bad hex ({error})") from None
    if not 1 <= len(data) <= MAX_FRAME_BYTES:
        raise WhitelistError(f"{where}: frame must be 1-{MAX_FRAME_BYTES} bytes")
    reason = forbidden_reason(data)
    if reason:
        raise WhitelistError(f"{where}: forbidden frame ({reason})")
    return Frame(
        family_id,
        action,
        data,
        _text(f"{where}.source", entry["source"]),
        _confidence(where, entry["confidence"]),
    )


def load_whitelist(path: Path) -> dict[str, Family]:
    """Load and validate the whitelist. Returns families in test (rank) order."""
    doc = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    _check_keys("whitelist", doc, ("schema", "families"), ("notes",))
    if doc["schema"] != 1:
        raise WhitelistError("whitelist: unsupported schema version")
    entries = doc["families"]
    if not isinstance(entries, list) or not 1 <= len(entries) <= MAX_FAMILIES:
        raise WhitelistError(f"whitelist: 1-{MAX_FAMILIES} families required")
    families: dict[str, Family] = {}
    for number, entry in enumerate(entries, 1):
        _check_keys(
            f"family {number}",
            entry,
            ("id", "rank", "source", "confidence", "frames"),
            ("name", "notes"),
        )
        family_id = entry["id"]
        if not isinstance(family_id, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", family_id):
            raise WhitelistError(f"family {number}: id must be lowercase letters, digits, _")
        if family_id in families:
            raise WhitelistError(f"family {family_id}: duplicate id")
        if not isinstance(entry["rank"], int) or isinstance(entry["rank"], bool):
            raise WhitelistError(f"family {family_id}: rank must be an integer")
        frames = _check_keys(f"{family_id}.frames", entry["frames"], ("stop",), ACTIONS[1:])
        if len(frames) > MAX_FRAMES:
            raise WhitelistError(f"{family_id}: at most {MAX_FRAMES} frames")
        parsed = {action: _frame(family_id, action, frames[action]) for action in frames}
        payloads = [frame.data for frame in parsed.values()]
        if len(set(payloads)) != len(payloads):
            raise WhitelistError(f"{family_id}: two actions share the same bytes")
        families[family_id] = Family(
            id=family_id,
            rank=entry["rank"],
            name=_text(f"{family_id}.name", entry.get("name", family_id)),
            source=_text(f"{family_id}.source", entry["source"]),
            confidence=_confidence(family_id, entry["confidence"]),
            notes=str(entry.get("notes") or ""),
            frames=parsed,
        )
    return dict(sorted(families.items(), key=lambda item: item[1].rank))


class Sender:
    """One connected BLE session that may send frames of a single whitelisted family."""

    def __init__(
        self,
        client,
        family: Family,
        *,
        upright: bool = False,
        log: Callable[[dict], None] | None = None,
        echo: Callable[[str], None] | None = None,
        poll: float = 0.02,
        signal: Callable[[str], None] | None = None,
    ) -> None:
        loop = asyncio.get_running_loop()
        self._signal = signal or (lambda name: None)
        self._client = client
        self.family = family
        self.upright = upright
        self._log = log or (lambda event: None)
        self._echo = echo or (lambda text: None)
        self._poll = poll
        self._now = loop.time
        self._t0 = loop.time()
        self.telemetry = Telemetry(self._now)
        self.baseline: dict | None = None
        self.trip: str | None = None
        self.pending: Frame | None = None  # movement frame sent, stop not yet sent
        self.sent = 0
        self.estopped = False
        self.stopped = True  # False from any non-stop write until a stop is acknowledged
        self._last_tx: float | None = None
        self._tx_lock = asyncio.Lock()
        self.mtu = None
        self._ref_roll: float | None = None
        self._last_echo = 0.0

    # ---- events -------------------------------------------------------------------
    def _event(self, **event) -> None:
        self._log({"t": round(self._now() - self._t0, 3), **event})

    def _trip(self, reason: str) -> None:
        if self.trip is None:
            self.trip = reason
            self._event(event="trip", reason=reason)
            self._echo(f"WATCHDOG TRIP: {reason}")

    def _on_notify(self, _sender, data: bytearray) -> None:
        packet = bytes(data)
        decoded = self.telemetry.feed(packet)
        if decoded is None:
            self._event(dir="rx", hex=packet.hex(" "), unknown=True)
            if self.sent:
                self._echo(f"RX unexpected packet: {packet.hex(' ')}")
            return
        self._event(dir="rx", hex=packet.hex(" "), decoded=decoded)
        if self.baseline is None or self.trip:
            return
        if decoded["kind"] == "slow" and decoded["tag"] in TUNING_TAGS:
            old = self.baseline["tuning"][decoded["tag"]]
            if decoded["raw"] != old:
                self._trip(f"PID value changed: {decoded['tag']} {old} -> {decoded['raw']}")
        elif decoded["kind"] == "fast" and self.sent and not self.upright:
            if abs(decoded["wheel"]) > SIDE_WHEEL_LIMIT:
                self._trip(f"reaction-wheel value {decoded['wheel']} while lying on its side")
            elif (
                self._ref_roll is not None
                and abs(decoded["roll"] - self._ref_roll) > SIDE_ROLL_DRIFT
            ):
                self._trip(f"roll moved from {self._ref_roll} to {decoded['roll']} on its side")

    # ---- session ------------------------------------------------------------------
    async def start(self, timeout: float = 5.0) -> dict:
        """Check GATT, subscribe to telemetry and record the PID/battery baseline."""
        services = self._client.services
        command = services.get_characteristic(COMMAND_CHAR)
        source = services.get_characteristic(TELEMETRY_CHAR)
        if command is None or "write" not in command.properties:
            raise Refused("command characteristic FFF2 is missing or not writable with response")
        if source is None or "notify" not in source.properties:
            raise Refused("telemetry characteristic FFF1 is missing")
        self.mtu = getattr(self._client, "mtu_size", None)
        self._event(event="connected", mtu=self.mtu, command_properties=list(command.properties))
        await self._client.start_notify(TELEMETRY_CHAR, self._on_notify)
        deadline = self._now() + timeout
        while not (
            self.telemetry.live(LIVE_MAX_AGE)
            and self.telemetry.tuning()
            and self.telemetry.battery is not None
        ):
            if self._now() > deadline:
                raise Refused(f"no live telemetry with PID and battery values within {timeout} s")
            await asyncio.sleep(self._poll)
        self.baseline = {
            "tuning": self.telemetry.tuning(),
            "battery": self.telemetry.battery,
            "roll": self.telemetry.roll,
            "wheel": self.telemetry.wheel,
            "posture": posture(self.telemetry.roll),
        }
        self._event(event="baseline", **self.baseline)
        return self.baseline

    async def wait_upright(
        self, steady: float = STEADY_UPRIGHT, timeout: float = 20.0, from_side: bool = True
    ) -> None:
        """Wait until roll has stayed inside the upright band for ``steady`` seconds.

        With ``from_side`` the bike must first be seen lying down, so a bike already
        balancing on its own (wheels on the floor) cannot arm the send: the owner lifts it.
        """
        if not 0 < timeout <= MAX_WAIT_UPRIGHT:
            raise Refused(f"upright wait must be above 0 and at most {MAX_WAIT_UPRIGHT} s")
        self._echo(f"waiting up to {timeout:g} s for roll to stay in {UPRIGHT_BAND} for {steady} s")
        deadline = self._now() + timeout
        since = None
        seen_side = not from_side
        self._signal("waiting")
        while True:
            now = self._now()
            if self.trip:
                raise Refused(f"session tripped: {self.trip}")
            if not self.telemetry.live(LIVE_MAX_AGE):
                raise Refused(f"telemetry not live (last frame {self.telemetry.age():.2f} s ago)")
            state = posture(self.telemetry.roll)
            seen_side = seen_side or state == "side"
            if seen_side and state == "upright":
                since = now if since is None else since
                if now - since >= steady:
                    self._event(
                        event="upright",
                        roll=self.telemetry.roll,
                        waited_s=round(now - deadline + timeout, 2),
                    )
                    self._signal("armed")
                    return
            else:
                since = None
            if now > deadline:
                first = "" if seen_side else " (the bike was never seen lying down first)"
                raise Refused(
                    f"roll did not stay in {UPRIGHT_BAND} for {steady} s within {timeout:g} s"
                    + first
                )
            if now - self._last_echo >= 0.5:
                self._last_echo = now
                hint = "" if seen_side else "  lay it on its side first"
                self._echo(f"    roll {self.telemetry.roll:7.2f}  ({state}){hint}")
            await asyncio.sleep(self._poll)

    def check(self) -> None:
        """Raise Refused unless a movement frame may be sent right now."""
        self._gate()

    def _gate(self) -> None:
        if self.trip:
            raise Refused(f"session tripped earlier: {self.trip}")
        if self.baseline is None:
            raise Refused("no PID/battery baseline recorded yet")
        if not self.telemetry.live(LIVE_MAX_AGE):
            raise Refused(f"telemetry not live (last frame {self.telemetry.age():.2f} s ago)")
        battery = self.telemetry.battery
        if battery is None or battery < MIN_BATTERY:
            raise Refused(f"battery reads {battery}, below {MIN_BATTERY} V/cell: charge it first")
        state = posture(self.telemetry.roll)
        if self.upright and state != "upright":
            raise Refused(f"upright test but roll {self.telemetry.roll} is outside {UPRIGHT_BAND}")
        if not self.upright and state != "side":
            raise Refused(f"bike is not lying on its side (roll {self.telemetry.roll}, {state})")

    async def _write(self, frame: Frame, why: str) -> None:
        async with self._tx_lock:
            if self._last_tx is not None:  # one sleep can wake up 15 ms early on Windows
                while (wait := self._last_tx + MIN_GAP - self._now()) > 0:
                    await asyncio.sleep(wait)
            self._event(
                dir="tx", hex=frame.data.hex(" "), family=frame.family, action=frame.action, why=why
            )
            self._echo(f"TX  {frame.family}.{frame.action} [{why}] {frame.data.hex(' ')}")
            self.sent += 1
            if frame.action != "stop":
                self.stopped = False
            try:
                await self._client.write_gatt_char(COMMAND_CHAR, frame.data, response=True)
            except Exception as error:
                message = f"{type(error).__name__}: {error}"
                self._event(event="tx_error", action=frame.action, error=message)
                raise
            finally:
                self._last_tx = self._now()
            if frame.action == "stop":
                self.stopped = True

    async def _send_stop(self, why: str) -> None:
        self.pending = None
        for attempt in range(1, STOP_TRIES + 1):
            try:
                await asyncio.wait_for(self._write(self.family.stop, why), STOP_TRY_TIMEOUT)
                return
            except Exception as error:
                if attempt == STOP_TRIES:
                    self._trip(f"stop frame not acknowledged ({type(error).__name__})")

    async def drive(self, action: str, why: str) -> None:
        """One frame of a held-key session (``stm32bc drive``), which owns the stop.

        A stop is always allowed; a movement frame must pass every gate.
        """
        frame = self.family.frames.get(action)
        if frame is None:
            raise Refused(f"{action!r} is not whitelisted for family {self.family.id!r}")
        if action in MOVEMENT:
            self._gate()
        elif self._ref_roll is None and self.baseline:
            self._ref_roll = self.baseline["roll"]  # reference for the on-its-side watchdog
        await self._write(frame, why)

    async def stop_now(self, why: str) -> bool:
        """Send stop, with retries, in any state. True if the bike is known to be stopped."""
        try:
            await asyncio.wait_for(self._send_stop(why), STOP_TIMEOUT)
        except TimeoutError:
            self._event(event="tx_error", action="stop", error="timed out")
        return self.stopped

    async def ensure_stopped(self) -> None:
        """Before disconnecting: if the last movement has no acknowledged stop, send one."""
        if not self.stopped:
            await self._send_stop("closing")

    async def _observe(self, duration: float, moving: bool = False) -> None:
        """Watch telemetry for a while; return early on a trip or (upright) leaving the band."""
        end = self._now() + duration
        while self._now() < end and not self.trip:
            if not self.telemetry.live(LIVE_MAX_AGE):
                self._trip(f"telemetry stopped ({self.telemetry.age():.2f} s since last frame)")
                return
            if moving and self.upright and posture(self.telemetry.roll) != "upright":
                self._event(event="cut", roll=self.telemetry.roll)
                self._echo(f"roll {self.telemetry.roll} left the upright band: stopping now")
                return
            if self._now() - self._last_echo >= 0.25:
                self._last_echo = self._now()
                t = self.telemetry
                self._echo(
                    f"RX  roll {t.roll:7.2f}  gyro {t.gyro:6d}  wheel {t.wheel:5d}  bat {t.battery}"
                )
            await asyncio.sleep(self._poll)

    async def command(self, action: str, hold: float = 0.5, settle: float = 2.0) -> dict:
        """Send one whitelisted action. A movement is stopped after ``hold`` seconds."""
        frame = self.family.frames.get(action)
        if frame is None:
            raise Refused(f"{action!r} is not whitelisted for family {self.family.id!r}")
        moving = action in MOVEMENT
        if moving and not 0 < hold <= MAX_HOLD:
            raise Refused(f"hold must be above 0 and at most {MAX_HOLD} s")
        self._gate()
        self._ref_roll = self.telemetry.roll
        start = self._now()
        result = {
            "action": action,
            "hex": frame.data.hex(" "),
            "pre": self.telemetry.window(start - 1.0, start),
        }
        why = "deadman"
        if moving:
            self.pending = frame
        try:
            await self._write(frame, "command")
            if moving:  # leave STOP_MARGIN for the stop write, so it lands within MAX_HOLD
                elapsed = self._now() - start
                await self._observe(max(0.0, min(hold, MAX_HOLD - STOP_MARGIN) - elapsed), True)
        except (asyncio.CancelledError, KeyboardInterrupt):
            why = "estop"
            self.estopped = True
            raise
        except Exception:
            why = "error-stop"
            raise
        finally:
            if self.pending is not None:  # dead-man: every movement frame gets its stop
                await self._send_stop("trip-stop" if self.trip else why)
        stopped = self._now()
        self._signal("stopped")
        await self._observe(settle)
        end = self._now()
        result.update(
            held_s=round(stopped - start, 3) if moving else 0.0,
            during=self.telemetry.window(start, stopped),
            after=self.telemetry.window(stopped, end),
            tuning=self.telemetry.tuning(),
            battery=self.telemetry.battery,
            trip=self.trip,
        )
        return result

    async def estop(self) -> None:
        """Ctrl+C: send the stop frame once unless the watchdog has halted transmission."""
        if self.trip or not self.sent or self.estopped:
            return
        self.estopped = True
        await self._send_stop("estop")

    async def close(self) -> None:
        try:
            await self._client.stop_notify(TELEMETRY_CHAR)
        except Exception:  # the link may already be gone
            pass


async def run_session(
    address: str,
    family: Family,
    actions: list[str],
    *,
    hold: float = 0.5,
    settle: float = 2.0,
    upright: bool = False,
    timeout: float = 5.0,
    wait_upright: float = 20.0,
    from_side: bool = True,
    log: Callable[[dict], None] | None = None,
    echo: Callable[[str], None] | None = None,
    signal: Callable[[str], None] | None = None,
    client_factory=None,
) -> dict:
    """Connect, record the baseline, send the actions in order, then disconnect."""
    if client_factory is None:
        from bleak import BleakClient as client_factory
    session: dict = {"family": family.id, "upright": upright, "results": [], "refused": None}
    async with client_factory(address) as client:
        sender = Sender(client, family, upright=upright, log=log, echo=echo, signal=signal)
        try:
            session["baseline"] = await sender.start(timeout)
            if echo:
                base = sender.baseline
                echo(
                    f"baseline: PID {base['tuning']}  battery {base['battery']}  "
                    f"roll {base['roll']} ({base['posture']})  MTU {sender.mtu}"
                )
            for action in actions:
                if upright:
                    await sender.wait_upright(STEADY_UPRIGHT, wait_upright, from_side)
                session["results"].append(await sender.command(action, hold, settle))
                if sender.trip:
                    break
        except Refused as refused:
            session["refused"] = str(refused)
        except (asyncio.CancelledError, KeyboardInterrupt):
            await sender.estop()
            raise
        finally:
            session.update(
                trip=sender.trip,
                sent=sender.sent,
                mtu=sender.mtu,
                final_tuning=sender.telemetry.tuning(),
                final_battery=sender.telemetry.battery,
                unknown_rx=sender.telemetry.unknown[:20],
            )
            await sender.ensure_stopped()
            await sender.close()
    return session
