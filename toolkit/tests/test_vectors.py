"""The toolkit agrees with the shared test vectors (protocol/test-vectors.json).

The Balance Control app (app/) checks the same file, so both transmit paths enforce the same
caps, frames and telemetry decoding.
"""

from pathlib import Path

import pytest
from vectors import FRAMES, LIMITS, TELEMETRY, VECTORS, frame_bytes, label

from stm32bc import drive, telemetry, transmit

FAMILY = transmit.load_whitelist(Path(__file__).parents[2] / "protocol" / "candidates.yaml")[
    "firmware"
]


def test_limits_match_the_code():
    assert transmit.MAX_DRIVE == LIMITS["max_speed"]
    assert transmit.MAX_STEER == LIMITS["max_steering"]
    assert transmit.MIN_BATTERY == LIMITS["min_battery"]
    assert transmit.LIVE_MAX_AGE == LIMITS["telemetry_max_age_s"]
    assert transmit.MIN_GAP == LIMITS["min_frame_gap_s"]
    assert transmit.STOP_TRIES == LIMITS["stop_tries"]
    assert transmit.SIDE_WHEEL_LIMIT == LIMITS["side_wheel_limit"]
    assert transmit.SIDE_ROLL_DRIFT == LIMITS["side_roll_drift"]
    assert drive.RESEND == LIMITS["resend_interval_s"]
    assert drive.INPUT_TIMEOUT == LIMITS["input_timeout_s"]
    assert list(telemetry.UPRIGHT_BAND) == LIMITS["upright_band"]
    assert list(telemetry.HELD_RANGE) == LIMITS["held_range"]


def test_gatt_layout_matches_the_code():
    gatt = VECTORS["gatt"]
    assert telemetry.SERVICE == gatt["service"]
    assert telemetry.TELEMETRY_CHAR == gatt["telemetry"]
    assert transmit.COMMAND_CHAR == gatt["command"]


@pytest.mark.parametrize("vector", FRAMES["verified"], ids=lambda v: v["action"])
def test_verified_frames_are_exactly_the_whitelist(vector):
    data = frame_bytes(vector)
    assert data == vector["text"].encode()
    assert FAMILY.frames[vector["action"]].data == data
    assert transmit.forbidden_reason(data) is None


def test_whitelist_has_no_frame_outside_the_vectors():
    assert set(FAMILY.frames) == {v["action"] for v in FRAMES["verified"]}


@pytest.mark.parametrize("vector", FRAMES["valid"], ids=label)
def test_valid_frames_are_allowed(vector):
    assert transmit.forbidden_reason(frame_bytes(vector)) is None


@pytest.mark.parametrize("vector", FRAMES["forbidden"], ids=label)
def test_forbidden_frames_are_refused(vector):
    assert transmit.forbidden_reason(frame_bytes(vector)) is not None


@pytest.mark.parametrize(
    "vector", FRAMES["verified"] + VECTORS["intents"], ids=lambda v: "+".join(v["keys"]) or "none"
)
def test_keys_map_to_the_same_actions(vector):
    assert drive.action_for(set(vector["keys"])) == vector["action"]


@pytest.mark.parametrize("vector", TELEMETRY["fast"], ids=lambda v: v["note"])
def test_fast_packets(vector):
    decoded = telemetry.decode(frame_bytes(vector))
    assert decoded == {
        "kind": "fast",
        "roll": vector["roll"],
        "gyro": vector["gyro"],
        "wheel": vector["wheel"],
    }


@pytest.mark.parametrize("vector", TELEMETRY["slow"], ids=lambda v: v["text"])
def test_slow_packets(vector):
    decoded = telemetry.decode(frame_bytes(vector))
    assert decoded == {
        "kind": "slow",
        "tag": vector["tag"],
        "raw": vector["raw"],
        "value": vector["value"],
    }


@pytest.mark.parametrize("vector", TELEMETRY["malformed"], ids=lambda v: v["why"])
def test_malformed_packets(vector):
    assert telemetry.decode(frame_bytes(vector)) is None


def test_recorded_pid_values_decode_to_the_baseline():
    packets = [f"{tag}{raw}".encode() for tag, raw in TELEMETRY["recorded_pid"].items()]
    feed = telemetry.Telemetry(lambda: 0.0)
    for packet in packets:
        feed.feed(packet)
    assert feed.tuning() == TELEMETRY["recorded_pid"]
