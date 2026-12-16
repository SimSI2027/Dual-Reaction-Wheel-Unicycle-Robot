"""What the commands print: tables, live panels, cues and the session log."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from rich.console import Console
from rich.markup import escape
from rich.table import Table

from .capture import file_stamp
from .telemetry import TAG_NAMES, Telemetry, posture
from .unicycle import WARNING_VOLTS, UniTelemetry

console = Console()


def save_json(result: dict, out_dir: Path, name: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{file_stamp()}_{name}.json"
    path.write_text(json.dumps(result, indent=1), encoding="utf-8")
    console.print(f"Saved {path.as_posix()}")
    return path


def new_table(*headers: str) -> Table:
    table = Table()
    for header in headers:
        table.add_column(header, overflow="fold")
    return table


class JsonLines:
    """Session log: one JSON object per line, RX and TX interleaved in time order."""

    def __init__(self, path: Path, header: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._file = path.open("w", encoding="utf-8")
        self(header)

    def __call__(self, event: dict) -> None:
        self._file.write(json.dumps(event) + "\n")

    def close(self) -> None:
        self._file.close()


def telemetry_table(t: Telemetry, info: dict) -> Table:
    snap = t.snapshot()
    table = new_table("Field", "Value")
    table.add_row("posture", snap["posture"])
    for name in ("roll", "gyro", "wheel"):
        table.add_row(name, "-" if snap[name] is None else str(snap[name]))
    table.add_row("fast packets/s", str(snap["rate_hz"]))
    table.add_row("last frame age", f"{snap['age_s']:.2f} s")
    for tag, name in TAG_NAMES.items():
        table.add_row(f"{name} ({tag})", snap["tags"].get(tag, "-"))
    table.add_row("unexpected packets", str(snap["unknown"]))
    table.add_row("MTU", str(info.get("mtu")))
    return table


def window_text(stats: dict | None) -> str:
    if not stats or not stats.get("n"):
        return "-"
    parts = []
    for name in ("roll", "gyro", "wheel"):
        low, high, _mean = stats[name]
        parts.append(f"{name} {low:g}..{high:g}")
    return "  ".join(parts)


_GLYPHS = {
    "L": ["#    ", "#    ", "#    ", "#    ", "#####"],
    "A": [" ### ", "#   #", "#####", "#   #", "#   #"],
    "Y": ["#   #", " # # ", "  #  ", "  #  ", "  #  "],
    "I": ["#####", "  #  ", "  #  ", "  #  ", "#####"],
    "T": ["#####", "  #  ", "  #  ", "  #  ", "  #  "],
    "D": ["#### ", "#   #", "#   #", "#   #", "#### "],
    "O": [" ### ", "#   #", "#   #", "#   #", " ### "],
    "W": ["#   #", "#   #", "# # #", "## ##", "#   #"],
    "N": ["#   #", "##  #", "# # #", "#  ##", "#   #"],
    " ": ["   "] * 5,
}


def big_text(text: str) -> str:
    rows = [" ".join(_GLYPHS[c][row] for c in text) for row in range(5)]
    return "\n".join(rows)


def beep(pattern: list[tuple[int, int]]) -> None:
    """Audible cue for a hands-free operator; runs in a thread so telemetry keeps flowing."""
    try:
        import winsound
    except ImportError:  # not Windows
        return

    def play() -> None:
        for frequency, ms in pattern:
            winsound.Beep(frequency, ms)
            time.sleep(0.08)

    threading.Thread(target=play).start()


def lay_it_down() -> None:
    console.print(big_text("LAY IT DOWN"), style="bold white on red")
    beep([(600, 400)] * 3)


def drive_panel(sender, action: str, note: str, floor: bool) -> Table:
    t = sender.telemetry
    table = new_table("Field", "Value")
    table.add_row("mode", "FLOOR (upright)" if floor else "bike on its side")
    table.add_row("sending", action.replace("_", " ").upper())
    table.add_row("last TX frame", sender.family.frames[action].data.decode())
    table.add_row("roll", f"{t.roll:.1f}  ({posture(t.roll)})")
    table.add_row("reaction wheel", str(t.wheel))
    table.add_row("battery", str(t.battery))
    table.add_row("note", escape(note) or "-")
    return table


def uni_table(t: UniTelemetry, info: dict) -> Table:
    table = new_table("Field", "Value")
    r = t.latest
    table.add_row("balancing", escape(t.state))
    if r is not None:
        low = "  LOW" if r.volts < WARNING_VOLTS else ""
        table.add_row("angle A (roll in the source)", f"{r.roll}")
        table.add_row("angle B (pitch in the source)", f"{r.pitch}")
        table.add_row("battery", f"{r.volts} V{low}")
        table.add_row("reaction wheel A, B", f"{r.encoder_a}, {r.encoder_b}")
        table.add_row("drive wheel", f"{r.encoder_c}")
        table.add_row("gains", f"{r.gains} ({r.gain_set or 'NOT SEEN BEFORE'})")
    table.add_row("lines/s", f"{t.rate():.1f}")
    table.add_row("last line age", f"{t.age():.2f} s")
    table.add_row("lines", str(t.count))
    return table


def uni_ranges(stats: dict) -> str:
    ranges = [
        f"{k} {v[0]}..{v[1]}" for k, v in stats.items() if isinstance(v, list) and len(v) == 2
    ]
    return f"{stats['n']} lines  " + "  ".join(ranges)


def uni_drive_panel(driver, note: str) -> Table:
    t, table = driver.telemetry, new_table("Field", "Value")
    r = t.latest
    table.add_row("mode", "SUPERVISED" if driver.supervised else "stop only")
    running = driver.started_at or driver.looks_active
    table.add_row("running", "YES: Space or Esc stops it" if running else "no")
    table.add_row("last frame", driver.last_action)
    table.add_row("sideways, front/back", f"{r.roll:.1f}  {r.pitch:.1f}  ({t.tilt:.1f} from zero)")
    table.add_row("reaction wheels, drive", f"{r.encoder_a}  {r.encoder_b}  {r.encoder_c}")
    table.add_row("battery", f"{r.volts:.2f} V")
    table.add_row("start", escape(driver.start_gate() or "ready: press Enter, let go at once"))
    table.add_row("note", escape(note))
    return table
