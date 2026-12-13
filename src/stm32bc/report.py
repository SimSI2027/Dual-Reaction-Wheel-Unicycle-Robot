"""Render any saved result (capture, scan, diff, Bluetooth) as markdown."""

from __future__ import annotations

import json
from pathlib import Path

from .analysis import analyse, parse_app_telemetry, parse_bike_telemetry
from .capture import hexdump_line
from .diff import load_capture, summarise
from .privacy import mask_address, scrub


def _table(headers: list[str], rows: list[list]) -> list[str]:
    def cell(value) -> str:
        return str("" if value is None else value).replace("|", "\\|")

    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows]
    return lines


def render_capture(meta: dict, data: bytes) -> list[str]:
    stats = analyse(data)
    out = [f"# Capture: {meta['label']}", ""]
    keys = ("port", "baud", "started_utc", "duration_s", "bytes", "dtr", "rts", "tool_version")
    out += _table(["Property", "Value"], [[k, meta.get(k)] for k in keys])
    out += ["", "## Analysis", ""]
    out += _table(["Metric", "Value"], [[k, v] for k, v in stats.items()])
    bike = parse_bike_telemetry(data)
    if bike:
        out += ["", "## Bike telemetry", ""]
        rows = [[name, *summarise(values).values()] for name, values in bike.items()]
        out += _table(["Field", "n", "mean", "std", "min", "max"], rows)
    frames = parse_app_telemetry(data)
    if frames:
        out += ["", f"## App-format telemetry ({len(frames)} frames, first 10)", ""]
        out += _table(list(frames[0]), [list(f.values()) for f in frames[:10]])
    if data:
        out += ["", "## First 256 bytes", "", "```"]
        out += [hexdump_line(data[i : i + 16]) for i in range(0, min(len(data), 256), 16)]
        out += ["```"]
    return out


def render_baud_scan(result: dict) -> list[str]:
    out = [f"# Baud scan on {result['port']}", ""]
    out += [f"Dwell {result['dwell_s']} s, DTR={result['dtr']}, RTS={result['rts']}.", ""]
    rows = [
        [r["baud"], r["score"], r["bytes"], r["printable_ratio"], r["entropy"], r["classification"]]
        for r in result["results"]
    ]
    out += _table(["Baud", "Score", "Bytes", "Printable", "Entropy", "Class"], rows)
    return out


def render_bt_info(result: dict) -> list[str]:
    out = ["# Bluetooth", "", f"Working adapter: {'yes' if result['adapter_ok'] else 'no'}", ""]
    out += _table(["Adapter", "Status"], [[a["name"], a["status"]] for a in result["adapters"]])
    # Names of paired and nearby devices can identify people, so only counts are reported.
    out += ["", f"Paired devices: {len(result['paired'])}"]
    out += [f"BLE devices seen: {len(result['ble_devices'])}"]
    if result.get("ble_error"):
        out += [f"BLE scan error: {result['ble_error']}"]
    return out


def render_ble_inspect(result: dict) -> list[str]:
    out = [f"# BLE inspection of {mask_address(result['address'])}", ""]
    for service in result["services"]:
        out += [f"## Service {service['uuid']} ({service['description']})", ""]
        rows = [
            [c["uuid"], ", ".join(c["properties"]), c.get("value_hex")] for c in service["chars"]
        ]
        out += _table(["Characteristic", "Properties", "Value"], rows) + [""]
    notes = result["notifications"]
    out += [f"## Notifications: {len(notes)} in {result['listen_s']} s", ""]
    out += _table(["t", "UUID", "Data"], [[n["t"], n["uuid"], n["hex"]] for n in notes[:40]])
    return out


def render_diff(result: dict) -> list[str]:
    labels = [c["label"] for c in result["captures"]]
    out = [f"# Capture comparison: {', '.join(labels)}", ""]
    out += _table(
        ["Capture", "Bytes", "Format"],
        [[c["label"], c["bytes"], c["format"]] for c in result["captures"]],
    )
    out += ["", "## Fields (mean [min..max])", ""]
    rows = []
    for field in result["fields"]:
        cells = [f"{s['mean']} [{s['min']:g}..{s['max']:g}]" if s else "-" for s in field["stats"]]
        rows.append([field["field"], "**yes**" if field["changed"] else "no", *cells])
    if rows:
        out += _table(["Field", "Changed", *labels], rows)
    else:
        out += ["No comparable fields were found."]
    return out


RENDERERS = {
    "baud-scan": render_baud_scan,
    "bt-info": render_bt_info,
    "ble-inspect": render_ble_inspect,
    "diff": render_diff,
}


def render(path: Path) -> str:
    if path.suffix == ".bin":
        lines = render_capture(*load_capture(path))
    else:
        result = json.loads(path.read_text(encoding="utf-8"))
        if result.get("kind") == "capture":
            lines = render_capture(*load_capture(path))
        elif result.get("kind") in RENDERERS:
            lines = RENDERERS[result["kind"]](result)
        else:
            raise ValueError(f"{path.name}: not a result file this tool understands")
    return scrub("\n".join(lines) + "\n")
