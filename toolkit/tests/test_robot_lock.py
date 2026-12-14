"""One controlling program per robot, and short answers when a robot is not there."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from bleak.exc import BleakDeviceNotFoundError, BleakError
from vectors import VECTORS

from stm32bc import cli, robot_lock
from stm32bc.robot_lock import RobotBusy, lock_name, robot_address

ADDRESS = "02:00:00:00:00:01"
WINDOWS = pytest.mark.skipif(sys.platform != "win32", reason="the lock is a Windows object")


def test_the_name_is_the_one_the_app_uses():
    names = VECTORS["robot_lock"]["names"]
    assert names
    for vector in names:
        assert lock_name(vector["address"]) == vector["name"]
        assert lock_name(vector["address"].lower().replace(":", "-")) == vector["name"]
        assert vector["address"].replace(":", "").lower() not in vector["name"].lower()


def test_a_com_port_and_ble_share_the_lock():
    ports = [
        {"device": "COM5", "hwid": "BTHENUM\\{1}_LOCALMFG&0000\\7&1&0&000000000000_00000001"},
        {"device": "COM6", "hwid": "BTHENUM\\{1}_LOCALMFG&0046\\7&1&0&020000000001_C00000000"},
        {"device": "COM7", "hwid": "USB VID:PID=1A86:7523"},
    ]
    assert robot_address("com6", ports) == ADDRESS
    assert robot_address("COM7", ports) == "COM7"
    assert robot_address("COM9", ports) == "COM9"
    assert robot_address(ADDRESS, ports) == ADDRESS


@WINDOWS
def test_the_second_program_is_refused_until_the_first_ends():
    hold = (
        "import sys; from stm32bc.robot_lock import robot_lock\n"
        f"with robot_lock({ADDRESS!r}): print('held', flush=True); sys.stdin.read()"
    )
    first = subprocess.Popen(
        [sys.executable, "-c", hold],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env={**os.environ, "PYTHONPATH": str(Path(cli.__file__).parents[1])},
    )
    try:
        assert first.stdout.readline().strip() == "held"
        with pytest.raises(RobotBusy, match="another program"), robot_lock.robot_lock(ADDRESS):
            pytest.fail("two programs control one robot")
    finally:
        first.kill()  # a crash gives it back as well
        first.communicate()
    with robot_lock.robot_lock(ADDRESS):
        pass


COMMANDS = {
    "cmd_send": ["send", ADDRESS, "--family", "firmware", "--action", "stop"],
    "cmd_drive": ["drive", ADDRESS],
    "cmd_uni_tune": ["uni", "tune", ADDRESS, "pitch_d", "40"],
    "cmd_uni_drive": ["uni", "drive", ADDRESS],
}


@pytest.mark.parametrize(
    "command", [*COMMANDS.values(), ["uni", "check", ADDRESS], ["uni", "send", ADDRESS, "page"]]
)
def test_every_sending_command_takes_the_lock(command, monkeypatch, capsys):
    def busy(target):
        assert target == ADDRESS
        raise RobotBusy("another program has it")

    monkeypatch.setattr(cli, "robot_lock", busy)
    assert cli.main(command) == 1
    assert "another program has it" in capsys.readouterr().err


@pytest.mark.parametrize("command", [["monitor", ADDRESS], ["uni", "send", ADDRESS, "stop"]])
def test_reading_and_a_plain_stop_never_wait(command, monkeypatch, tmp_path):
    async def unreachable(*_args, **_kwargs):
        raise BleakError("not there")

    monkeypatch.setattr(cli, "robot_lock", lambda _t: pytest.fail("needs no lock"))
    monkeypatch.setattr(cli, "watch", unreachable)
    monkeypatch.setattr(cli, "run_uni_send", unreachable)
    assert cli.main([*command, "--out", str(tmp_path)]) == 1


@pytest.mark.parametrize(
    "error", [BleakDeviceNotFoundError(ADDRESS, "Device was not found."), TimeoutError()]
)
@pytest.mark.parametrize(
    "command", [["monitor", ADDRESS], ["uni", "monitor", ADDRESS], ["drive", ADDRESS]]
)
def test_a_missing_robot_gives_one_sentence(command, error, monkeypatch, capsys, tmp_path):
    async def unreachable(*_args, **_kwargs):
        raise error

    monkeypatch.setattr(cli, "watch", unreachable)
    monkeypatch.setattr(cli, "run_drive", unreachable)
    monkeypatch.setattr(cli, "windows_key_reader", lambda *a, **k: None)
    assert cli.main([*command, "--out", str(tmp_path)]) == 1
    message = capsys.readouterr().err
    assert ADDRESS in message and "switched on" in message
    assert "Traceback" not in message and len(message.strip().splitlines()) == 1


def test_the_protocol_files_are_found_from_any_folder(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    assert Path(cli.WHITELIST).exists() and Path(cli.UNI_PROFILE).exists()
    assert cli.main(["candidates"]) == 0
    assert "firmware" in capsys.readouterr().out
