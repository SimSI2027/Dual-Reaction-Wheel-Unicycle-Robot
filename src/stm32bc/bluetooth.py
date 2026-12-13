"""Bluetooth discovery: adapter check, BLE scan and read-only GATT inspection.

Allowed GATT operations: connect, discover, read, subscribe to notify/indicate.
Characteristic and descriptor writes are never used (enforced by tests).
"""

from __future__ import annotations

import asyncio
import json
import subprocess
from collections.abc import Callable

from . import __version__
from .capture import utc_now

_PNP_QUERY = (
    "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
    "@(Get-PnpDevice -Class Bluetooth -PresentOnly -ErrorAction SilentlyContinue | "
    "Select-Object FriendlyName,Status,InstanceId) | ConvertTo-Json -Compress"
)


def query_pnp() -> str:
    done = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", _PNP_QUERY],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )
    return done.stdout


def parse_pnp(output: str) -> dict:
    """Split PnP Bluetooth devices into radio adapters and paired remote devices."""
    if not output.strip():
        return {"adapters": [], "paired": [], "adapter_ok": False}
    items = json.loads(output)
    if isinstance(items, dict):
        items = [items]
    adapters, paired = [], []
    for item in items:
        instance = (item.get("InstanceId") or "").upper()
        entry = {"name": item.get("FriendlyName"), "status": item.get("Status")}
        if instance.startswith(("USB\\", "PCI\\", "ACPI\\", "UART\\")):
            adapters.append(entry)
        elif instance.startswith(("BTHENUM\\DEV_", "BTHLE\\DEV_")):
            transport = "ble" if instance.startswith("BTHLE") else "classic"
            paired.append({**entry, "transport": transport})
    return {
        "adapters": adapters,
        "paired": paired,
        "adapter_ok": any(a["status"] == "OK" for a in adapters),
    }


async def scan_ble(timeout: float, scanner=None) -> list[dict]:
    if scanner is None:
        from bleak import BleakScanner as scanner
    found = await scanner.discover(timeout=timeout, return_adv=True)
    devices = [
        {
            "name": adv.local_name or device.name,
            "address": device.address,
            "rssi": adv.rssi,
            "uuids": list(adv.service_uuids),
            "manufacturer_data": {
                f"0x{k:04X}": v.hex(" ") for k, v in adv.manufacturer_data.items()
            },
        }
        for device, adv in found.values()
    ]
    return sorted(devices, key=lambda d: d["rssi"], reverse=True)


def bt_info(
    scan_seconds: float = 8.0,
    pnp: Callable[[], str] = query_pnp,
    scanner=None,
) -> dict:
    result = {"kind": "bt-info", "time_utc": utc_now(), "tool_version": __version__}
    result.update(parse_pnp(pnp()))
    result["ble_devices"] = []
    result["ble_error"] = None
    if scan_seconds > 0:
        try:
            result["ble_devices"] = asyncio.run(scan_ble(scan_seconds, scanner))
        except Exception as error:  # WinRT raises assorted types when the radio is off
            result["ble_error"] = f"{type(error).__name__}: {error}"
    return result


async def inspect(address: str, seconds: float, client_factory=None) -> dict:
    """List services, read readable characteristics and listen to notifications."""
    if client_factory is None:
        from bleak import BleakClient as client_factory
    result = {
        "kind": "ble-inspect",
        "address": address,
        "time_utc": utc_now(),
        "tool_version": __version__,
        "listen_s": seconds,
        "services": [],
        "notifications": [],
    }
    async with client_factory(address) as client:
        subscribed = []
        loop = asyncio.get_running_loop()
        start = loop.time()

        def handler(uuid: str):
            def on_data(_sender, data: bytearray) -> None:
                result["notifications"].append(
                    {"t": round(loop.time() - start, 3), "uuid": uuid, "hex": bytes(data).hex(" ")}
                )

            return on_data

        for service in client.services:
            entry = {"uuid": service.uuid, "description": service.description, "chars": []}
            result["services"].append(entry)
            for char in service.characteristics:
                info = {"uuid": char.uuid, "properties": list(char.properties)}
                entry["chars"].append(info)
                if "read" in char.properties:
                    try:
                        info["value_hex"] = bytes(await client.read_gatt_char(char)).hex(" ")
                    except Exception as error:
                        info["read_error"] = type(error).__name__
                if {"notify", "indicate"} & set(char.properties):
                    try:
                        await client.start_notify(char, handler(char.uuid))
                        subscribed.append(char)
                    except Exception as error:
                        info["subscribe_error"] = type(error).__name__
        if subscribed:
            await asyncio.sleep(seconds)
            for char in subscribed:
                try:
                    await client.stop_notify(char)
                except Exception:  # device may already be gone
                    pass
    return result
