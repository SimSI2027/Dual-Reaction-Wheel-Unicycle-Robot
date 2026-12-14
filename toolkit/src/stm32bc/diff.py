"""Compare labelled captures to find the fields that change between them."""

from __future__ import annotations

import json
import re
from pathlib import Path
from statistics import fmean, pstdev

from .analysis import classify, find_framing, parse_app_telemetry, parse_bike_telemetry

_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def load_capture(path: Path) -> tuple[dict, bytes]:
    """Accept the .json or .bin of a capture."""
    meta_path = path.with_suffix(".json")
    bin_path = path.with_suffix(".bin")
    meta = (
        json.loads(meta_path.read_text(encoding="utf-8"))
        if meta_path.exists()
        else {"label": path.stem}
    )
    return meta, bin_path.read_bytes()


def extract_fields(data: bytes) -> tuple[str, dict[str, list[float]]]:
    """Turn raw bytes into named numeric series."""
    kind = classify(data)
    fields: dict[str, list[float]] = {}
    if kind == "bike-telemetry":
        fields = parse_bike_telemetry(data)
    elif kind == "app-telemetry":
        for frame in parse_app_telemetry(data):
            for name, value in frame.items():
                match = _NUMBER.search(value)
                if match:
                    fields.setdefault(name, []).append(float(match.group()))
    elif kind == "text":
        lines = data.decode("ascii", errors="replace").splitlines()
        # First and last lines are usually cut off by the capture window.
        for line in lines[1:-1] if len(lines) > 2 else lines:
            template = _NUMBER.sub("#", line.strip())
            for i, number in enumerate(_NUMBER.findall(line)):
                fields.setdefault(f"{template} [{i}]", []).append(float(number))
    elif kind == "binary-framed":
        framing = find_framing(data)
        header = bytes.fromhex(framing["header"])
        length = framing["length"]
        for match in re.finditer(re.escape(header), data):
            frame = data[match.start() : match.start() + length]
            if len(frame) == length:
                for offset, byte in enumerate(frame):
                    fields.setdefault(f"byte[{offset:02d}]", []).append(float(byte))
    return kind, fields


def summarise(values: list[float]) -> dict:
    return {
        "n": len(values),
        "mean": round(fmean(values), 3),
        "std": round(pstdev(values), 3),
        "min": min(values),
        "max": max(values),
    }


def is_changed(stats: list[dict]) -> bool:
    """Means differ clearly more than the noise within any one capture, or spread jumps."""
    means = [s["mean"] for s in stats]
    stds = [s["std"] for s in stats]
    shift = max(means) - min(means)
    if shift > 2 * max(stds) + 1e-9:
        return True
    return max(stds) > 5 * min(stds) + 0.5


def diff_captures(paths: list[Path]) -> dict:
    captures = []
    for path in paths:
        meta, data = load_capture(path)
        kind, fields = extract_fields(data)
        captures.append(
            {"label": meta["label"], "bytes": len(data), "format": kind, "fields": fields}
        )

    names = sorted({name for c in captures for name in c["fields"]})
    rows = []
    for name in names:
        stats = [summarise(c["fields"][name]) if name in c["fields"] else None for c in captures]
        present = [s for s in stats if s]
        changed = len(present) < len(captures) or is_changed(present)
        rows.append({"field": name, "changed": changed, "stats": stats})
    rows.sort(key=lambda r: not r["changed"])
    return {
        "kind": "diff",
        "captures": [{k: c[k] for k in ("label", "bytes", "format")} for c in captures],
        "fields": rows,
    }
