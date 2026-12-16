"""Transmit path for the dual-reaction-wheel unicycle: the ONLY code that writes to that robot.

Separate from the bike's ``transmit.py`` on purpose: nothing the bike may receive can reach the
unicycle through here, and the reverse. Enforced here (see docs/devices/unicycle/safety.md):

- ``uni send`` and ``uni check`` know three frames: the stop key, the released joystick and the
  page key, which only changes the gains the status line shows (read from the robot's own
  program). Their bytes are fixed here,
  and the profile (protocol/devices/unicycle.yaml) must list exactly the same bytes. Any other
  name or byte is refused when the profile is loaded, so the other keys and parameter frames
  cannot be added by editing the file. No method accepts raw bytes;
- the start key and the eight joystick directions are a second fixed table, ``SUPERVISED``. Only
  ``uni drive --supervised`` (uni_drive.py) sends them; ``UniSender.send`` refuses them;
- parameter frames change one gain of ``GAINS`` at a time, RAM only, at most 20 % per step and
  within half to one and a half times the factory value (owner's standing approval 2026-12-13,
  docs/devices/unicycle/tuning-plan.md). Only ``uni tune`` (``UniTuner``) builds and sends them,
  from the values the robot shows at that moment, and both links check the bytes again;
- one target: characteristic FFE1 (the module's data channel), written with response. FFE2 is
  never written;
- a frame is sent only while the robot's own status line is arriving (which also proves that the
  connected device is the unicycle), and only once: no repeats and no automatic retry;
- all but the stop key also need the robot lying down with all wheels still;
- watchdog: a wheel that starts to turn, a change of angle, a change of gains that no page key
  explains, or lost telemetry trips the session. After that nothing is sent. The power switch is
  the only dependable stop.
"""

from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType

import yaml

from .ports import is_com_port, list_com_ports
from .safety import ListenOnlyPort
from .unicycle import GAIN_PAGES, STATUS_CHAR, UniTelemetry, angle_change

UNI_COMMAND_CHAR = "0000ffe1-0000-1000-8000-00805f9b34fb"
LIVE_MAX_AGE = 0.6  # three status lines; the longest gap seen on the robot was 0.24 s
LOST_AFTER = 1.5  # while watching after a send; single lines do get lost
WRITE_TIMEOUT = 2.0
MIN_GAP = 0.2  # seconds between two frames
BYTE_GAP = 0.02  # seconds between the bytes of a frame on a COM port
CHECK = ("page",) * len(GAIN_PAGES)  # once round, back to the first page
SPP_BAUD = 9600  # the module's UART side; Windows ignores it on a Bluetooth port
BASELINE_LINES = 5
MAX_ANGLE_DRIFT = 5.0  # degrees the robot may shift while it lies there
CONFIDENCE = ("low", "medium", "high")


class ProfileError(ValueError):
    """The profile's transmit list is malformed or lists anything but the approved frames."""


class Refused(Exception):
    """A safety gate refused the frame. Nothing was sent for it."""


@dataclass(frozen=True)
class UniFrame:
    action: str
    data: bytes


# Adding a frame here needs the owner's approval and a change to the rules in CLAUDE.md.
APPROVED = MappingProxyType(
    {
        "stop": UniFrame("stop", b"\x79\x62\x02\x0a\x0d"),  # key 2: stop balancing
        "neutral": UniFrame("neutral", b"\x79\x64\xff\xff\x0a\x0d"),  # angle 510: released
        "page": UniFrame("page", b"\x79\x62\x08\x0a\x0d"),  # key 8: next page of gains to show
    }
)

