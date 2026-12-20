"""Transmit guarantees.

Phase 1: serial stays receive-only and nothing else may transmit.
Phase 2: exactly one BLE write call exists, in transmit.py, aimed at the command
characteristic and carrying a whitelisted frame's bytes. Only the CLI and the keyboard
controller (drive.py) import it. The unicycle has its own write calls with the same limits in
uni_transmit.py, which only the CLI imports: one over BLE and one to an outgoing Bluetooth COM
port, which safety.py opens.
Phase 3: bootloader.py is the only other module that may open a serial port, write to it
or drive DTR/RTS (its read-only proof is in test_bootloader.py). Only the CLI imports it.
Delay test of the open firmware (2026-12-19): bench_push.py may write five kinds of text line to an
outgoing Bluetooth port, for the bench program only (test_bench_push.py). Nothing here imports it.
"""

import ast
from pathlib import Path

import pytest
from fakes import FakeSerial, factory

from stm32bc import transmit, uni_transmit
from stm32bc.safety import ListenOnlyPort

SOURCES = sorted(Path(__file__).parents[1].joinpath("src", "stm32bc").rglob("*.py"))

TRANSMIT_MODULES = {  # module: (name of its target constant, its value)
    "transmit.py": ("COMMAND_CHAR", "0000fff2-0000-1000-8000-00805f9b34fb"),
    "uni_transmit.py": ("UNI_COMMAND_CHAR", "0000ffe1-0000-1000-8000-00805f9b34fb"),
}
BOOTLOADER_MODULE = "bootloader.py"
SERIAL_MODULES = {"safety.py", BOOTLOADER_MODULE}
BLE_WRITE = "write_gatt_char"
FORBIDDEN_NAMES = {
    "write_gatt_descriptor",
    "send_break",
    "sendBreak",
    "break_condition",
    "setDTR",
    "setRTS",
    "write_value_async",
    "write_value_with_result_async",
}
FORBIDDEN_IMPORTS = {"socket", "winrt", "serial_asyncio"}


def trees():
    assert SOURCES
    return [(p.name, ast.parse(p.read_text(encoding="utf-8"))) for p in SOURCES]


def test_no_transmit_calls_anywhere():
    for name, tree in trees():
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                assert node.attr not in FORBIDDEN_NAMES, f"{name}:{node.lineno} {node.attr}"
                if node.attr == BLE_WRITE:
                    assert name in TRANSMIT_MODULES, f"{name}:{node.lineno} writes over BLE"
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert node.value not in FORBIDDEN_NAMES | {BLE_WRITE}, f"{name}:{node.lineno}"


@pytest.mark.parametrize("module", TRANSMIT_MODULES)
def test_single_ble_write_targets_command_characteristic(module):
    constant, uuid = TRANSMIT_MODULES[module]
    calls = [
        node
        for node in ast.walk(dict(trees())[module])
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == BLE_WRITE
    ]
    assert len(calls) == 1
    target, payload = calls[0].args
    assert isinstance(target, ast.Name) and target.id == constant
    assert isinstance(payload, ast.Attribute) and payload.attr == "data"  # a Frame's data only
    response = {k.arg: k.value for k in calls[0].keywords}["response"]
    assert isinstance(response, ast.Constant) and response.value is True
    owner = {"transmit.py": transmit, "uni_transmit.py": uni_transmit}[module]
    assert getattr(owner, constant) == uuid


def test_only_the_cli_imports_the_transmit_and_bootloader_modules():
    for name, tree in trees():
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                imported_module = node.module.split(".")[-1]
                assert imported_module != "bench_push", name  # firmware/scripts/push_runner.py only
                if imported_module in ("bootloader", "uni_drive"):
                    assert name == "cli.py", f"{name} imports {node.module}"
                if imported_module in ("drive", "uni_transmit"):  # uni_drive.py: keys and frames
                    assert name in ("cli.py", "uni_drive.py"), f"{name} imports {node.module}"
                if imported_module == "transmit":  # drive.py sends through transmit.Sender
                    assert name in ("cli.py", "drive.py"), f"{name} imports {node.module}"
            if isinstance(node, ast.ImportFrom) and node.level and not node.module:
                imported = {a.name for a in node.names}
                assert "bench_push" not in imported, name
                private = {"transmit", "bootloader", "drive", "uni_transmit", "uni_drive"}
                assert not imported & private or name == "cli.py", name


