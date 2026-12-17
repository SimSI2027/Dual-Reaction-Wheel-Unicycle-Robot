# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Is an image really what a read-out of the chip holds? Compares two files on this PC, nothing else (BENCH-GUIDE).

    python firmware/scripts/same_image.py bench_look.bin read-out.bin              # the image at the start of the flash
    python firmware/scripts/same_image.py backup.bin read-out.bin --whole          # two read-outs: every byte, same length
    python firmware/scripts/same_image.py open-firmware-2.0.0-whole-chip.bin read-out.bin --started   # it has run since: without the bootloader's own notes

Exit status 0 = the same. Prints the SHA-256 of both files, to be written down.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path


NOTES = range(0x8010, 0x9000)  # boot state behind its first record: the bootloader adds one at every start of a firmware on trial (07-bootloader, BL-3)


def differences(image: bytes, flash: bytes, whole: bool, started: bool = False) -> int:
    """Bytes of the image that the flash does not hold; a missing byte counts."""
    length = max(len(image), len(flash)) if whole else len(image)
    return sum(image[k:k + 1] != flash[k:k + 1] for k in range(length) if not (started and k in NOTES))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("image", type=Path)
    parser.add_argument("flash", type=Path)
    parser.add_argument("--whole", action="store_true")
    parser.add_argument("--started", action="store_true")
    args = parser.parse_args(argv)
    image, flash = args.image.read_bytes(), args.flash.read_bytes()
    for name, data in ((args.image.name, image), (args.flash.name, flash)):
        print(f"{name}: {len(data)} bytes, SHA-256 {hashlib.sha256(data).hexdigest()}")
    if not image:
        print("DIFFERENT: the image is empty")
        return 1
    n = differences(image, flash, args.whole, args.started)
    print("the same" if n == 0 else f"DIFFERENT in {n} bytes")
    return 0 if n == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
