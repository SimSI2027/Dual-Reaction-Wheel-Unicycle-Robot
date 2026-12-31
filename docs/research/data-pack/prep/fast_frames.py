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

From 2.3.0 the same link carries two more things, in frames of the same size whose start bytes no fast data has (kind 2 with a count that is not 0):
    0xC4 note   tick 24, what 4 (NOTES), turning law 4, driving law 4, two values 16 each (signed), from 3.1.0 the upper 4 bits of "what": something the law tells the app once
    the black box (PR-22), fetched after a run with command 62: for each slot
    0xC1 slot   slot 4, kind 4 (BOX_KINDS), the law variant it was made with 4, records 12, tick of its newest record 24, records before what set it off 12,
                why the motors went off 6, run 8 (counted since power-on), turning law 4, driving law 4
    0xC2 data   frame number modulo 256, then ten bytes of the slot, oldest record first; the last frame is filled up with zeros
    0xC3 end    slot 4, 1 if the fetch ends here 4, data frames 16, CRC-16/CCITT-FALSE of all their ten bytes 16, the slot's bytes 16
    A record is 16 bytes, one a tick, until 3.2.0, and 24 from 3.3.0 on (the three rates and the exact accelerations asked of the wheels); the end of a slot tells
    its bytes, and so which of the two it is (record()).

    split(stream) -> frames, text      the frames of a byte stream and what is left: the status lines
    box(frames)   -> list of slots     the black box's slots that arrived whole, each with its records as rows (tick, t, angles, wheels, commands, the law)
    notes(frames) -> list of rows      what the law told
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
SLOT = (("slot", 4, False, 1), ("box_kind", 4, False, 1), ("variant", 4, False, 1), ("records", 12, False, 1), ("last_tick", 24, False, 1), ("before", 12, False, 1),
        ("reason", 6, False, 1), ("run", 8, False, 1), ("turn_law", 4, False, 1), ("drive_law", 4, False, 1))
END = (("slot", 4, False, 1), ("last", 4, False, 1), ("frames", 16, False, 1), ("crc", 16, False, 1), ("bytes", 16, False, 1))
NOTE = (("tick", 24, False, 1), ("what", 4, False, 1), ("turn_law", 4, False, 1), ("drive_law", 4, False, 1), ("a", 16, True, 1), ("b", 16, True, 1), ("what_high", 4, False, 1))
BOX = {0xC1: ("box_slot", SLOT), 0xC3: ("box_end", END), 0xC4: ("note", NOTE)}
BOX_DATA, RECORD_SIZE, RECORD_SIZE_330, BOX_BYTES = 0xC2, 16, 24, 10
BOX_KINDS = {1: "end", 2: "start", 3: "turn", 4: "bump", 5: "drive", 6: "catch", 7: "link", 8: "fast", 9: "arc", 10: "stop", 11: "push"}   # 8 to 11: 3.3.0
NOTES = {1: "laws chosen", 2: "wall felt", 3: "stands again", 4: "heading let go", 5: "wheels spent",
         6: "place", 7: "faces", 8: "home",     # 2.5.0: cm ahead and left of home; 0.1 deg the body and its course face away from home's direction; mm and 0.1 deg off at home
         9: "gone", 10: "held",                 # 2.7.0: a drive by distance ended: mm rolled, mm beside its line; a touch from the side: 0.1 deg turned, 0.1 deg to go or off
         11: "misfit", 12: "link back",         # 2.8.0: what the filter learnt of the sensor's misfit, 0.01 deg sideways and front to back; 2.9.1: the link was lost for so many 0.1 s and is back
         13: "gyro scale", 14: "belt",
         # 3.1.0 (PR-27): the lab. 15 a slot is over (100 x slot + set, 0.1 of its score); 16 standing (0.1 flips/s, 0.1 deg/s front to back); 17 (0.1 deg/s sideways, 0.1 mm/s rolled);
         # 18 its moves (mm of wheel way in the turn, 0.1 s); 19 the set it keeps; 20 a push (axis 1 to 3, size); 21 the hold's set; 22 the arcs' radius (10 x cm + 1 if taken);
         # 23 a random order (1 lean 0.01 deg, 2 speed 0.1 counts a tick, 3 turn 0.1 deg/s; 0: the round's orders are over)
         15: "lab slot", 16: "lab stand", 17: "lab sway", 18: "lab moves", 19: "lab best", 20: "push", 21: "hold set", 22: "arc radius", 23: "order"}                      # 2.9.3: the gyro's scale this run is flown with, to the left and to the right, in steps of 1/4000 (PR-26)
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


def decode(frame: bytes, wide: bool = False) -> dict | None:
    """One frame as a dict, or None if it is none (length, start byte, kind or CRC). `wide`: the frame is from a firmware 3.7.0 or later,
    whose data frames have roll and pitch in steps of 0.02 deg (to +-40.94; 0.01 deg and +-20.47 before)."""
    if len(frame) != SIZE or not frame[0] & 0x80 or crc8(frame[:-1]) != frame[-1]:
        return None
    kind = frame[0] >> 5 & 3
    if frame[0] == BOX_DATA:
        return {"kind": "box_data", "seq": frame[1], "bytes": frame[2:2 + BOX_BYTES]}
    if frame[0] in BOX:
        name, fields = BOX[frame[0]]
        out, left, value = {"kind": name}, 8 * (SIZE - 2), int.from_bytes(frame[1:-1], "big")
        for field, bits, signed, _ in fields:
            left -= bits
            x = value >> left & (1 << bits) - 1
            out[field] = x - (1 << bits) if signed and x >> bits - 1 else x
        if "what_high" in out:
            out["what"] |= out.pop("what_high") << 4    # 3.1.0: the notes from 16 on
        return out
    if kind == 2 and frame[0] & 31:
        return None             # a start byte that nothing uses yet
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
    if wide and kind < 2:
        out["roll"], out["pitch"] = round(out["roll"] * 2, 2), round(out["pitch"] * 2, 2)
    return out