# Start and movement: only in a supervised run (owner's work order U4, 2026-12-13).
SUPERVISED = MappingProxyType(
    {
        "start": UniFrame("start", b"\x79\x62\x01\x0a\x0d"),  # key 1
        "forward": UniFrame("forward", b"\x79\x64\xff\x0f\x0a\x0d"),
        "back": UniFrame("back", b"\x79\x64\x5a\x00\x0a\x0d"),
        "spin_left": UniFrame("spin_left", b"\x79\x64\xb4\x00\x0a\x0d"),
        "spin_right": UniFrame("spin_right", b"\x79\x64\x01\x00\x0a\x0d"),
        "forward_left": UniFrame("forward_left", b"\x79\x64\xdf\x00\x0a\x0d"),
        "forward_right": UniFrame("forward_right", b"\x79\x64\xff\x3b\x0a\x0d"),
        "back_left": UniFrame("back_left", b"\x79\x64\x86\x00\x0a\x0d"),
        "back_right": UniFrame("back_right", b"\x79\x64\x2b\x00\x0a\x0d"),
    }
)


@dataclass(frozen=True)
class Tuning:
    """One parameter frame, and what its settings page must show before and after it."""

    frame: UniFrame
    page: int
    before: tuple[int, ...]
    after: tuple[int, ...]


# The balance gains `uni tune` may change: page (index in GAIN_PAGES) and place in it. Not here:
# the two heading gains (heading mode is never used) and the zeros (the firmware ignores a
# parameter frame while page 4 is shown).
GAINS = MappingProxyType(
    {
        "roll_p": (0, 0),
        "roll_i": (0, 1),
        "roll_d": (0, 2),
        "turn_p": (0, 3),
        "turn_i": (0, 4),
        "turn_d": (1, 0),
        "wheel_p": (1, 1),
        "wheel_i": (1, 2),
        "pitch_p": (1, 3),
        "pitch_i": (1, 4),
        "pitch_d": (2, 0),
        "drive_p": (2, 1),
        "drive_i": (2, 2),
    }
)
MAX_STEP = 0.20  # owner's standing approval, 2026-12-13
ENVELOPE = (0.5, 1.5)  # of the factory value, however many steps were made
MAX_FRAME = 49  # bytes; the firmware's buffer has 50 entries and no limit check


def page_of(gains: tuple[int, ...]) -> int | None:
    """Which settings page these values are, also when approved gains on it were changed."""
    for page, factory in enumerate(GAIN_PAGES):
        for slot, (value, normal) in enumerate(zip(gains, factory, strict=True)):
            low, high = (f * normal for f in ENVELOPE)
            free = (page, slot) in GAINS.values()
            if not (low <= value <= high if free else value == normal):
                break
        else:
            return page
    return None


def _parameter_bytes(values: tuple[int, ...]) -> bytes:
    """AA AF, five lengths, the five values in ASCII digits, 0A 0D."""
    digits = [str(v).encode("ascii") for v in values]
    return b"\xaa\xaf" + bytes(map(len, digits)) + b"".join(digits) + b"\x0a\x0d"


def tuning_step(gain: str, value: int, shown: tuple[int, ...]) -> Tuning:
    """The frame that changes one gain on the page ``shown``, or Refused."""
    if gain not in GAINS:
        raise Refused(f"{gain!r} is not a gain that may be changed")
    page, slot = GAINS[gain]
    if page_of(shown) != page:
        raise Refused(f"page {page + 1} is not shown: {shown}")
    if type(value) is not int:
        raise Refused("a gain is a whole number")
    old, factory = shown[slot], GAIN_PAGES[page][slot]
    if value == old:
        raise Refused(f"{gain} is {old} already")
    low, high = (f * factory for f in ENVELOPE)
    if not low <= value <= high:
        raise Refused(f"{gain} {value} is outside {low:g} to {high:g}")
    # One step back to the factory value undoes one step away from it, so it counts the same.
    base = factory if value == factory else old
    if abs(value - old) > MAX_STEP * base + 1e-9:
        raise Refused(f"{gain} {old} -> {value} is more than {MAX_STEP:.0%} in one step")
    after = (*shown[:slot], value, *shown[slot + 1 :])
    return Tuning(UniFrame("tune", _parameter_bytes(after)), page, shown, after)


