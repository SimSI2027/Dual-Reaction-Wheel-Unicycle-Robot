"""Command line interface. `send` and `drive` transmit only whitelisted BLE frames
(transmit.py); `uni send`, `uni check` and `uni tune` only the unicycle's approved frames
(uni_transmit.py); `dump` talks to the ROM bootloader with read commands only
(bootloader.py)."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import hashlib
import json
import sys
import threading
import time
from pathlib import Path

from rich.console import Console
from rich.live import Live
from rich.markup import escape
from rich.table import Table

from . import __version__
from .bluetooth import bt_info, inspect
from .bootloader import (
    DEFAULT_BAUD,
    FLASH_BASE,
    MANUAL,
    SEQUENCES,
    Bootloader,
    BootloaderError,
    open_port,
    run_dump,
)
from .capture import BAUD_RATES, baud_scan, capture, file_stamp, save_notifications
from .diff import diff_captures
from .drive import VIRTUAL_KEYS, run_drive, windows_key_reader
from .ports import is_com_port, list_com_ports
from .report import render
from .robot_lock import robot_lock
from .telemetry import TAG_NAMES, Telemetry, posture, watch, watch_port
from .transmit import MAX_HOLD, MAX_WAIT_UPRIGHT, load_whitelist, run_session
from .uni_drive import RUN_LIMITS, UniDriver, run_uni_drive
from .uni_transmit import (
    APPROVED,
    CHECK,
    GAINS,
    load_frames,
    proven,
    require_spp_port,
    run_uni_send,
    run_uni_tune,
)
from .unicycle import STATUS_CHAR, WARNING_VOLTS, UniTelemetry, summarize


def _protocol_file(*parts: str) -> Path:
    """From the repository this toolkit is installed from, so that commands work in any folder;
    a copy without its repository looks in the current folder."""
    path = Path(__file__).resolve().parents[3].joinpath("protocol", *parts)
    return path if path.exists() else Path("protocol", *parts)


WHITELIST = _protocol_file("candidates.yaml")
UNI_PROFILE = _protocol_file("devices", "unicycle.yaml")
FIRMWARE_DIR = Path(".local") / "Vendor" / "firmware"  # gitignored: firmware is never published

console = Console()


def _save(result: dict, out_dir: Path, name: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{file_stamp()}_{name}.json"
    path.write_text(json.dumps(result, indent=1), encoding="utf-8")
    console.print(f"Saved {path.as_posix()}")
    return path


def _table(*headers: str) -> Table:
    table = Table()
    for header in headers:
        table.add_column(header, overflow="fold")
    return table


def cmd_ports(args) -> int:
    ports = list_com_ports()
    if args.json:
        print(json.dumps(ports, indent=1))
        return 0
    if not ports:
        console.print("No COM ports found.")
        return 0
    table = _table("Port", "VID:PID", "Kind", "Description", "HWID")
    for p in ports:
        table.add_row(
            p["device"], p["vid_pid"] or "-", p["kind"], escape(p["description"]), escape(p["hwid"])
        )
    console.print(table)
    return 0


def cmd_bt_info(args) -> int:
    result = bt_info(scan_seconds=args.scan)
    console.print(f"Working Bluetooth adapter: {'yes' if result['adapter_ok'] else 'NO'}")
    for a in result["adapters"]:
        console.print(f"  adapter: {escape(str(a['name']))} [{a['status']}]")
    for d in result["paired"]:
        console.print(f"  paired ({d['transport']}): {escape(str(d['name']))} [{d['status']}]")
    if result["ble_error"]:
        console.print(f"BLE scan failed: {escape(result['ble_error'])}")
    elif args.scan > 0:
        table = _table("Name", "Address", "RSSI", "Service UUIDs", "Manufacturer data")
        for d in result["ble_devices"]:
            table.add_row(
                escape(d["name"] or "-"),
                d["address"],
                str(d["rssi"]),
                "\n".join(d["uuids"]),
                "\n".join(f"{k}: {v}" for k, v in d["manufacturer_data"].items()),
            )
        console.print(table)
    _save(result, args.out, "bt-info")
    return 0


def cmd_ble_inspect(args) -> int:
    result = asyncio.run(inspect(args.address, args.seconds))
    for service in result["services"]:
        console.print(f"Service {service['uuid']} {escape(service['description'])}")
        for c in service["chars"]:
            value = f" = {c['value_hex']}" if c.get("value_hex") else ""
            console.print(f"  {c['uuid']} {','.join(c['properties'])}{value}")
    console.print(f"Notifications received: {len(result['notifications'])}")
    for n in result["notifications"][:20]:
        console.print(f"  {n['t']:8.3f} {n['uuid']} {n['hex']}")
    _save(result, args.out, "ble-inspect")
    if args.label:
        path = save_notifications(args.label, result, args.out)
        console.print(f"Capture saved to {path.as_posix()}")
    return 0


def cmd_baud_scan(args) -> int:
    args.out.mkdir(parents=True, exist_ok=True)
    stamp = file_stamp()

    def keep(baud: int, data: bytes) -> None:
        if data:
            (args.out / f"{stamp}_scan-{baud}.bin").write_bytes(data)

    result = baud_scan(
        args.port,
        dwell=args.dwell,
        bauds=tuple(args.bauds),
        progress=lambda b: console.print(f"listening at {b} baud..."),
        keep=keep,
    )
    table = _table("Rank", "Baud", "Score", "Bytes", "Printable", "Entropy", "Frame", "Class")
    for rank, r in enumerate(result["results"], 1):
        framing = r["framing"]
        table.add_row(
            str(rank),
            str(r["baud"]),
            str(r["score"]),
            str(r["bytes"]),
            str(r["printable_ratio"]),
            str(r["entropy"]),
            f"{framing['header']} / {framing['length']}" if framing else "-",
            r["classification"],
        )
    console.print(table)
    if not any(r["bytes"] for r in result["results"]):
        console.print("No data at any baud rate: the board may not transmit on this port.")
    _save(result, args.out, "baud-scan")
    return 0


def cmd_log(args) -> int:
    until = f"{args.seconds} s" if args.seconds else "Ctrl+C"
    console.print(f"Listening on {args.port} at {args.baud} baud until {until}...")
    path = capture(args.label, args.port, args.baud, args.seconds, args.out)
    meta = json.loads(path.read_text(encoding="utf-8"))
    console.print(f"{meta['bytes']} bytes in {meta['duration_s']} s -> {path.as_posix()}")
    return 0


def cmd_uni_listen(args) -> int:
    baud = 115200 if args.link == "usb" else 9600
    console.print(f"Listening on {args.port} for {args.seconds} s, sending nothing...")
    path = capture(args.label, args.port, baud, args.seconds, args.out)
    meta = json.loads(path.read_text(encoding="utf-8"))
    data = (path.parent / meta["bin_file"]).read_bytes()
    print(json.dumps(summarize(args.link, data, meta["duration_s"], meta["chunks"]), indent=1))
    console.print(f"Raw bytes: {(path.parent / meta['bin_file']).as_posix()}")
    return 0


def cmd_uni_decode(args) -> int:
    print(json.dumps(summarize(args.link, args.capture.read_bytes(), None), indent=1))
    return 0


def _uni_table(t: UniTelemetry, info: dict) -> Table:
    table = _table("Field", "Value")
    r = t.latest
    table.add_row("balancing", escape(t.state))
    if r is not None:
        low = "  LOW" if r.volts < WARNING_VOLTS else ""
        table.add_row("angle A (roll in the source)", f"{r.roll}")
        table.add_row("angle B (pitch in the source)", f"{r.pitch}")
        table.add_row("battery", f"{r.volts} V{low}")
        table.add_row("flywheel A, B", f"{r.encoder_a}, {r.encoder_b}")
        table.add_row("drive wheel", f"{r.encoder_c}")
        table.add_row("gains", f"{r.gains} ({r.gain_set or 'NOT SEEN BEFORE'})")
    table.add_row("lines/s", f"{t.rate():.1f}")
    table.add_row("last line age", f"{t.age():.2f} s")
    table.add_row("lines", str(t.count))
    return table


def _uni_ranges(stats: dict) -> str:
    ranges = [
        f"{k} {v[0]}..{v[1]}" for k, v in stats.items() if isinstance(v, list) and len(v) == 2
    ]
    return f"{stats['n']} lines  " + "  ".join(ranges)


def cmd_uni_monitor(args) -> int:
    path = args.out / f"{file_stamp()}_uni-monitor.jsonl"
    log = _JsonLines(path, {"event": "session", "kind": "uni-monitor", "version": __version__})
    try:
        with Live(console=console, auto_refresh=False) as live:

            def show(t, info):
                live.update(_uni_table(t, info), refresh=True)

            if is_com_port(args.address):
                require_spp_port(args.address)
                t = watch_port(args.address, args.seconds, show, log, decoder=UniTelemetry)
            else:
                options = {"char": STATUS_CHAR, "decoder": UniTelemetry}
                t = asyncio.run(watch(args.address, args.seconds, show, log, **options))
    finally:
        log.close()
    console.print(_uni_ranges(t.window(0, float("inf"))))
    console.print(f"Balancing: {escape(t.state)}. Nothing was sent. Log: {path.as_posix()}")
    return 0 if t.count else 3


def cmd_uni_send(args) -> int:
    frames = load_frames(UNI_PROFILE)
    check = args.uni_command == "check"
    actions = CHECK if check else (args.action,)
    name = "check" if check else args.action
    if not set(actions) <= set(frames):
        raise ValueError(f"{name!r} is not in the profile's transmit list")
    if not 1 <= args.settle <= 30:
        raise ValueError("--settle must be 1 to 30 s")
    path = args.out / f"{file_stamp()}_uni-send-{name}.jsonl"
    log = _JsonLines(
        path,
        {"event": "session", "kind": "uni-send", "version": __version__, "action": name},
    )
    try:
        session = asyncio.run(
            run_uni_send(
                args.address,
                actions,
                frames,
                settle=args.settle,
                log=log,
                echo=lambda text: console.print(escape(text)),
            )
        )
    finally:
        log.close()
    if session["baseline"]:
        console.print(f"before: {_uni_ranges(session['baseline'])}")
    for result in session["results"]:
        if not result["accepted"]:
            continue
        console.print(f"Write accepted by the Bluetooth module in {result['write_ms']} ms.")
        console.print(f"after:  {_uni_ranges(result['after'])}")
        console.print(f"Balancing: {escape(result['state'])}")
        if result["action"] == "page":
            before, after = result["gains"]
            console.print(f"gains {before} -> {after}" if result["answered"] else "NO ANSWER")
    console.print(f"Sent {session['sent']} frame(s). Log: {path.as_posix()}")
    if session["refused"]:
        console.print(f"[bold]REFUSED:[/] {escape(session['refused'])}")
        return 2
    if session["trip"]:
        console.print(f"[bold red]WATCHDOG TRIP: {escape(session['trip'])}[/]")
        console.print("[bold red]Switch the unicycle OFF now. Do not hold or catch it.[/]")
        return 3
    if check:
        good = proven(session)
        console.print(
            "[bold]The firmware reads our commands.[/]" if good else "[bold]NOT PROVEN.[/]"
        )
        return 0 if good else 4
    return 0


def cmd_uni_tune(args) -> int:
    name = f"{args.gain} {args.value}"
    path = args.out / f"{file_stamp()}_uni-tune-{args.gain}-{args.value}.jsonl"
    log = _JsonLines(
        path, {"event": "session", "kind": "uni-tune", "version": __version__, "action": name}
    )
    try:
        session = asyncio.run(
            run_uni_tune(
                args.address,
                args.gain,
                args.value,
                log=log,
                echo=lambda text: console.print(escape(text)),
            )
        )
    finally:
        log.close()
    if session["baseline"]:
        console.print(f"before: {_uni_ranges(session['baseline'])}")
    for result in session["results"]:
        if result["accepted"]:
            before, after = result["gains"]
            console.print(escape(f"{result['action']}: {before} -> {after}"))
    console.print(f"Sent {session['sent']} frame(s). Log: {path.as_posix()}")
    if session["trip"]:
        console.print(f"[bold red]WATCHDOG TRIP: {escape(session['trip'])}[/]")
        console.print(
            "[bold red]Switch the unicycle OFF and unplug USB. Send nothing more before that.[/]"
        )
        return 3
    if session["refused"]:
        console.print(f"[bold]REFUSED:[/] {escape(session['refused'])}")
        return 2
    console.print(f"[bold]{args.gain} is now {args.value}, until power-off.[/]")
    return 0


def cmd_diff(args) -> int:
    result = diff_captures(args.captures)
    for c in result["captures"]:
        console.print(f"{c['label']}: {c['bytes']} bytes, {c['format']}")
    labels = [c["label"] for c in result["captures"]]
    table = _table("Field", "Changed", *labels)
    for field in result["fields"][: args.limit]:
        table.add_row(
            escape(field["field"]),
            "YES" if field["changed"] else "",
            *[f"{s['mean']} [{s['min']:g}..{s['max']:g}]" if s else "-" for s in field["stats"]],
        )
    console.print(table)
    _save(result, args.out, "diff")
    return 0


def cmd_report(args) -> int:
    text = render(args.input)
    output = args.output or Path(".local/reports") / f"{args.input.stem}.md"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    console.print(f"Report written to {output.as_posix()}")
    return 0


class _JsonLines:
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


def cmd_candidates(args) -> int:
    families = load_whitelist(args.whitelist)
    table = _table("Rank", "Family", "Confidence", "Action", "Bytes", "Source")
    for family in families.values():
        for action, frame in family.frames.items():
            table.add_row(
                str(family.rank),
                family.id,
                frame.confidence,
                action,
                frame.data.hex(" "),
                escape(frame.source),
            )
    console.print(table)
    return 0


def _telemetry_table(t: Telemetry, info: dict) -> Table:
    snap = t.snapshot()
    table = _table("Field", "Value")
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


def cmd_monitor(args) -> int:
    path = args.out / f"{file_stamp()}_monitor.jsonl"
    log = _JsonLines(path, {"event": "session", "kind": "monitor", "tool_version": __version__})
    try:
        with Live(console=console, auto_refresh=False) as live:

            def update(t: Telemetry, info: dict) -> None:
                live.update(_telemetry_table(t, info), refresh=True)

            telemetry = asyncio.run(watch(args.address, args.seconds, update, log))
    finally:
        log.close()
    for _t, packet in telemetry.unknown[:10]:
        console.print(f"unexpected packet: {packet}")
    console.print(f"Log saved to {path.as_posix()}")
    return 0


def _window(stats: dict | None) -> str:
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


def _beep(pattern: list[tuple[int, int]]) -> None:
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


def _lay_it_down() -> None:
    console.print(big_text("LAY IT DOWN"), style="bold white on red")
    _beep([(600, 400)] * 3)


def cmd_send(args) -> int:
    families = load_whitelist(args.whitelist)
    family = families.get(args.family)
    if family is None:
        raise ValueError(f"unknown family {args.family!r}; whitelisted: {', '.join(families)}")
    for action in args.action:
        if action not in family.frames:
            raise ValueError(f"{action!r} is not whitelisted for {family.id}")
    if not 0 < args.hold <= MAX_HOLD:
        raise ValueError(f"--hold must be above 0 and at most {MAX_HOLD} s")
    if args.upright and len(args.action) != 1:
        raise ValueError("--upright sends exactly one action per run")
    if not 0 < args.wait <= MAX_WAIT_UPRIGHT:
        raise ValueError(f"--wait must be above 0 and at most {MAX_WAIT_UPRIGHT} s")
    signals: list[str] = []

    def signal(name: str) -> None:
        signals.append(name)
        if name == "waiting":
            _beep([(1000, 250), (1000, 250)])  # lift now
        elif name == "armed":
            _beep([(1500, 150)])  # frame is being sent
        elif name == "stopped" and args.upright:
            _lay_it_down()

    name = f"send-{family.id}-{'-'.join(args.action)}"
    path = args.out / f"{file_stamp()}_{name}.jsonl"
    log = _JsonLines(
        path,
        {
            "event": "session",
            "kind": "send",
            "tool_version": __version__,
            "family": family.id,
            "actions": args.action,
            "hold_s": args.hold,
            "upright": args.upright,
            "wait_s": args.wait if args.upright else None,
        },
    )
    console.print(
        f"Family {family.id}, actions {', '.join(args.action)}, hold {args.hold} s, "
        f"{'UPRIGHT (held)' if args.upright else 'bike on its side'}. Ctrl+C = e-stop."
    )
    try:
        session = asyncio.run(
            run_session(
                args.address,
                family,
                args.action,
                hold=args.hold,
                settle=args.settle,
                upright=args.upright,
                wait_upright=args.wait,
                log=log,
                echo=lambda text: console.print(escape(text)),
                signal=signal,
            )
        )
    finally:
        log.close()
        if args.upright and "stopped" not in signals:
            _lay_it_down()  # refused, tripped or interrupted: the owner still lays it down
    for result in session["results"]:
        console.print(f"[bold]{result['action']}[/] ({result['hex']}) held {result['held_s']} s")
        console.print(f"  before: {_window(result['pre'])}")
        console.print(f"  during: {_window(result['during'])}")
        console.print(f"  after:  {_window(result['after'])}")
    baseline = session.get("baseline") or {}
    changed = baseline.get("tuning") and session["final_tuning"] != baseline["tuning"]
    console.print(
        f"Sent {session['sent']} frame(s). PID {'CHANGED' if changed else 'unchanged'}. "
        f"Battery {baseline.get('battery')} -> {session['final_battery']}. MTU {session['mtu']}."
    )
    for _t, packet in session["unknown_rx"]:
        console.print(f"Unexpected RX: {packet}")
    console.print(f"Log saved to {path.as_posix()}")
    if session["refused"]:
        console.print(f"[bold]REFUSED:[/] {escape(session['refused'])}")
        return 2
    if session["trip"]:
        console.print(f"[bold red]WATCHDOG TRIP: {escape(session['trip'])}[/]")
        console.print("[bold red]Switch the bike OFF now. Nothing more will be sent.[/]")
        if changed or "PID" in session["trip"]:
            console.print("After a power cycle, run `monitor`: did the change persist?")
        return 3
    return 0


def _drive_panel(sender, action: str, note: str, floor: bool) -> Table:
    t = sender.telemetry
    table = _table("Field", "Value")
    table.add_row("mode", "FLOOR (upright)" if floor else "bike on its side")
    table.add_row("sending", action.replace("_", " ").upper())
    table.add_row("last TX frame", sender.family.frames[action].data.decode())
    table.add_row("roll", f"{t.roll:.1f}  ({posture(t.roll)})")
    table.add_row("reaction wheel", str(t.wheel))
    table.add_row("battery", str(t.battery))
    table.add_row("note", escape(note) or "-")
    return table


SUPERVISED_POINTS = (
    "I can reach the power switch without a hand passing a flywheel.",
    "Soft mat, 2 m clear all round, nobody else in the room, safety glasses on.",
    "The balance point was measured three times in the app, which found it good enough to start.",
    "The calm settings are in, and it was not switched off since.",
    "When it stops, it falls. Letting go of an arrow does NOT stop it: Space or Esc does.",
    "If anything goes wrong: power switch first, let it fall, never catch it.",
)


def _confirm_supervised(ask=input) -> bool:
    for point in SUPERVISED_POINTS:
        console.print(f"- {point}")
    try:
        return ask("Type SUPERVISED to go on: ").strip() == "SUPERVISED"
    except EOFError:  # no keyboard: nobody is there to confirm
        return False


def _forget_typed_keys() -> None:
    """The keys held while driving are also in the terminal's buffer: an arrow up and an Enter
    there would run this command again."""
    import msvcrt

    while msvcrt.kbhit():
        msvcrt.getwch()


def _uni_drive_panel(driver: UniDriver, note: str) -> Table:
    t, table = driver.telemetry, _table("Field", "Value")
    r = t.latest
    table.add_row("mode", "SUPERVISED" if driver.supervised else "stop only")
    running = driver.started_at or driver.looks_active
    table.add_row("running", "YES: Space or Esc stops it" if running else "no")
    table.add_row("last frame", driver.last_action)
    table.add_row("sideways, front/back", f"{r.roll:.1f}  {r.pitch:.1f}  ({t.tilt:.1f} from zero)")
    table.add_row("flywheels, drive", f"{r.encoder_a}  {r.encoder_b}  {r.encoder_c}")
    table.add_row("battery", f"{r.volts:.2f} V")
    table.add_row("start", escape(driver.start_gate() or "ready: press Enter, let go at once"))
    table.add_row("note", escape(note))
    return table


def cmd_uni_drive(args) -> int:
    if args.supervised and not _confirm_supervised():
        console.print("Not confirmed. Nothing was sent.")
        return 2
    read_keys = windows_key_reader({**VIRTUAL_KEYS, "enter": 0x0D}, unfocused=None)
    path = args.out / f"{file_stamp()}_uni-drive.jsonl"
    log = _JsonLines(
        path,
        {
            "event": "session",
            "kind": "uni-drive",
            "version": __version__,
            "supervised": args.supervised,
        },
    )
    console.print(
        "[bold]Space = EMERGENCY STOP (key 2), Esc = the same and quit.[/] The motors stop and it "
        "falls. They work at any time while this window is in front."
    )
    if args.supervised:
        console.print(
            "Enter = start, once. Arrows = move. [bold]Letting go of an arrow keeps it BALANCING; "
            "it does not stop it.[/]"
        )
        console.print(
            f"It is also stopped after {args.limit} s, when this window loses the focus, beyond 8 "
            "degrees of lean, and on a fast flywheel, a low battery or missing telemetry."
        )
        console.print(
            "[bold red]If the link drops, it keeps running: power switch, let it fall.[/]"
        )
    try:
        with Live(console=console, auto_refresh=False) as live:
            drawn = [0.0]

            def status(driver: UniDriver, note: str) -> None:
                if time.monotonic() - drawn[0] >= 0.1:
                    drawn[0] = time.monotonic()
                    live.update(_uni_drive_panel(driver, note), refresh=True)

            session = asyncio.run(
                run_uni_drive(
                    args.address,
                    read_keys,
                    supervised=args.supervised,
                    limit=args.limit,
                    log=log,
                    echo=lambda text: console.print(f"[bold white on red]{escape(text)}[/]"),
                    status=status,
                )
            )
    finally:
        log.close()
        _forget_typed_keys()
    console.print(f"Ended: {escape(session['reason'])}")
    console.print(f"Sent {session['sent']} frame(s). Log: {path.as_posix()}")
    if session["started"]:
        console.print(f"It ran for {session['ran_s']} s.")
    if session["stop_confirmed"] is None:
        console.print("No stop was sent. If it is running, switch it off.")
    elif not session["stop_confirmed"]:
        console.print("[bold white on red]STOP NOT CONFIRMED. SWITCH IT OFF, LET IT FALL.[/]")
        return 3
    elif not session["stopped"]:
        console.print("[bold white on red]IT MAY STILL BE RUNNING. SWITCH IT OFF.[/]")
        return 3
    else:
        console.print("The telemetry shows that it does not balance any more.")
    return 3 if session["fault"] else 0


def cmd_drive(args) -> int:
    families = load_whitelist(args.whitelist)
    family = families.get("firmware")
    if family is None:
        raise ValueError("the whitelist has no 'firmware' family")
    read_keys = windows_key_reader()
    path = args.out / f"{file_stamp()}_drive.jsonl"
    log = _JsonLines(
        path,
        {"event": "session", "kind": "drive", "tool_version": __version__, "floor": args.floor},
    )
    console.print("Arrows = drive and steer, Space = stop, Esc = stop and quit.")
    console.print(
        "[bold red]If Bluetooth drops, the bike keeps its last command: switch it off.[/]"
    )
    console.print("Connecting...")
    try:
        with Live(console=console, auto_refresh=False) as live:
            drawn = [0.0]

            def status(sender, action: str, note: str) -> None:
                if time.monotonic() - drawn[0] >= 0.1:
                    drawn[0] = time.monotonic()
                    live.update(_drive_panel(sender, action, note, args.floor), refresh=True)

            session = asyncio.run(
                run_drive(args.address, family, read_keys, floor=args.floor, log=log, status=status)
            )
    finally:
        log.close()
    changed = session.get("baseline") and session["final_tuning"] != session["baseline"]
    console.print(f"Ended: {escape(session['reason'])}")
    console.print(
        f"Sent {session['sent']} frames. PID {'CHANGED' if changed else 'unchanged'}. "
        f"Battery {session['battery']}. Log saved to {path.as_posix()}"
    )
    if not session["stop_confirmed"]:
        console.print("[bold white on red]STOP NOT CONFIRMED. SWITCH THE BIKE OFF NOW.[/]")
        return 3
    return 0 if session["reason"] == "quit" else 3


def _hex(value) -> str | None:
    return value.hex(" ") if isinstance(value, bytes | bytearray) else None


def _dump_sidecar(args, result: dict, stamp: str) -> dict:
    version = result.get("bootloader_version")
    image = result.get("image") or b""
    beyond = result.get("beyond") or b""
    return {
        "tool_version": __version__,
        "timestamp_utc": stamp,
        "port": args.port,
        "baud": args.baud,
        "sequence": result.get("sequence"),
        "wiring": result.get("wiring"),
        "stopped": result.get("stopped"),
        "bootloader_version": f"{version >> 4}.{version & 15}" if version is not None else None,
        "commands_supported": [f"{c:#04x}" for c in result.get("commands", [])],
        "get_version_bytes": result.get("get_version"),
        "chip_id": f"{result['chip_id']:#05x}" if result.get("chip_id") is not None else None,
        "flash_size_kb": result.get("flash_size_kb"),
        "unique_id": _hex(result.get("unique_id")),
        "option_bytes": _hex(result.get("option_bytes")),
        "readout_protection": result.get("readout_protection"),
        "start_address": f"{FLASH_BASE:#010x}",
        "bytes": len(image),
        "sha256": hashlib.sha256(image).hexdigest() if image else None,
        "reads_match": result.get("reads_match"),
        "beyond_bytes": len(beyond),
        "beyond_nonblank": any(b != 0xFF for b in beyond),
        "beyond_note": result.get("beyond_note"),
        "opcodes_sent": [f"{c:#04x}" for c in result.get("opcodes_sent", [])],
        "bytes_sent": result.get("bytes_sent"),
    }


def cmd_dump(args) -> int:
    kinds = {p["device"]: p["kind"] for p in list_com_ports()}
    if kinds.get(args.port) != "ch340":
        raise ValueError(f"{args.port} is not a CH340 port; found {kinds or 'none'}")
    sequences = [s for s in (*SEQUENCES, MANUAL) if args.sequence == s.name]
    sequences = sequences or list(SEQUENCES)  # auto: every wiring guess, never manual
    if args.sequence == MANUAL.name:
        console.print("Manual mode: the BOOT0 jumper must be fitted and RST pressed (blank OLED).")
    console.print(
        f"Read-only bootloader session on {args.port} at {args.baud} baud, 8E1. "
        "Commands: sync, Get, Get Version, Get ID, Read Memory."
    )
    handle = open_port(args.port, args.baud)
    try:
        result = run_dump(
            Bootloader(handle),
            sequences,
            id_only=args.id_only,
            echo=lambda text: console.print(escape(text)),
        )
    except BootloaderError as error:
        console.print(f"[bold red]Stopped:[/] {escape(str(error))}. Nothing more was sent.")
        return 4
    finally:
        handle.close()
    stamp = file_stamp()
    args.out.mkdir(parents=True, exist_ok=True)
    sidecar = _dump_sidecar(args, result, stamp)
    name = "bootloader-id" if args.id_only or not result.get("image") else "flash"
    if result.get("image"):
        (args.out / f"{stamp}_flash.bin").write_bytes(result["image"])
        if not result["reads_match"]:
            (args.out / f"{stamp}_flash-read2.bin").write_bytes(result["image_second"])
        if sidecar["beyond_nonblank"]:
            (args.out / f"{stamp}_flash-beyond.bin").write_bytes(result["beyond"])
    (args.out / f"{stamp}_{name}.json").write_text(json.dumps(sidecar, indent=1), "utf-8")
    for key in ("sequence", "chip_id", "bootloader_version", "flash_size_kb", "option_bytes"):
        console.print(f"{key}: {sidecar[key]}")
    console.print(f"commands supported: {' '.join(sidecar['commands_supported'])}")
    console.print(f"sent opcodes: {' '.join(sidecar['opcodes_sent'])} ({sidecar['bytes_sent']} B)")
    if result.get("image"):
        console.print(
            f"flash: {sidecar['bytes']} bytes, sha256 {sidecar['sha256'][:16]}..., "
            f"two reads {'MATCH' if sidecar['reads_match'] else 'DIFFER'}; "
            f"beyond: {sidecar['beyond_bytes']} bytes ({sidecar['beyond_note']})"
        )
    console.print(f"Saved to {args.out.as_posix()}/{stamp}_*")
    if result["stopped"]:
        console.print(f"[bold]STOPPED:[/] {escape(result['stopped'])}")
        return 2
    if args.sequence == MANUAL.name:
        console.print("Now remove the BOOT0 jumper and press RST, then confirm with `monitor`.")
    else:
        console.print("Board reset to run mode. Confirm with `stm32bc monitor <address>`.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stm32bc",
        description="Discovery tools for an STM32 balancing bicycle. Every command is "
        "read-only except `send`, `drive`, `uni send`, `uni check`, `uni tune` and `uni drive`, "
        "which transmit only whitelisted frames over Bluetooth, and `dump`, which sends read "
        "commands to the ROM bootloader.",
    )
    parser.add_argument("--version", action="version", version=f"stm32bc {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name: str, func, help_text: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=help_text, description=help_text)
        p.set_defaults(func=func)
        return p

    def add_out(p: argparse.ArgumentParser) -> None:
        p.add_argument("--out", type=Path, default=Path(".local/captures"), help="output folder")

    p = add("ports", cmd_ports, "List COM ports and flag CH340 and Bluetooth ports.")
    p.add_argument("--json", action="store_true", help="print JSON")

    p = add("bt-info", cmd_bt_info, "Check the Bluetooth adapter, paired devices and scan BLE.")
    p.add_argument("--scan", type=float, default=8.0, help="BLE scan seconds, 0 to skip")
    add_out(p)

    p = add(
        "ble-inspect",
        cmd_ble_inspect,
        "Connect to a BLE device, list GATT services, read and listen. Never writes values.",
    )
    p.add_argument("address", help="BLE address from bt-info")
    p.add_argument("--seconds", type=float, default=15.0, help="how long to listen")
    p.add_argument("--label", help="also save notifications as a capture usable by diff/report")
    add_out(p)

    p = add("baud-scan", cmd_baud_scan, "Listen at common baud rates and rank them.")
    p.add_argument("port", help="e.g. COM3")
    p.add_argument("--dwell", type=float, default=5.0, help="seconds per baud rate")
    p.add_argument("--bauds", type=int, nargs="+", default=list(BAUD_RATES))
    add_out(p)

    p = add("log", cmd_log, "Capture received bytes to .bin, .log and .json (listen only).")
    p.add_argument("port", help="e.g. COM3")
    p.add_argument("--label", required=True, help="capture name, e.g. side-idle")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--seconds", type=float, help="stop after N seconds (default: until Ctrl+C)")
    add_out(p)

    p = add("uni-listen", cmd_uni_listen, "Unicycle: capture and decode telemetry (listen only).")
    p.add_argument("port", help="e.g. COM3")
    p.add_argument("--link", choices=("usb", "bt"), required=True, help="USB or Bluetooth port")
    p.add_argument("--label", default="unicycle", help="capture name")
    p.add_argument("--seconds", type=float, default=20.0, help="how long to listen")
    add_out(p)

    p = add("uni-decode", cmd_uni_decode, "Unicycle: decode a saved .bin capture.")
    p.add_argument("capture", type=Path, help="capture .bin file")
    p.add_argument("--link", choices=("usb", "bt"), required=True)

    uni = sub.add_parser("uni", help="Unicycle: monitor, send an approved frame, or drive.")
    uni_sub = uni.add_subparsers(dest="uni_command", required=True)
    text = "Live unicycle status over Bluetooth, logged. Read-only: never writes."
    p = uni_sub.add_parser("monitor", help=text, description=text)
    p.set_defaults(func=cmd_uni_monitor)
    p.add_argument("address", help="its outgoing COM port (see `ports`) or BLE address")
    p.add_argument("--seconds", type=float, help="stop after N seconds (default: Ctrl+C)")
    add_out(p)
    text = "Link test: step the gains in the status line once round (key 8, four times)."
    p = uni_sub.add_parser("check", help=text, description=text)
    p.set_defaults(func=cmd_uni_send, controls=True)
    p.add_argument("address", help="its outgoing COM port (see `ports`) or BLE address")
    p.add_argument("--settle", type=float, default=2.0, help="seconds per page (1-30)")
    add_out(p)
    text = "Send ONE approved frame once (stop, neutral or page), telemetry live."
    p = uni_sub.add_parser("send", help=text, description=text)
    p.set_defaults(func=cmd_uni_send, controls=True)
    p.add_argument("address", help="its outgoing COM port (see `ports`) or BLE address")
    p.add_argument("action", choices=sorted(APPROVED))
    p.add_argument("--settle", type=float, default=3.0, help="seconds to watch afterwards (1-30)")
    add_out(p)
    text = (
        "Change ONE balance gain in RAM: once, read back, robot lying down. At most 20 % per "
        "step; gone at power-off (docs/devices/unicycle/tuning-plan.md)."
    )
    p = uni_sub.add_parser("tune", help=text.replace("%", "%%"), description=text)
    p.set_defaults(func=cmd_uni_tune, controls=True)
    p.add_argument("address", help="its outgoing COM port (see `ports`) or BLE address")
    p.add_argument("gain", choices=sorted(GAINS))
    p.add_argument("value", type=int)
    add_out(p)
    text = (
        "Keyboard controller (Windows), the fallback for the app. Space = emergency stop, Esc = "
        "the same and quit; with --supervised also Enter = start and the arrows. Letting go of an "
        "arrow keeps it balancing. One run per call."
    )
    p = uni_sub.add_parser("drive", help=text, description=text)
    p.set_defaults(func=cmd_uni_drive, controls=True)
    p.add_argument("address", help="its outgoing COM port (see `ports`) or BLE address")
    p.add_argument(
        "--supervised",
        action="store_true",
        help="allow start and movement: only with your hand at the power switch",
    )
    p.add_argument(
        "--limit", type=int, choices=RUN_LIMITS, default=RUN_LIMITS[0], help="seconds per run"
    )
    add_out(p)

    p = add("diff", cmd_diff, "Compare captures and show which fields change.")
    p.add_argument("captures", type=Path, nargs="+", help="capture .json or .bin files")
    p.add_argument("--limit", type=int, default=40, help="rows to print")
    add_out(p)

    p = add("candidates", cmd_candidates, "List the transmit whitelist (no connection).")
    p.add_argument("--whitelist", type=Path, default=WHITELIST)

    p = add(
        "monitor",
        cmd_monitor,
        "Live BLE telemetry view; logs every packet. Read-only: never writes.",
    )
    p.add_argument("address", help="BLE address of the bike")
    p.add_argument("--seconds", type=float, help="stop after N seconds (default: Ctrl+C)")
    add_out(p)

    p = add(
        "send",
        cmd_send,
        "Send whitelisted frames of one family over BLE, with live-telemetry gate, "
        "dead-man stop, e-stop on Ctrl+C and PID watchdog.",
    )
    p.add_argument("address", help="BLE address of the bike")
    p.set_defaults(controls=True)
    p.add_argument("--family", required=True, help="family id from the whitelist")
    p.add_argument("--action", required=True, nargs="+", help="action name(s), sent in order")
    p.add_argument("--hold", type=float, default=0.5, help=f"movement time, max {MAX_HOLD} s")
    p.add_argument("--settle", type=float, default=2.0, help="seconds to watch after each stop")
    p.add_argument(
        "--upright",
        action="store_true",
        help="hands-free held-upright test: one action, sent after roll stays in the "
        "upright band for 1 s, stopped if roll leaves it",
    )
    p.add_argument(
        "--wait", type=float, default=20.0, help="upright: give up after N seconds (default 20)"
    )
    p.add_argument("--whitelist", type=Path, default=WHITELIST)
    add_out(p)

    p = add(
        "drive",
        cmd_drive,
        "Keyboard controller (Windows): arrows drive and steer, Space stops, Esc quits. "
        "Sends stop on release, on any fault and before disconnecting.",
    )
    p.add_argument("address", help="BLE address of the bike")
    p.set_defaults(controls=True)
    p.add_argument(
        "--floor",
        action="store_true",
        help="bike standing on the floor: move only while upright (default: only on its side)",
    )
    p.add_argument("--whitelist", type=Path, default=WHITELIST)
    add_out(p)

    p = add(
        "dump",
        cmd_dump,
        "Read-only firmware dump through the STM32 ROM bootloader on the CH340 port "
        "(sync, Get, Get Version, Get ID, Read Memory only). Saves to .local/Vendor/firmware.",
    )
    p.add_argument("port", help="CH340 port, e.g. COM3")
    p.add_argument("--baud", type=int, default=DEFAULT_BAUD, help="1200-115200, 8E1")
    p.add_argument(
        "--sequence",
        default=MANUAL.name,
        choices=[MANUAL.name, "auto", *(s.name for s in SEQUENCES)],
        help="manual (default): BOOT0 jumper fitted and RST pressed by hand, lines untouched. "
        "auto / a wiring name: DTR/RTS reset sequences, for boards with an auto-download "
        "circuit (the DOB V1.6 has none; a sync byte reaching its running firmware hangs it)",
    )
    p.add_argument("--id-only", action="store_true", help="identify the chip, read nothing")
    p.add_argument("--out", type=Path, default=FIRMWARE_DIR, help="output folder (gitignored)")

    p = add("report", cmd_report, "Write a markdown report from a capture, scan or analysis file.")
    p.add_argument("input", type=Path, help=".json result file or capture .bin")
    p.add_argument("-o", "--output", type=Path, help="default: .local/reports/<name>.md")
    return parser


def _reserve(args):
    """Commands that send take the robot, so that the app and this tool never both drive it. A
    plain stop is never held up."""
    stop_only = getattr(args, "action", None) == "stop"
    if getattr(args, "controls", False) and not stop_only:
        return robot_lock(args.address)
    return contextlib.nullcontext()


def _not_reached(args, error: Exception) -> str:
    """One sentence instead of a traceback when the robot does not answer."""
    detail = str(error) or type(error).__name__
    if not hasattr(args, "address"):
        return detail
    return (
        f"no connection to {args.address}: {detail.rstrip('.')}. Is it switched on and near, and "
        "is no other program or phone connected to it?"
    )


def main(argv: list[str] | None = None) -> int:
    from bleak.exc import BleakError

    args = build_parser().parse_args(argv)
    try:
        with _reserve(args):
            return args.func(args)
    except KeyboardInterrupt:
        console.print("Stopped.")
        return 130
    except (BleakError, TimeoutError) as error:
        print(f"Error: {_not_reached(args, error)}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:  # SerialException and WhitelistError included
        print(f"Error: {error}", file=sys.stderr)
        return 1