def split(stream: bytes, wide: bool = False) -> tuple[list[dict], bytes, int]:
    """(the frames in order, the bytes that belong to no frame, how many start bytes began no whole frame). A frame cut off at the end is left out."""
    frames, text, bad, at = [], bytearray(), 0, 0
    while at < len(stream):
        if not stream[at] & 0x80:
            text.append(stream[at])
            at += 1
            continue
        frame = decode(stream[at:at + SIZE], wide)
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


def crc16(data: bytes) -> int:
    """CRC-16/CCITT-FALSE"""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = (crc << 1 ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return crc


def record(raw: bytes, tick: int) -> dict:
    """One record of the black box (16 bytes, from 3.3.0 on 24) as a row. What a record holds only every other tick is None in the others."""
    signed = lambda x, bits: x - (1 << bits) if x >> bits - 1 else x  # noqa: E731
    if len(raw) == RECORD_SIZE_330:
        rates, wants = int.from_bytes(raw[13:18], "big"), int.from_bytes(raw[18:23], "big")
        want_a, want_b = signed(wants >> 27, 13), signed(wants >> 14 & 0x1FFF, 13)
        command = signed(wants & 0x3FFF, 14)
        old = record(raw[:12] + bytes([0, raw[12], 0, raw[23]]), tick)
        return {**old, "pwm_c": command, "want_common": want_a + want_b, "want_opposed": want_a - want_b, "want_a": want_a, "want_b": want_b,
                "roll_rate": signed(rates >> 27, 13) / 10, "pitch_rate": signed(rates >> 14 & 0x1FFF, 13) / 10, "turn_rate": signed(rates >> 1 & 0x1FFF, 13) / 10}
    a, b = signed(raw[6] << 4 | raw[7] >> 4, 12), signed((raw[7] & 15) << 8 | raw[8], 12)
    odd, flags = tick & 1, raw[13]
    return {"tick": tick, "t": round(tick * TICK, 3), "roll": signed(raw[0] << 8 | raw[1], 16) / 100, "pitch": signed(raw[2] << 8 | raw[3], 16) / 100,
            "heading_part": (raw[4] << 8 | raw[5]) / 100, "enc_a": a, "enc_b": b, "fly_a": a / 20, "fly_b": b / 20, "drive": signed(raw[9], 8),
            "pwm_a": 28 * signed(raw[10], 8), "pwm_b": 28 * signed(raw[11], 8), "pwm_c": 48 * signed(raw[12], 8),
            "phase": flags & 15, "bumped": bool(flags & 16), "retreats": bool(flags & 32), "firm": bool(flags & 64), "running": bool(flags & 128),
            "want_common": None if odd else 12 * signed(raw[14], 8), "want_opposed": 12 * signed(raw[14], 8) if odd else None,
            "plan_speed": None if odd else signed(raw[15], 8) / 4, "to_go": signed(raw[15], 8) if odd else None}


def box(frames: list[dict]) -> list[dict]:
    """The black box's slots that arrived whole and sound, in the order they came: each the slot frame's fields, `kind_name`, `whole` (True) and `rows`, one per
    record with its tick (the newest record's is told, the others count back from it) and the heading in full degrees from the slot's first record on.
    A slot with a frame missing or a wrong sum is given too, with `whole` False and no rows: fetch it again."""
    out, slot, data, seqs = [], None, bytearray(), []
    for f in frames:
        if f["kind"] == "box_slot":
            slot, data, seqs = dict(f), bytearray(), []
        elif f["kind"] == "box_data" and slot is not None:
            data += f["bytes"]
            seqs.append(f["seq"])
        elif f["kind"] == "box_end" and slot is not None:
            each = RECORD_SIZE_330 if slot["records"] and f["bytes"] == slot["records"] * RECORD_SIZE_330 else RECORD_SIZE
            size = slot["records"] * each
            whole = (f["slot"] == slot["slot"] and f["frames"] == len(seqs) and seqs == [k & 255 for k in range(len(seqs))] and f["bytes"] == size
                     and len(data) == -(-size // BOX_BYTES) * BOX_BYTES and crc16(bytes(data)) == f["crc"])
            rows, heading = [], None
            if whole:
                first = slot["last_tick"] - slot["records"] + 1
                for k in range(slot["records"]):
                    r = record(bytes(data[k * each:(k + 1) * each]), first + k)
                    near = r["heading_part"] if heading is None else heading
                    heading = round(r["heading_part"] + 655.36 * round((near - r["heading_part"]) / 655.36), 2)
                    rows.append({**r, "heading": heading})
            out.append({**{k: v for k, v in slot.items() if k != "kind"}, "kind_name": BOX_KINDS.get(slot["box_kind"], str(slot["box_kind"])), "whole": whole, "rows": rows})
            slot = None
    return out


def notes(frames: list[dict]) -> list[dict]:
    """What the law told the app (from 2.3.0), in order: tick, t, what by its name, the laws in use, and its two values."""
    return [{"tick": f["tick"], "t": round(f["tick"] * TICK, 3), "what": NOTES.get(f["what"], str(f["what"])), "turn_law": f["turn_law"], "drive_law": f["drive_law"], "a": f["a"], "b": f["b"]}
            for f in frames if f["kind"] == "note"]
