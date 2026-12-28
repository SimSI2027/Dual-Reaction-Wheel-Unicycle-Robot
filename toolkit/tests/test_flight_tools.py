"""What a flight is read with (firmware/scripts): the gyro's calibration worked out again.

And a host test's name that does not exist. Reads and computes only."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "firmware" / "scripts"


@pytest.fixture(scope="module")
def gyro():
    sys.path.insert(0, str(SCRIPTS))
    try:
        import gyro as module

        yield module
    finally:
        sys.path.remove(str(SCRIPTS))


def test_the_calibration_is_worked_out_again_from_a_recording(gyro):
    assert gyro.self_test() == 0


def test_two_turns_for_three_are_told_and_the_two_results_compared(gyro):
    first, last = gyro.pretended(1.01, 0.0, (2, 3, -3)), gyro.pretended(1.02, 0.0)
    said = "\n".join(gyro.told(gyro.calibrations(first) + gyro.calibrations(last)))
    assert "asked again: +2.0 turns" in said
    assert "+1.00 % to the left" in said
    assert "they do not agree" in said


def test_a_scale_the_app_sent_is_read_from_its_frame(gyro):
    assert gyro.scale_of({"hex": "79 78 66 38 C8 0A 0D"}) == (56, -56)
    assert gyro.scale_of({"hex": "79786500100A0D"}) is None


def test_an_unknown_host_test_is_refused():
    ran = subprocess.run(
        [sys.executable, str(SCRIPTS / "host_tests.py"), "--only", "nonsense"],
        capture_output=True, text=True, timeout=60,
    )
    assert ran.returncode != 0
    assert "ALL PASSED" not in ran.stdout
    assert "no test is named" in ran.stderr
