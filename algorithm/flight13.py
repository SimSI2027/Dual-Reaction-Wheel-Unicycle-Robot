# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Which model is the robot? Asked of flight 13 (3.8.0 under set 9, 2027-01-01), as flight12.py asks it of flight 12.

    python algorithm/flight13.py [2027-01-01-b]      # one session, about a minute; writes nothing

No model here has seen this flight: every number is a prediction on every run. There is no new fit.
"""
from __future__ import annotations

import sys

import data
import flight9
import flight12

if __name__ == "__main__":
    flight9.FLIGHT = sys.argv[1] if len(sys.argv) > 1 else "2027-01-01-a"
    data.WITH = data.FLIGHT_13
    print(flight9.FLIGHT)
    flight12.drive("all")
    flight12.robot("all")
    sys.exit(0)
