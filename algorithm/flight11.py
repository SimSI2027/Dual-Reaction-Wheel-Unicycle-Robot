# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Which model is the robot? Asked of flight 11 (3.6.0, 2026-12-30, the evening), as flight10.py asks it of flight 10.

    python algorithm/flight11.py       # about a minute; writes nothing

No number of any candidate has seen this flight, params-flight10.json's neither: what is said here is a prediction, on every run of it.
"""
from __future__ import annotations

import sys

import data
import flight9
import flight10

if __name__ == "__main__":
    flight9.FLIGHT = "2026-12-30-b"
    data.WITH = data.FLIGHT_11
    flight10.drive("all")
    flight10.robot("all")
    sys.exit(0)
