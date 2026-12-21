# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The quick part of firmware/scripts/host_tests.py, for every push: source rules, unit tests and replay R1, without the simulated balance.

    python .github/scripts/firmware_quick.py [--sanitize]

The model tests, R7 and R8 take minutes and run every night (.github/workflows/campaign.yml). The script itself is under firmware/ and unchanged.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "firmware" / "scripts"))
import host_tests  # noqa: E402


def left_out() -> int:
    print("NOT RUN here: the model tests, R7 and R8 (every night, campaign.yml)")
    return 0


host_tests.model_tests = left_out

if __name__ == "__main__":
    sys.exit(host_tests.main())
