# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The scan CLEANROOM.md asks for before every commit: no name of the robot's original program, no device address,
no serial port, no user or machine name, no absolute path in what is being added.

    python firmware/scripts/privacy_scan.py            # the staged change
    python firmware/scripts/privacy_scan.py main..HEAD # a range of commits

The names of the original program are not listed here: they are read, at run time, from the backticked words of the
two public notes that quote them. Exit code 1 if anything is found.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
NOTES = ["docs/devices/unicycle/protocol.md", "docs/devices/unicycle/findings.md"]
PLAIN_WORDS = {"stop", "neutral", "forward", "auto", "start", "page", "back"}  # ordinary words that also appear in backticks

PATTERNS = {
    "device address": re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b"),
    "serial port": re.compile(r"\bCOM\d+\b|/dev/(?:tty|cu\.)\w+"),
    "absolute path": re.compile(r"\b[A-Za-z]:\\[A-Za-z]|\b[A-Za-z]:/[A-Za-z]|/Users/|/home/\w"),
    "e-mail address": re.compile(r"[\w.+-]+@(?!users\.noreply\.github\.com)[\w-]+\.[\w.]+"),
}


def quoted_names() -> set[str]:
    names = set()
    for note in NOTES:
        for word in re.findall(r"`([A-Za-z_][A-Za-z0-9_.]*)`", (ROOT / note).read_text(encoding="utf-8")):
            looks_like_code = "_" in word or re.search(r"\.(c|h|hex|apk)$", word) or re.search(r"[a-z][A-Z]|[A-Za-z]\d", word)
            if len(word) >= 5 and looks_like_code and word.lower() not in PLAIN_WORDS and not word.endswith(".md"):
                names.add(word)
    return names


def added_lines(spec: list[str]) -> list[tuple[str, str]]:
    diff = subprocess.run(["git", "diff", "--unified=0", "--no-color", *spec], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", check=True).stdout
    out, name = [], "?"
    for line in diff.splitlines():
        if line.startswith("+++ "):
            name = line[6:] if line.startswith("+++ b/") else line[4:]
        elif line.startswith("+") and not line.startswith("+++"):
            out.append((name, line[1:]))
    return out


def main() -> int:
    spec = sys.argv[1:] or ["--cached"]
    names = quoted_names()
    name_re = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(sorted(map(re.escape, names), key=len, reverse=True)) + r")(?![A-Za-z0-9_])")
    local = [v for v in (os.environ.get("USERNAME"), os.environ.get("USER"), os.environ.get("COMPUTERNAME")) if v and len(v) >= 3]
    local_re = re.compile("|".join(re.escape(v) for v in local), re.IGNORECASE) if local else None
    found = 0
    lines = added_lines(spec)
    for name, text in lines:
        if name.endswith("privacy_scan.py"):
            continue  # this file holds the patterns themselves
        hits = [f"name of the original program: {m.group(1)}" for m in name_re.finditer(text)]
        hits += [f"{what}: {m.group(0)}" for what, rx in PATTERNS.items() for m in rx.finditer(text)]
        if local_re and local_re.search(text):
            hits.append("this machine's user or computer name")
        for hit in hits:
            found += 1
            print(f"{name}: {hit}")
    print(f"privacy scan: {len(lines)} added lines, {len(names)} quoted names checked, {found} found")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