def _is_tuning(frame: UniFrame) -> bool:
    """Checked again at the link, from the bytes: a whole frame with one page of allowed values."""
    data = frame.data
    if frame.action != "tune" or not 9 <= len(data) <= MAX_FRAME or data[:2] != b"\xaa\xaf":
        return False
    values, at = [], 7
    for length in data[2:7]:
        digits = data[at : at + length]
        if len(digits) != length or not digits.isdigit():
            return False
        values.append(int(digits))
        at += length
    return page_of(tuple(values)) in (0, 1, 2) and data == _parameter_bytes(tuple(values))


def load_frames(path: Path) -> dict[str, UniFrame]:
    """The frames that are both approved here and listed, byte for byte, in the profile."""
    doc = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    listed = doc.get("transmit") if isinstance(doc, dict) else None
    if not isinstance(listed, dict) or not listed:
        raise ProfileError("profile: transmit must map action names to frames")
    frames = {}
    for action, entry in listed.items():
        if action not in APPROVED:
            raise ProfileError(f"transmit.{action}: not an approved action {sorted(APPROVED)}")
        if not isinstance(entry, dict) or set(entry) != {"hex", "source", "confidence"}:
            raise ProfileError(f"transmit.{action}: needs exactly hex, source and confidence")
        if entry["confidence"] not in CONFIDENCE:
            raise ProfileError(f"transmit.{action}: confidence must be one of {CONFIDENCE}")
        try:
            data = bytes.fromhex(entry["hex"])
        except (TypeError, ValueError):
            raise ProfileError(f"transmit.{action}: hex must be quoted hex text") from None
        if data != APPROVED[action].data:
            raise ProfileError(f"transmit.{action}: bytes differ from the approved frame")
        frames[action] = APPROVED[action]
    return frames


class BleLink:
    """The module's BLE side: status on FFE1, writes to FFE1 with response."""

    def __init__(self, client) -> None:
        self._client = client

    @property
    def max_frame(self) -> int:
        """What fits in one write. A parameter frame must never be cut."""
        return getattr(self._client, "mtu_size", 23) - 3

    async def open(self, on_data: Callable[[bytes], None]) -> dict:
        char = self._client.services.get_characteristic(UNI_COMMAND_CHAR)
        if char is None or not {"write", "notify"} <= set(char.properties):
            raise Refused("characteristic FFE1 is missing or lacks write/notify: not the unicycle")
        await self._client.start_notify(STATUS_CHAR, lambda _sender, data: on_data(bytes(data)))
        return {"link": "ble", "properties": list(char.properties)}

    async def transmit(self, frame: UniFrame) -> None:
        if frame.action == "tune" and (not _is_tuning(frame) or len(frame.data) > self.max_frame):
            raise Refused("not an approved parameter frame, or too long for one BLE packet")
        await self._client.write_gatt_char(UNI_COMMAND_CHAR, frame.data, response=True)

    async def close(self) -> None:
        try:
            await self._client.stop_notify(STATUS_CHAR)
        except Exception:  # the link may already be gone
            pass


class SppPort(ListenOnlyPort):
    """The paired module's outgoing COM port. ListenOnlyPort opens it, with DTR/RTS off first."""

    def __init__(self, *args, **options) -> None:
        super().__init__(*args, **options)
        self._whole_frame = threading.Lock()

    def transmit(self, frame: UniFrame) -> None:
        listed = APPROVED.get(frame.action) or SUPERVISED.get(frame.action)
        if frame is not listed and not _is_tuning(frame):
            raise Refused(f"{frame.action!r} is not an approved frame")
        # Ctrl+C cancels the caller, not this thread. A stop must wait for the last byte of the
        # frame under way: mixed or cut frames can lock the robot's parser.
        with self._whole_frame:
            self._handle.write_timeout = WRITE_TIMEOUT
            for i in range(len(frame.data)):  # one byte at a time, as the vendor's app does
                self._handle.write(frame.data[i : i + 1])
                time.sleep(BYTE_GAP)


