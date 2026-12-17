"""The commands that only listen, or work on files. None of them can transmit."""

from __future__ import annotations

import asyncio
import json

from rich.markup import escape

from .bluetooth import bt_info, inspect
from .capture import baud_scan, capture, file_stamp, save_notifications
from .diff import diff_captures
from .folders import private_folder
from .ports import list_com_ports
from .recording import pack_leftovers, record_usb, require_usb_port
from .report import render
from .unicycle import summarize
from .views import console, new_table, save_json


def cmd_ports(args) -> int:
    ports = list_com_ports()
    if args.json:
        print(json.dumps(ports, indent=1))
        return 0
    if not ports:
        console.print("No COM ports found.")
        return 0
    table = new_table("Port", "VID:PID", "Kind", "Description", "HWID")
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
        table = new_table("Name", "Address", "RSSI", "Service UUIDs", "Manufacturer data")
        for d in result["ble_devices"]:
            table.add_row(
                escape(d["name"] or "-"),
                d["address"],
                str(d["rssi"]),
                "\n".join(d["uuids"]),
                "\n".join(f"{k}: {v}" for k, v in d["manufacturer_data"].items()),
            )
        console.print(table)
    save_json(result, args.out, "bt-info")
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
    save_json(result, args.out, "ble-inspect")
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
    table = new_table("Rank", "Baud", "Score", "Bytes", "Printable", "Entropy", "Frame", "Class")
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
    save_json(result, args.out, "baud-scan")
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


def cmd_uni_record(args) -> int:
    require_usb_port(args.port)
    pack_leftovers(args.out)
    console.print(f"Recording {escape(args.port)}, sending nothing. Ctrl+C ends it.")

    def show(seconds, frames, state):
        extra = f", battery {state['battery_v']:.1f} V, mode {state['mode']}" if state else ""
        console.print(f"{seconds:.0f} s, {frames} steps{extra}", end="\r")

    result = record_usb(args.port, args.out, args.seconds, show)
    rate = result["frames"] / result["seconds"] if result["seconds"] else 0
    console.print(
        f"{result['seconds']} s, {result['frames']} steps ({rate:.0f} a second), "
        f"{result['bad_checksums']} damaged. File: {escape(result['path'].name)}"
    )
    if not result["frames"]:
        console.print("Nothing arrived: is the robot's program running?")
    return 0 if result["frames"] else 3


def cmd_uni_decode(args) -> int:
    print(json.dumps(summarize(args.link, args.capture.read_bytes(), None), indent=1))
    return 0


def cmd_diff(args) -> int:
    result = diff_captures(args.captures)
    for c in result["captures"]:
        console.print(f"{c['label']}: {c['bytes']} bytes, {c['format']}")
    labels = [c["label"] for c in result["captures"]]
    table = new_table("Field", "Changed", *labels)
    for field in result["fields"][: args.limit]:
        table.add_row(
            escape(field["field"]),
            "YES" if field["changed"] else "",
            *[f"{s['mean']} [{s['min']:g}..{s['max']:g}]" if s else "-" for s in field["stats"]],
        )
    console.print(table)
    save_json(result, args.out, "diff")
    return 0


def cmd_report(args) -> int:
    text = render(args.input)
    output = args.output or private_folder() / "reports" / f"{args.input.stem}.md"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    console.print(f"Report written to {output.as_posix()}")
    return 0
