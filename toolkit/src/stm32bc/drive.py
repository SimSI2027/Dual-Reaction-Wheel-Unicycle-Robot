"""Keyboard controller (``stm32bc drive``). Transmits only through ``transmit.Sender``.

The bike's firmware has no timeout, so this loop owns safety (docs/guides/safety.md, Phase 4):

- a movement frame is sent only while arrow keys are held, and resent every ``RESEND`` s;
- releasing every key, or no key report for ``INPUT_TIMEOUT`` s, sends stop;
- Space sends stop and ignores the arrows until every key has been released;
- a BLE error, stale telemetry or a watchdog trip ends the session, stop first;
- every exit (Esc, Ctrl+C, error) sends stop before the connection is closed.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable

from .transmit import LIVE_MAX_AGE, Family, Refused, Sender

INPUT_TIMEOUT = 0.3
RESEND = 0.2
TICK = 0.02
WRITE_TIMEOUT = 0.5
ARROWS = frozenset({"up", "down", "left", "right"})
VIRTUAL_KEYS = {
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
    "space": 0x20,
    "esc": 0x1B,
}
# (drive, turn): +1 = forward / left. Every value is a whitelisted frame name.
ACTION_FOR = {
    (0, 0): "stop",
    (1, 0): "forward_slow",
    (-1, 0): "back_slow",
    (0, 1): "steer_left",
    (0, -1): "steer_right",
    (1, 1): "forward_left",
    (1, -1): "forward_right",
    (-1, 1): "back_left",
    (-1, -1): "back_right",
}


def action_for(keys: set[str]) -> str:
    """The frame name for the keys held now. Opposite arrows cancel; Space wins."""
    if keys & {"space", "esc"}:
        return "stop"
    drive = ("up" in keys) - ("down" in keys)
    turn = ("left" in keys) - ("right" in keys)
    return ACTION_FOR[drive, turn]


def windows_key_reader(
    codes: dict[str, int] = VIRTUAL_KEYS, unfocused: frozenset | None = frozenset()
) -> Callable[[], set[str] | None]:
    """Keys physically held down, only while the window that started us has the focus.

    A terminal reports key presses but not releases, so the state is asked from Windows.
    ``unfocused`` is what another window in front reads as (None: no report).
    """
    import ctypes

    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = ctypes.c_void_p
    window = user32.GetForegroundWindow()

    def read() -> set[str] | None:
        if user32.GetForegroundWindow() != window:
            return None if unfocused is None else set(unfocused)
        held = user32.GetAsyncKeyState
        return {name for name, code in codes.items() if held(code) & 0x8000}

    return read


async def _control(
    sender: Sender,
    read_keys: Callable[[], set[str] | None],
    status: Callable[[Sender, str, str], None],
) -> str:
    """Run until Esc or a fault. Returns why it ended; the caller sends the final stop."""
    now = asyncio.get_running_loop().time
    keys: set[str] = set()
    seen = now()
    current = None
    last_send = 0.0
    locked = True  # arrows are ignored until every key has been seen released
    note = ""
    while True:
        report = read_keys()
        if report is not None:
            keys, seen = set(report), now()
        elif now() - seen > INPUT_TIMEOUT:
            keys = set()
        if sender.trip:
            return f"watchdog: {sender.trip}"
        if not sender.telemetry.live(LIVE_MAX_AGE):
            return f"telemetry stopped ({sender.telemetry.age():.2f} s since the last frame)"
        if "esc" in keys:
            return "quit"
        if "space" in keys:
            locked, note = True, "Space: stopped"
        elif not keys & ARROWS:
            locked = False
        action = "stop" if locked else action_for(keys)
        if action != "stop":
            try:
                sender.check()
                note = ""
            except Refused as refused:
                locked, action, note = True, "stop", f"stopped: {refused}"
        if action != current or now() - last_send >= RESEND:
            why = "key" if action != current else "resend"
            last_send = now()
            await asyncio.wait_for(sender.drive(action, why), WRITE_TIMEOUT)
            current = action
        status(sender, action, note)
        await asyncio.sleep(TICK)


async def run_drive(
    address: str,
    family: Family,
    read_keys: Callable[[], set[str] | None],
    *,
    floor: bool = False,
    timeout: float = 5.0,
    log: Callable[[dict], None] | None = None,
    status: Callable[[Sender, str, str], None] | None = None,
    client_factory=None,
) -> dict:
    """Connect, record the baseline, drive from the keyboard, stop, disconnect.

    ``floor`` allows movement only while the bike is upright; otherwise only on its side.
    """
    missing = set(ACTION_FOR.values()) - set(family.frames)
    if missing:
        raise ValueError(f"family {family.id!r} has no frame for {sorted(missing)}")
    if client_factory is None:
        from bleak import BleakClient as client_factory
    session: dict = {"reason": "interrupted", "stop_confirmed": False}
    async with client_factory(address) as client:
        sender = Sender(client, family, upright=floor, log=log)
        try:
            await sender.start(timeout)
            if not floor and sender.baseline["posture"] != "side":
                raise Refused(
                    "THE BIKE IS STANDING UP. Lay it flat on its side, then run this again."
                )
            session["reason"] = await _control(sender, read_keys, status or (lambda *_: None))
        except Refused as refused:
            session["reason"] = str(refused)
        except Exception as error:  # BLE errors come in many types; all end in a stop
            session["reason"] = f"Bluetooth error: {type(error).__name__}: {error}"
        finally:
            session["stop_confirmed"] = await sender.stop_now("closing")
            session.update(
                sent=sender.sent,
                baseline=(sender.baseline or {}).get("tuning"),
                final_tuning=sender.telemetry.tuning(),
                battery=sender.telemetry.battery,
            )
            await sender.close()
    return session