def require_spp_port(port: str, ports: list[dict] | None = None) -> None:
    """Only an outgoing Bluetooth port may be written to: never USB (that hangs the bike)."""
    known = {p["device"].upper(): p["kind"] for p in (list_com_ports() if ports is None else ports)}
    kind = known.get(port.upper(), "missing")
    if kind != "bluetooth-outgoing":
        raise ValueError(f"{port} is {kind}, not an outgoing Bluetooth port")


class SppLink:
    """Classic Bluetooth (SPP) through the COM port Windows made for the paired module."""

    def __init__(self, port: str, port_factory: Callable = SppPort) -> None:
        self._name, self._factory = port, port_factory
        self._port = self._task = None
        self._closing = False

    async def open(self, on_data: Callable[[bytes], None]) -> dict:
        self._port = await asyncio.to_thread(self._factory, self._name, SPP_BAUD)
        self._task = asyncio.create_task(self._pump(on_data))
        return {"link": "spp", "lines": self._port.line_state}

    async def _pump(self, on_data: Callable[[bytes], None]) -> None:
        while not self._closing:  # an error ends this; the telemetry then goes stale and trips
            data = await asyncio.to_thread(self._port.read)
            if data:
                on_data(data)

    async def transmit(self, frame: UniFrame) -> None:
        await asyncio.to_thread(self._port.transmit, frame)

    async def close(self) -> None:
        self._closing = True
        if self._task:
            await asyncio.gather(self._task, return_exceptions=True)
        if self._port:
            await asyncio.to_thread(self._port.close)


