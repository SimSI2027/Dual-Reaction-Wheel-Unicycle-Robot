"""Phase 3: the bootloader client is read-only by construction (docs/guides/safety.md).

The checks here do not trust the module's own whitelist: the forbidden set is AN3155's
command table minus the four read commands, written out in fakes.py.
"""

import ast
import random
from pathlib import Path

import pytest
from fakes import CIRCUITS, NON_READ_COMMANDS, READ_COMMANDS, FakeBootloaderSerial

from stm32bc import bootloader as bl

SOURCE = Path(bl.__file__)
FLASH = bytes(random.Random(3).randrange(256) for _ in range(30 * 1024))


def make(**options):
    FakeBootloaderSerial.instances.clear()
    handle = bl.open_port("COM9", serial_factory=lambda: FakeBootloaderSerial(**options))
    return handle, bl.Bootloader(handle, sleep=handle.elapse)


def complement_pairs(stream: bytes) -> set[int]:
    return {a for a, b in zip(stream, stream[1:], strict=False) if a ^ b == 0xFF}


def assert_read_only(stream: bytes) -> None:
    """At every byte offset (any desync), no non-read command appears on the wire."""
    assert not complement_pairs(stream) & NON_READ_COMMANDS


# Byte level ---------------------------------------------------------------------------


def test_full_dump_puts_only_read_commands_on_the_wire():
    handle, client = make(flash=FLASH, flash_kb=32)
    result = bl.run_dump(client)
    assert result["stopped"] is None and result["reads_match"]
    assert result["image"] == FLASH.ljust(32 * 1024, b"\xff")
    assert set(handle.commands) <= READ_COMMANDS
    assert set(result["opcodes_sent"]) <= READ_COMMANDS
    assert bytes(client.sent) == bytes(handle.received)
    assert_read_only(bytes(handle.received))
    assert handle.mode == "app" and (handle.dtr, handle.rts) == (False, False)


def test_guard_refuses_every_non_read_command_anywhere():
    for opcode in NON_READ_COMMANDS:
        pair = bytes((opcode, opcode ^ 0xFF))
        for prefix in (b"", b"\x08\x00", b"\x7f"):
            with pytest.raises(bl.UnsafeFrame):
                bl.check_frame(None, prefix + pair)
        with pytest.raises(bl.UnsafeFrame):  # across a frame boundary
            bl.check_frame(opcode, bytes((opcode ^ 0xFF, 0x00)))
        with pytest.raises(bl.UnsafeFrame):
            bl.command_frame(opcode)


def test_safe_pair_bytes_include_no_non_read_command():
    assert not bl.SAFE_PAIR_FIRST & NON_READ_COMMANDS
    assert bl.READ_OPCODES == READ_COMMANDS


def test_every_allowed_read_is_frameable_and_read_only():
    reads = [(a, bl.BLOCK) for a in range(bl.FLASH_BASE, bl.FLASH_LIMIT, bl.BLOCK)]
    reads += [(bl.FLASH_SIZE_REG, 2), (bl.UNIQUE_ID, 12), (bl.OPTION_BYTES, bl.SMALL_READ)]
    stream = bytearray(b"\x7f")
    for address, size in reads:
        bl.check_read(address, size)
        frames = [bl.command_frame(bl.READ_MEMORY), bl.address_frame(address)]
        frames.append(bl.length_frame(size))
        for frame in frames:
            bl.check_frame(stream[-1], frame)
            stream += frame
    assert_read_only(bytes(stream))


def test_random_reads_are_refused_before_any_byte_or_stay_read_only():
    rng = random.Random(7)
    handle, client = make(flash=FLASH, physical_kb=512)
    assert client.enter(bl.SEQUENCES[0])
    for _ in range(3000):
        address = rng.choice(
            [
                rng.randrange(1 << 32),
                bl.FLASH_BASE + rng.randrange(0x82000),  # crosses FLASH_LIMIT
                bl.FLASH_LIMIT + rng.randrange(-300, 300),
                bl.SYSTEM_BASE + rng.randrange(0x900),
            ]
        )
        size = rng.choice([rng.randrange(0, 300), bl.BLOCK, 1, 16, 17])
        before = len(handle.received)
        try:
            client.read_memory(address, size)
        except (ValueError, bl.UnsafeFrame):
            assert len(handle.received) == before  # refused locally: nothing sent
    assert_read_only(bytes(handle.received))
    assert set(handle.commands) <= READ_COMMANDS


# Behaviour ----------------------------------------------------------------------------


@pytest.mark.parametrize("protected_double", [False, True])
def test_readout_protection_stops_after_one_read_attempt(protected_double):
    handle, client = make(flash=FLASH, protected=True, double_nack=protected_double)
    result = bl.run_dump(client)
    assert result["stopped"].startswith("readout protection")
    assert "image" not in result
    assert handle.commands.count(0x11) == 1 and handle.commands[-1] == 0x11
    assert handle.received.endswith(b"\x11\xee")  # nothing sent after the refusal
    assert handle.mode == "app"


@pytest.mark.parametrize("circuit", [name for name in CIRCUITS if name != "none"])
def test_each_wiring_is_found_and_left_in_run_mode(circuit):
    own = [s for s in bl.SEQUENCES if s.name == circuit]
    for sequences in (own, bl.SEQUENCES):  # its own sequence, then the automatic search
        handle, client = make(flash=FLASH, circuit=circuit)
        result = bl.run_dump(client, sequences, id_only=True)
        assert result["sequence"] == circuit or sequences is bl.SEQUENCES
        assert result["chip_id"] == 0x412
        assert result["bootloader_version"] == 0x22
        assert handle.mode == "app" and (handle.dtr, handle.rts) == (False, False)


