"""Shared test vectors (protocol/test-vectors.json), also used by the Balance Control app tests."""

import json
from pathlib import Path

VECTORS = json.loads(
    (Path(__file__).parents[2] / "protocol" / "test-vectors.json").read_text(encoding="utf-8")
)
LIMITS = VECTORS["limits"]
FRAMES = VECTORS["frames"]
TELEMETRY = VECTORS["telemetry"]


def frame_bytes(vector: dict) -> bytes:
    return bytes.fromhex(vector["hex"])


def label(vector: dict) -> str:
    return vector.get("text") or vector.get("why") or vector["hex"]
