# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Shared set-up of the F1 review's studies. They run on the copy that make_lab.py makes (F1_LAB names it); nothing here changes the repository or touches a robot."""
import importlib
import os
import sys
from pathlib import Path

if not os.environ.get("F1_LAB"):
    sys.exit("set F1_LAB to the folder that make_lab.py made")
LAB = Path(os.environ["F1_LAB"]).resolve()
FW = LAB / "firmware"
OUT = LAB / "out"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(FW / "tests" / "model"))
sys.path.insert(0, str(FW / "scripts"))


def firmware(build: str = "model", defs: str = ""):
    """Builds (once per build folder) and loads the firmware library. defs: extra -D flags for the compiler."""
    os.environ["FW_MODEL_BUILD"] = build
    if defs:
        os.environ["CC"] = sys.executable.replace(chr(92), "/") + f" -m ziglang cc {defs}"  # needs: python -m pip install ziglang
    else:
        os.environ.pop("CC", None)
    import fwcore
    importlib.reload(fwcore)
    lib = fwcore.BUILD / ("fwsim.dll" if os.name == "nt" else "fwsim.so")
    if not lib.exists():
        lib = fwcore.build()
    return fwcore.Firmware(lib)