def test_only_safety_module_can_open_serial_ports():
    for name, tree in trees():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                modules = [node.module.split(".")[0]]
                if node.module == "serial.tools":  # enumeration only
                    assert [a.name for a in node.names] == ["list_ports"]
                    continue
            else:
                continue
            assert not FORBIDDEN_IMPORTS & set(modules), f"{name} imports {modules}"
            if "serial" in modules:
                assert name in SERIAL_MODULES, f"{name} must use ListenOnlyPort"


def test_safety_module_never_writes():
    tree = dict(trees())["safety.py"]
    used = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    assert not used & {"write", "writelines", "flush", "reset_output_buffer"}


def owners(tree):
    """Map each node to the name of its innermost enclosing function (None at module level)."""
    owner = {}
    for func in ast.walk(tree):  # breadth first: inner functions overwrite outer ones
        if isinstance(func, ast.FunctionDef):
            for node in ast.walk(func):
                owner[id(node)] = func.name
    return owner


def test_control_lines_are_never_asserted_outside_the_bootloader_sequences():
    for name, tree in trees():
        owner = owners(tree)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Assign | ast.AugAssign | ast.AnnAssign):
                continue
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Attribute) and target.attr in ("dtr", "rts"):
                    constant_false = (
                        isinstance(node.value, ast.Constant) and node.value.value is False
                    )
                    in_sequences = (name, owner.get(id(node))) == (BOOTLOADER_MODULE, "_set_lines")
                    assert constant_false or in_sequences, f"{name}:{node.lineno}"


def test_serial_writes_only_in_the_three_transmit_functions():
    senders = {"uni_transmit.py", "bench_push.py"}
    allowed = {(BOOTLOADER_MODULE, "_transmit")} | {(name, "transmit") for name in senders}
    seen = []
    for name, tree in trees():
        owner = owners(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr == "_handle":
                assert name in {"safety.py"} | senders, f"{name}:{node.lineno}"
            if name not in SERIAL_MODULES | senders:
                continue  # elsewhere .write means a log file; no port object is reachable there
            if isinstance(node, ast.Attribute) and node.attr in ("write", "writelines"):
                where = (name, owner.get(id(node)))
                assert where in allowed, f"{name}:{node.lineno}"
                seen.append(where)
    assert all(seen.count((name, "transmit")) == 1 for name in senders)


def test_unicycle_serial_write_carries_an_approved_frames_data():
    tree = dict(trees())["uni_transmit.py"]
    (call,) = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "write"
    ]
    (payload,) = call.args
    assert isinstance(payload, ast.Subscript) and not call.keywords  # one byte of frame.data
    assert isinstance(payload.value, ast.Attribute) and payload.value.attr == "data"


def test_listen_only_port_has_no_write_method():
    public = {n for n in dir(ListenOnlyPort) if not n.startswith("_")}
    assert public == {"read", "set_baud", "line_state", "close"}


def test_lines_are_inactive_before_port_is_opened():
    FakeSerial.instances.clear()
    with ListenOnlyPort("COM9", 115200, serial_factory=factory(data=b"hi")) as port:
        assert port.line_state == {"dtr": False, "rts": False}
        assert port.read() == b"hi"
        port.set_baud(9600)
    events = FakeSerial.instances[0].events
    opened = events.index(("open", None))
    before = events[:opened]
    for setting in ("dtr", "rts", "rtscts", "dsrdtr", "xonxoff"):
        assert (setting, False) in before
    assert ("port", "COM9") in before
    assert all(value is False for key, value in events if key in ("dtr", "rts"))
