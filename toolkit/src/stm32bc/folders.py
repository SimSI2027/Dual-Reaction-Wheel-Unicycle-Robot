"""Where the toolkit puts what is never published: captures, reports and firmware dumps.

The owner keeps it outside the repository, in a folder of its own (docs/firmware-spec/CLEANROOM.md).
`.githooks/privacy_scan.py` looks for the same folder in the same order.
"""

from __future__ import annotations

import os
from pathlib import Path

VARIABLE = "DRW_PRIVATE"
REPOSITORY = Path(__file__).resolve().parents[3]
BESIDE = ("Private", "DRW-Unicycle")  # from the folder that holds the folder of the repository


def private_folder() -> Path:
    """The one the variable names, else the owner's, else `.local` in the current folder."""
    if named := os.environ.get(VARIABLE):
        return Path(named)
    beside = REPOSITORY.parent.parent.joinpath(*BESIDE)
    return beside if beside.is_dir() else Path(".local")
