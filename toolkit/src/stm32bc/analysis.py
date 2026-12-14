"""Heuristics for judging received bytes: text or binary, framing, baud plausibility."""

from __future__ import annotations

import math
import re
from collections import Counter

TELEMETRY_LABELS = "ABCDEFGHIJK"
# Format parsed by the vendor App Inventor app: A..B..C ... K<value>;
_APP_FRAME = re.compile("".join(rf"{c}([^A-K;\r\n]{{0,24}})" for c in TELEMETRY_LABELS) + ";")

# Format observed from the bike over BLE: "dx" NUL, then roll*100 (5), gyro (5), wheel (4).
_BIKE_FAST = re.compile(rb"dx\x00([-\d]{5})([-\d]{5})([-\d]{4})")
# About once a second: a 3-letter tag and a 5-character number.
_BIKE_SLOW = re.compile(rb"(bpx|bix|bdx|spx|six|sdx|bat)([-.\d]{5})")
_SLOW_NAMES = {
    b"bpx": "balance_p",
    b"bix": "balance_i",
    b"bdx": "balance_d",
    b"spx": "speed_p",
    b"six": "speed_i",
    b"sdx": "speed_d",
    b"bat": "battery",
}


def parse_bike_telemetry(data: bytes) -> dict[str, list[float]]:
    """Return one numeric series per field. Field meanings: see docs/devices/bike/protocol.md."""
    fields: dict[str, list[float]] = {}
    for match in _BIKE_FAST.finditer(data):
        try:
            roll, gyro, wheel = (int(group) for group in match.groups())
        except ValueError:
            continue
        fields.setdefault("roll_deg", []).append(roll / 100)
        fields.setdefault("gyro_rate", []).append(float(gyro))
        fields.setdefault("wheel", []).append(float(wheel))
    for match in _BIKE_SLOW.finditer(data):
        try:
            value = float(match.group(2))
        except ValueError:
            continue
        fields.setdefault(_SLOW_NAMES[match.group(1)], []).append(value)
    return fields


def printable_ratio(data: bytes) -> float:
    if not data:
        return 0.0
    return sum(32 <= b < 127 or b in (9, 10, 13) for b in data) / len(data)


def entropy(data: bytes) -> float:
    """Shannon entropy in bits per byte (0..8)."""
    if not data:
        return 0.0
    total = len(data)
    return -sum(n / total * math.log2(n / total) for n in Counter(data).values())


def newline_rate(data: bytes) -> float:
    """Line breaks per byte."""
    return data.count(b"\n") / len(data) if data else 0.0


def find_framing(data: bytes, min_count: int = 5) -> dict | None:
    """Find a 2-byte header that recurs at a mostly constant interval."""
    if len(data) < 16:
        return None
    pairs = Counter(data[i : i + 2] for i in range(len(data) - 1))
    best = None
    for header, count in pairs.most_common(40):
        if count < min_count or header in (b"\x00\x00", b"\xff\xff"):
            continue
        positions = [m.start() for m in re.finditer(re.escape(header), data)]
        gaps = Counter(b - a for a, b in zip(positions, positions[1:], strict=False))
        if not gaps:
            continue
        length, hits = gaps.most_common(1)[0]
        regularity = hits / sum(gaps.values())
        if length < 3 or regularity < 0.6:
            continue
        coverage = min(1.0, hits * length / len(data))
        candidate = {
            "header": header.hex(" "),
            "length": length,
            "regularity": round(regularity, 3),
            "coverage": round(coverage, 3),
        }
        if best is None or regularity * coverage > best["regularity"] * best["coverage"]:
            best = candidate
    return best


def parse_app_telemetry(data: bytes) -> list[dict[str, str]]:
    text = data.decode("ascii", errors="replace")
    return [
        dict(zip(TELEMETRY_LABELS, (v.strip(" :=,") for v in m.groups()), strict=True))
        for m in _APP_FRAME.finditer(text)
    ]


def classify(data: bytes) -> str:
    """'silent', 'bike-telemetry', 'app-telemetry', 'text', 'binary-framed' or 'unstructured'."""
    if not data:
        return "silent"
    if _BIKE_FAST.search(data):
        return "bike-telemetry"
    if parse_app_telemetry(data):
        return "app-telemetry"
    if printable_ratio(data) >= 0.9:
        return "text"
    framing = find_framing(data)
    if framing and framing["coverage"] >= 0.5:
        return "binary-framed"
    return "unstructured"


def analyse(data: bytes) -> dict:
    framing = find_framing(data)
    common = Counter(data).most_common(1)
    return {
        "bytes": len(data),
        "printable_ratio": round(printable_ratio(data), 3),
        "newline_rate": round(newline_rate(data), 4),
        "entropy": round(entropy(data), 2),
        "framing": framing,
        "dominant_byte_ratio": round(common[0][1] / len(data), 3) if common else 0.0,
        "app_telemetry_frames": len(parse_app_telemetry(data)),
        "classification": classify(data),
    }


def score(stats: dict) -> float:
    """0..100: how likely these bytes were received at the correct baud rate."""
    if not stats["bytes"]:
        return 0.0
    printable = stats["printable_ratio"]
    total = 35 * printable**3
    if 0.005 <= stats["newline_rate"] <= 0.25 and printable > 0.8:
        total += 20
    framing = stats["framing"]
    if framing:
        total += 30 * framing["regularity"] * framing["coverage"]
    total += 15 * max(0.0, 1 - stats["entropy"] / 8)
    if stats["app_telemetry_frames"] or stats["classification"] == "bike-telemetry":
        total += 30
    # A line stuck on one value (typical wrong baud: mostly 00 or FF) is not evidence.
    if stats["dominant_byte_ratio"] > 0.6:
        total *= 0.3
    total *= min(1.0, stats["bytes"] / 40)
    return round(min(100.0, total), 1)