class UniSender:
    """One connected session that may send the approved frames."""

    def __init__(
        self,
        link,
        frames: dict[str, UniFrame],
        *,
        log: Callable[[dict], None] | None = None,
        echo: Callable[[str], None] | None = None,
        poll: float = 0.02,
    ) -> None:
        loop = asyncio.get_running_loop()
        self._link = link
        self._frames = frames
        self._log = log or (lambda event: None)
        self._echo = echo or (lambda text: None)
        self._poll = poll
        self._now = loop.time
        self._t0 = loop.time()
        self.telemetry = UniTelemetry(loop.time)
        self.baseline: dict | None = None
        self.trip: str | None = None
        self.sent = 0
        self._last_tx = float("-inf")
        self._ref = None  # reading the watchdog compares with
        self._ref_still = False
        self._page_due = False  # a frame that changes the gains was sent, no change seen yet
        self._target: tuple[int, ...] | None = None  # the only change allowed; None: any page

    def _event(self, **event) -> None:
        self._log({"t": round(self._now() - self._t0, 3), **event})

    def _trip(self, reason: str) -> None:
        if self.trip is None:
            self.trip = reason
            self._event(event="trip", reason=reason)
            self._echo(f"WATCHDOG TRIP: {reason}")

    def _on_data(self, packet: bytes) -> None:
        lines = self.telemetry.feed(packet)
        self._event(dir="rx", hex=packet.hex(" "), decoded=lines)
        if lines and self._ref is not None:
            self._watch()

    def _watch(self) -> None:
        now, ref = self.telemetry.latest, self._ref
        if self._ref_still and not self.telemetry.still:
            wheels = (now.encoder_a, now.encoder_b, now.encoder_c)
            self._trip(f"a wheel started to turn {wheels}")
        if now.gains != ref.gains:
            if self._page_due and self._target in (None, now.gains):  # the answer, once
                self._page_due = False
                self._ref = replace(ref, gains=now.gains)
                self._event(event="page", gains=list(now.gains))
            else:
                self._trip(f"gains changed {ref.gains} -> {now.gains}")
        if self._ref_still:  # a running robot moves; only one at rest must hold its angles
            for name in ("roll", "pitch"):
                old, new = getattr(ref, name), getattr(now, name)
                if abs(angle_change(new, old)) > MAX_ANGLE_DRIFT:
                    self._trip(f"the robot moved: {name} {old} -> {new}")

    async def start(self, timeout: float = 6.0) -> dict:
        """Open the link and record a baseline from the robot's own status line."""
        self._event(event="connected", **await self._link.open(self._on_data))
        deadline = self._now() + timeout
        while self.telemetry.count < BASELINE_LINES or not self.telemetry.live(LIVE_MAX_AGE):
            if self._now() > deadline:
                raise Refused(f"no live unicycle status line within {timeout:g} s")
            await asyncio.sleep(self._poll)
        latest = self.telemetry.latest
        self.baseline = {
            **self.telemetry.window(self._t0, self._now()),
            "gains": list(latest.gains),
            "state": self.telemetry.state,
        }
        self._ref, self._ref_still = latest, self.telemetry.still
        self._event(event="baseline", **self.baseline)
        return self.baseline

    def _gate(self, action: str) -> None:
        if self.trip:
            raise Refused(f"session tripped earlier: {self.trip}")
        if self.baseline is None:
            raise Refused("no telemetry baseline recorded yet")
        if not self.telemetry.live(LIVE_MAX_AGE):
            raise Refused(f"telemetry not live (last line {self.telemetry.age():.2f} s ago)")
        # The stop key is allowed in any state: withholding a stop is less safe.
        if action != "stop" and not (self.telemetry.still and self.telemetry.lying):
            raise Refused(f"robot is not lying down with its wheels still ({self.telemetry.state})")

    async def send(self, action: str, settle: float = 3.0) -> dict:
        """Send one approved frame once, then watch the telemetry for ``settle`` seconds."""
        frame = self._frames.get(action)
        if frame is None or frame is not APPROVED.get(action):
            raise Refused(f"{action!r} is not an approved frame")
        self._gate(action)
        return await self._send(frame, settle, changes=action == "page")

    async def _send(self, frame: UniFrame, settle: float, *, changes=False, target=None) -> dict:
        """Write one frame the caller has checked. ``changes``: the gains shown may change once."""
        action = frame.action
        while self._now() < self._last_tx + MIN_GAP:  # one sleep can wake up early on Windows
            await asyncio.sleep(self._poll)
        start = self._last_tx = self._now()
        result = {"action": action, "hex": frame.data.hex(" "), "accepted": False}
        self._event(dir="tx", hex=frame.data.hex(" "), action=action)
        self._echo(f"TX  {action}  {frame.data.hex(' ')}")
        self.sent += 1
        gains = self._ref.gains
        self._page_due, self._target = changes, target
        try:
            await asyncio.wait_for(self._link.transmit(frame), WRITE_TIMEOUT)
        except Exception as error:
            self._event(event="tx_error", action=action, error=f"{type(error).__name__}: {error}")
            self._trip(f"write not accepted ({type(error).__name__})")
            return result
        written = self._now()
        result.update(accepted=True, write_ms=round((written - start) * 1000))
        self._event(event="tx_ok", action=action, write_ms=result["write_ms"])
        while self._now() < written + settle and not self.trip:
            if not self.telemetry.live(LOST_AFTER):
                self._trip(f"telemetry stopped ({self.telemetry.age():.2f} s since the last line)")
            await asyncio.sleep(self._poll)
        result["after"] = self.telemetry.window(written, self._now())
        if not self.trip and not result["after"]["n"]:
            self._trip("no status line after the frame")
        result["state"] = self.telemetry.state
        result["gains"] = [list(gains), list(self._ref.gains)]  # before and after
        result["answered"] = changes and not self._page_due
        self._page_due, self._target = False, None
        self._event(event="result", **result)
        return result

    async def close(self) -> None:
        await self._link.close()


