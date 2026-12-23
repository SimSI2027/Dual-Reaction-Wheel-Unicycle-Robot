# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Reads the fast data of the open firmware's Bluetooth link: runs recorded without the USB cable (firmware-spec 02-protocol, PR-19; from 2.0.4).

The link carries the status lines as ever, and between them frames of 13 bytes: a start byte with its top bit set (no byte of a status line has
it), 88 bits of values, and the CRC-8 (polynomial 0x07) of the 12 bytes before it. Values are packed first value first, highest bit first.

    start byte  1 k k c c c c c    k: 0 data at 50 a second, 1 data at 25 a second, 2 state, 3 the law (from 2.1.1);  c: data: (tick / 4 or / 8) modulo 32
    data        roll 12, pitch 12 (0.01 deg, signed, as they were in that tick), heading 14 (0.01 deg modulo 163.84),
                reaction wheel A 10, B 10 (quarter units, signed: the mean since the frame before), drive wheel 9 (quarter counts a tick, the mean),
                command A 7, B 7 (56 PWM, signed, the mean), drive command 7 (96 PWM)
    state       tick 24, mode 3, reason 6, battery 12 (0.01 V), heading 18 (0.1 deg, signed), balance point roll 11, pitch 11 (0.01 deg, signed),
                late sensor samples since the last state frame 3 (7: seven or more)
    law         what the control law learned and is about, in every other state frame's place (from 2.1.1; LAW below, PHASES for the first field):
                phase 4, asked 4 (8 a turn by angle, 4 by key, 2 a drive is steered, 1 the hold's own burst), s in the phase 6 (0.1 s), sweeps of this turn 3,
                heading still to go 12 (0.1 deg, signed), A + B as planned 8 (units, signed), the drive's planned speed 8 (0.1 counts a tick, signed),
                grip 8 (1/80), creep 7 (1/40), cost of a stop 6 (0.03), gentle 4 (1/15), drive motor's strength 6 (0.5 + 0.01), steering 7 (0.1), tyre 5 (0.1)

    split(stream) -> frames, text      the frames of a byte stream and what is left: the status lines
    rows(frames)  -> list of rows      one per data frame, with its tick and the heading in full
    law(frames)   -> list of rows      one per law frame, with the tick of the data frame before it

Standard library only. Nothing here talks to a robot.
"""

from __future__ import annotations

SIZE = 13
TICK = 0.005
DATA = (("roll", 12, True, 0.01), ("pitch", 12, True, 0.01), ("heading_part", 14, False, 0.01), ("fly_a", 10, True, 0.25), ("fly_b", 10, True, 0.25),
        ("drive", 9, True, 0.25), ("pwm_a", 7, True, 56), ("pwm_b", 7, True, 56), ("pwm_c", 7, True, 96))
STATE = (("tick", 24, False, 1), ("mode", 3, False, 1), ("reason", 6, False, 1), ("battery_v", 12, False, 0.01), ("heading", 18, True, 0.1),
         ("est_roll", 11, True, 0.01), ("est_pitch", 11, True, 0.01), ("late", 3, False, 1))
LAW = (("phase", 4, False, 1), ("asked", 4, False, 1), ("phase_s", 6, False, 0.1), ("sweeps", 3, False, 1), ("to_go", 12, True, 0.1), ("plan_common", 8, True, 1),
       ("plan_speed", 8, True, 0.1), ("grip", 8, False, 0.0125), ("creep", 7, False, 0.025), ("stop_cost", 6, False, 0.03), ("gentle", 4, False, 1 / 15),
       ("strength", 6, False, 0.01), ("steering", 7, False, 0.1), ("tyre", 5, False, 0.1))
PHASES = ("holding", "burst", "coasting", "burst let down", "planning", "winding up", "sweeping", "easing", "letting down", "last degrees")
EVERY = {0: 4, 1: 8}            # ticks between two data frames, by kind
ROUND = 163.84                  # deg: what the heading of a data frame is counted modulo
assert sum(f[1] for f in DATA) == sum(f[1] for f in STATE) == sum(f[1] for f in LAW) == 8 * (SIZE - 2)


def crc8(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc << 1 ^ 0x07 if crc & 0x80 else crc << 1) & 0xFF
    return crc


def decode(frame: bytes) -> dict | None:
    """One frame as a dict, or None if it is none (length, start byte, kind or CRC)."""
    if len(frame) != SIZE or not frame[0] & 0x80 or crc8(frame[:-1]) != frame[-1]:
        return None
    kind = frame[0] >> 5 & 3
    out = {"kind": "law"} if kind == 3 else {"kind": "state"} if kind == 2 else {"kind": "data", "every": EVERY[kind], "count": frame[0] & 31}
    left, value = 8 * (SIZE - 2), int.from_bytes(frame[1:-1], "big")
    for name, bits, signed, scale in LAW if kind == 3 else STATE if kind == 2 else DATA:
        left -= bits
        x = value >> left & (1 << bits) - 1
        if signed and x >> bits - 1:
            x -= 1 << bits
        out[name] = x if scale == 1 else round(x * scale, 4 if kind == 3 else 2)
    if kind == 3:
        out["strength"] = round(out["strength"] + 0.5, 2)
    return out


def split(stream: bytes) -> tuple[list[dict], bytes, int]:
    """(the frames in order, the bytes that belong to no frame, how many start bytes began no whole frame). A frame cut off at the end is left out."""
    frames, text, bad, at = [], bytearray(), 0, 0
    while at < len(stream):
        if not stream[at] & 0x80:
            text.append(stream[at])
            at += 1
            continue
        frame = decode(stream[at:at + SIZE])
        if frame is None:
            bad += at + SIZE <= len(stream)
            at += 1
            continue
        frames.append(frame)
        at += SIZE
    return frames, bytes(text), bad


def rows(frames: list[dict]) -> list[dict]:
    """The data frames as rows: tick (since power-on), t (s, the same), heading in full (deg), and the frame's own values. A data frame before
    the first state frame has no time and is left out. `gap`: frames that are missing just before this one."""
    out, base, from_base, last, heading, anchor = [], None, False, None, None, None
    for f in frames:
        if f["kind"] == "state":
            base, from_base, anchor = f["tick"], True, f["heading"]
            continue
        if base is None or f["kind"] != "data":  # a law frame (2.1.1) carries no time: law() places it
            continue
        every = f["every"]
        if from_base or last is None or last[0] != every:
            first = -(-base // every)                             # the first frame that can follow this state frame
            step = first + (f["count"] - first) % 32
        else:
            step = last[1] + ((f["count"] - last[1]) % 32 or 32)
        gap = step - last[1] - 1 if last is not None and last[0] == every and step > last[1] else 0
        last, from_base = (every, step), False
        near = anchor if anchor is not None else heading if heading is not None else f["heading_part"]
        heading = round(f["heading_part"] + ROUND * round((near - f["heading_part"]) / ROUND), 2)
        anchor = None
        out.append({"tick": step * every, "t": round(step * every * TICK, 3), "every": every, "gap": gap, "heading": heading,
                    **{k: f[k] for k in ("roll", "pitch", "fly_a", "fly_b", "drive", "pwm_a", "pwm_b", "pwm_c")}})
    return out


def law(frames: list[dict]) -> list[dict]:
    """The law frames as rows (from 2.1.1): tick and t of the data frame just before each (the frame itself carries no time; it was made within the
    4 or 8 ticks after that), the phase by its name, and the frame's own values. One before the first placed data frame is left out."""
    out, placed = [], {id(f): r for f, r in zip([f for f in frames if f["kind"] == "data"][-len(rows(frames)):], rows(frames))} if frames else {}
    last = None
    for f in frames:
        if f["kind"] == "data":
            last = placed.get(id(f), last)
        elif f["kind"] == "law" and last is not None:
            out.append({"tick": last["tick"], "t": last["t"], "phase_name": PHASES[f["phase"]] if f["phase"] < len(PHASES) else str(f["phase"]),
                        **{k: v for k, v in f.items() if k != "kind"}})
    return out
