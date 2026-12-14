"""Listen-only capture and baud-rate scanning."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from . import __version__
from .analysis import analyse, score
from .safety import ListenOnlyPort

BAUD_RATES = (9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600)


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def file_stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%d-%H%M%S")


def safe_label(label: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", label).strip("-")
    if not cleaned:
        raise ValueError("label needs at least one letter or digit")
    return cleaned[:60]


def hexdump_line(chunk: bytes) -> str:
    text = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
    return f"{chunk.hex(' '):<47}  |{text}|"


def listen(
    port: ListenOnlyPort,
    duration: float | None,
    on_chunk: Callable[[float, bytes], None],
    clock: Callable[[], float] = time.monotonic,
) -> bool:
    """Read until the duration ends. Returns True if stopped with Ctrl+C."""
    start = clock()
    try:
        while duration is None or clock() - start < duration:
            chunk = port.read()
            if chunk:
                on_chunk(clock() - start, chunk)
    except KeyboardInterrupt:
        return True
    return False


def capture(
    label: str,
    port_name: str,
    baud: int,
    duration: float | None,
    out_dir: Path,
    serial_factory: Callable | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> Path:
    """Write <stem>.bin, .log and .json. Returns the .json path."""
    label = safe_label(label)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{file_stamp()}_{label}"
    bin_path = out_dir / f"{stem}.bin"
    log_path = out_dir / f"{stem}.log"
    total = 0
    chunks: list[list[float]] = []

    with ListenOnlyPort(port_name, baud, serial_factory=serial_factory) as port:
        lines = port.line_state
        started = utc_now()
        t0 = clock()
        with bin_path.open("wb") as raw, log_path.open("w", encoding="utf-8") as log:

            def on_chunk(elapsed: float, chunk: bytes) -> None:
                nonlocal total
                raw.write(chunk)
                raw.flush()
                chunks.append([round(elapsed, 3), len(chunk)])
                for i in range(0, len(chunk), 16):
                    log.write(f"{elapsed:9.3f}  {hexdump_line(chunk[i : i + 16])}\n")
                total += len(chunk)

            interrupted = listen(port, duration, on_chunk, clock)
        elapsed_total = clock() - t0

    meta = {
        "kind": "capture",
        "label": label,
        "port": port_name,
        "baud": baud,
        "started_utc": started,
        "ended_utc": utc_now(),
        "duration_s": round(elapsed_total, 2),
        "bytes": total,
        "dtr": lines["dtr"],
        "rts": lines["rts"],
        "interrupted": interrupted,
        "tool_version": __version__,
        "bin_file": bin_path.name,
        "log_file": log_path.name,
        "chunks": chunks,
    }
    meta_path = out_dir / f"{stem}.json"
    meta_path.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta_path


def save_notifications(label: str, result: dict, out_dir: Path) -> Path:
    """Store BLE notifications in the same layout as a serial capture."""
    label = safe_label(label)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{file_stamp()}_{label}"
    packets = [(n["t"], bytes.fromhex(n["hex"])) for n in result["notifications"]]
    data = b"".join(packet for _, packet in packets)
    (out_dir / f"{stem}.bin").write_bytes(data)
    lines = [f"{t:9.3f}  {hexdump_line(packet)}\n" for t, packet in packets]
    (out_dir / f"{stem}.log").write_text("".join(lines), encoding="utf-8")
    meta = {
        "kind": "capture",
        "label": label,
        "port": "BLE notify",
        "baud": None,
        "started_utc": result["time_utc"],
        "duration_s": round(packets[-1][0] - packets[0][0], 2) if packets else 0,
        "bytes": len(data),
        "dtr": None,
        "rts": None,
        "tool_version": __version__,
        "bin_file": f"{stem}.bin",
        "log_file": f"{stem}.log",
        "chunks": [[t, len(packet)] for t, packet in packets],
    }
    meta_path = out_dir / f"{stem}.json"
    meta_path.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta_path


def baud_scan(
    port_name: str,
    dwell: float = 5.0,
    bauds: tuple[int, ...] = BAUD_RATES,
    serial_factory: Callable | None = None,
    clock: Callable[[], float] = time.monotonic,
    progress: Callable[[int], None] = lambda baud: None,
    keep: Callable[[int, bytes], None] = lambda baud, data: None,
) -> dict:
    """Open the port once, then listen at each baud rate and rank the results."""
    results = []
    interrupted = False
    started = utc_now()
    with ListenOnlyPort(port_name, bauds[0], serial_factory=serial_factory) as port:
        lines = port.line_state
        for baud in bauds:
            port.set_baud(baud)
            progress(baud)
            received = bytearray()
            interrupted = listen(port, dwell, lambda _t, c, buf=received: buf.extend(c), clock)
            data = bytes(received)
            keep(baud, data)
            stats = analyse(data)
            results.append(
                {"baud": baud, "score": score(stats), "sample_hex": data[:48].hex(" "), **stats}
            )
            if interrupted:
                break
    results.sort(key=lambda r: (r["score"], r["bytes"]), reverse=True)
    return {
        "kind": "baud-scan",
        "port": port_name,
        "dwell_s": dwell,
        "started_utc": started,
        "dtr": lines["dtr"],
        "rts": lines["rts"],
        "interrupted": interrupted,
        "tool_version": __version__,
        "results": results,
    }