class UniTuner(UniSender):
    """A link session that may change one gain (``GAINS``), and step through the pages."""

    def __init__(self, link, **options) -> None:
        super().__init__(link, {"page": APPROVED["page"]}, **options)
        self.results: list[dict] = []

    async def _go_to(self, page: int, settle: float) -> None:
        while (shown := page_of(self._ref.gains)) != page:
            expected = (shown + 1) % len(GAIN_PAGES)
            result = await self.send("page", settle)
            self.results.append(result)
            if self.trip is None and page_of(self._ref.gains) != expected:
                self._trip(f"page key: expected page {expected + 1}, got {self._ref.gains}")
            if self.trip:
                return

    async def tune(self, gain: str, value: int, settle: float = 2.0) -> bool:
        """Go to the gain's page, send the frame once, read it back, return to page 1."""
        if gain not in GAINS:
            raise Refused(f"{gain!r} is not a gain that may be changed")
        self._gate("tune")
        if page_of(self._ref.gains) is None:
            raise Refused(f"unknown gains {self._ref.gains}: switch the robot off and on first")
        await self._go_to(GAINS[gain][0], settle)
        if self.trip:
            return False
        try:
            step = tuning_step(gain, value, self._ref.gains)
            if len(step.frame.data) > getattr(self._link, "max_frame", MAX_FRAME):
                raise Refused("the frame does not fit in one BLE packet")
        except Refused:
            await self._go_to(0, settle)
            raise
        self._gate("tune")
        result = await self._send(step.frame, settle, changes=True, target=step.after)
        self.results.append(result)
        if self.trip is None and not result["answered"]:
            # The parser may still wait for the end of the frame: another byte could do harm.
            self._trip("the robot did not take the parameter frame")
        if self.trip:
            return False
        await self._go_to(0, settle)  # the app arms only with a page it knows
        return self.trip is None


@asynccontextmanager
async def open_link(address: str, client_factory=None, port_factory=SppPort, ports=None):
    """``address`` is a COM port (classic Bluetooth) or a BLE address."""
    if is_com_port(address):
        require_spp_port(address, ports)
        yield SppLink(address, port_factory)
        return
    if client_factory is None:
        from bleak import BleakClient as client_factory
    async with client_factory(address) as client:
        yield BleLink(client)


def proven(session: dict) -> bool:
    """The firmware answered every page key, and the last one led back to the first page."""
    results = session["results"]
    return (
        session["actions"] == CHECK
        and not session["trip"]
        and len(results) == len(CHECK)
        and all(r.get("answered") for r in results)
        and results[-1]["gains"][1] == results[0]["gains"][0]
    )


async def run_uni_send(
    address: str,
    actions: str | tuple[str, ...],
    frames: dict[str, UniFrame],
    *,
    settle: float = 3.0,
    timeout: float = 6.0,
    log: Callable[[dict], None] | None = None,
    echo: Callable[[str], None] | None = None,
    **link_options,
) -> dict:
    """Connect, record the baseline, send each action once and watch, disconnect."""
    actions = (actions,) if isinstance(actions, str) else actions
    session: dict = {"actions": actions, "baseline": None, "results": [], "refused": None}
    async with open_link(address, **link_options) as link:
        sender = UniSender(link, frames, log=log, echo=echo)
        try:
            session["baseline"] = await sender.start(timeout)
            for action in actions:
                session["results"].append(await sender.send(action, settle))
                if sender.trip:
                    break
        except Refused as refused:
            session["refused"] = str(refused)
            sender._event(event="refused", reason=str(refused))
        finally:
            session.update(trip=sender.trip, sent=sender.sent)
            await sender.close()
    return session


async def run_uni_tune(
    address: str,
    gain: str,
    value: int,
    *,
    settle: float = 2.0,
    timeout: float = 6.0,
    log: Callable[[dict], None] | None = None,
    echo: Callable[[str], None] | None = None,
    **link_options,
) -> dict:
    """Connect, change one gain once with a read-back, disconnect."""
    session: dict = {"action": f"{gain} {value}", "baseline": None, "refused": None, "done": False}
    async with open_link(address, **link_options) as link:
        tuner = UniTuner(link, log=log, echo=echo)
        try:
            session["baseline"] = await tuner.start(timeout)
            session["done"] = await tuner.tune(gain, value, settle)
        except Refused as refused:
            session["refused"] = str(refused)
            tuner._event(event="refused", reason=str(refused))
        finally:
            session.update(trip=tuner.trip, sent=tuner.sent, results=tuner.results)
            await tuner.close()
    return session