def test_no_bootloader_answer_releases_lines():
    handle, client = make(flash=FLASH, circuit="none")
    result = bl.run_dump(client)
    assert result["sequence"] is None and result["stopped"].startswith("no answer")
    assert handle.commands == [] and set(handle.received) == {0x7F}
    assert (handle.dtr, handle.rts) == (False, False)


def test_lines_inactive_and_8e1_before_open():
    handle, _client = make()
    opened = handle.events.index(("open", None))
    before = handle.events[:opened]
    for setting in ("dtr", "rts", "rtscts", "dsrdtr", "xonxoff"):
        assert (setting, False) in before
    assert ("parity", "E") in before and ("port", "COM9") in before


def test_reads_differ_is_reported():
    _handle, client = make(flash=FLASH, corrupt_second_read=True)
    result = bl.run_dump(client)
    assert result["reads_match"] is False


def test_flash_beyond_declared_size_is_probed():
    _handle, client = make(flash=FLASH + b"\x55" * 40 * 1024, flash_kb=32, physical_kb=128)
    result = bl.run_dump(client)
    assert len(result["image"]) == 32 * 1024
    assert len(result["beyond"]) == 96 * 1024 and result["beyond"][:4] == b"\x55" * 4
    _handle, client = make(flash=FLASH, flash_kb=32)
    result = bl.run_dump(client)
    assert result["beyond"] == b"" and "rejected" in result["beyond_note"]


def test_a_high_density_chip_is_read_in_full():
    flash = bytes(range(256)) * 4 * 256  # 256 KB, the unicycle's F103RC
    _handle, client = make(flash=flash, flash_kb=256, chip_id=0x414)
    result = bl.run_dump(client)
    assert result["image"] == flash and result["reads_match"] and result["beyond"] == b""


def test_identification_fields():
    _handle, client = make(flash=FLASH)
    result = bl.run_dump(client)
    assert result["flash_size_kb"] == 32
    assert result["unique_id"] == bytes(range(1, 13))
    assert result["readout_protection"] is False
    assert result["commands"][:4] == [0x00, 0x01, 0x02, 0x11]


# Source level -------------------------------------------------------------------------


def tree():
    return ast.parse(SOURCE.read_text(encoding="utf-8"))


def test_single_write_call_guarded_by_check_frame():
    module = tree()
    writes = [
        (func.name, node)
        for func in ast.walk(module)
        if isinstance(func, ast.FunctionDef)
        for node in ast.walk(func)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in ("write", "writelines", "send_break")
    ]
    assert [name for name, _node in writes] == ["_transmit"]
    transmit = next(
        f for f in ast.walk(module) if isinstance(f, ast.FunctionDef) and f.name == "_transmit"
    )
    first = transmit.body[0].value
    assert isinstance(first, ast.Call) and first.func.id == "check_frame"


def test_no_non_read_opcode_or_complement_in_source():
    banned = NON_READ_COMMANDS | {c ^ 0xFF for c in NON_READ_COMMANDS}
    for node in ast.walk(tree()):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            assert node.value not in banned, f"line {node.lineno}: {node.value:#04x}"
        if isinstance(node, ast.Constant) and isinstance(node.value, bytes):
            assert_read_only(node.value)


def test_no_write_erase_protect_or_go_functions():
    words = ("write", "erase", "protect", "unprotect", "go", "jump", "special", "checksum")
    for node in ast.walk(tree()):
        if isinstance(node, ast.FunctionDef | ast.ClassDef):
            parts = node.name.lower().strip("_").split("_")
            assert not set(parts) & set(words), node.name


def test_cli_dump_saves_image_and_sidecar(tmp_path, monkeypatch):
    import json

    from stm32bc import cli

    fake = {}

    def opener(port, baud):
        handle = bl.open_port(port, baud, serial_factory=lambda: FakeBootloaderSerial(flash=FLASH))
        fake["handle"] = handle
        return handle

    monkeypatch.setattr(cli, "list_com_ports", lambda: [{"device": "COM9", "kind": "ch340"}])
    monkeypatch.setattr(cli, "open_port", opener)
    monkeypatch.setattr(bl.time, "sleep", lambda s: fake["handle"].elapse(s))
    assert cli.main(["dump", "COM9", "--sequence", "auto", "--out", str(tmp_path)]) == 0
    image = next(tmp_path.glob("*_flash.bin")).read_bytes()
    meta = json.loads(next(tmp_path.glob("*_flash.json")).read_text(encoding="utf-8"))
    assert image == FLASH.ljust(32 * 1024, b"\xff")
    assert meta["chip_id"] == "0x412" and meta["bytes"] == 32 * 1024 and meta["reads_match"]
    assert set(meta["opcodes_sent"]) <= {"0x00", "0x01", "0x02", "0x11"}
    assert fake["handle"].mode == "app" and not fake["handle"].is_open
    monkeypatch.setattr(cli, "list_com_ports", lambda: [{"device": "COM9", "kind": "usb"}])
    assert cli.main(["dump", "COM9", "--out", str(tmp_path)]) == 1  # not the CH340


def test_manual_entry_touches_no_lines_and_auto_never_uses_it():
    handle, client = make(flash=FLASH, circuit="none")
    handle.mode = "bootloader"  # owner fitted the BOOT0 jumper and pressed RST
    result = bl.run_dump(client, [bl.MANUAL])
    assert result["sequence"] == "manual" and result["reads_match"]
    assert result["image"] == FLASH.ljust(32 * 1024, b"\xff")
    assert all(value is False for key, value in handle.events if key in ("dtr", "rts"))
    assert set(handle.commands) <= READ_COMMANDS
    assert_read_only(bytes(handle.received))
    assert bl.MANUAL not in bl.SEQUENCES
