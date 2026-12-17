# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The clean-room guard (docs/firmware-spec/CLEANROOM.md). Claude Code runs it before every tool call of an ordinary
session, because `.claude/settings.json` says so; a session started with bench.ps1 does not load that file.

The rules in that file stop the file tools. They cannot see what a shell command opens, so this looks at the commands too:
no path to the private folder, to a local folder or to vendor material, no recursive search from a folder above one, no
other session's transcript, no way into bench mode. It catches a mistake, not a program written to get round it.

Exit code 2 blocks the call; a crash blocks it too ("onFailure": "block"). Standard library only.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

PATH_FIELDS = {"file_path", "notebook_path", "path", "paths", "cwd"}
FORBIDDEN = {
    "the private folder": r"drw-unicycle|drw_private|/private(?=/|$|[\s;|&)])|(?<![\w.-])private/",
    "a local folder": r"(?<![\w-])\.local(?:-moved)?(?![\w.-])",
    "vendor material": r"/vendor(?=/|$|[\s;|&)])|(?<![\w.-])vendor/|unicycle-backup",
    "bench mode": r"setting-sources|(?<![\w-])bench\.ps1",
}
TRANSCRIPTS = re.compile(r"\.claude/(?:projects|history)\b")
# Commands that open whatever they find below a folder. git grep and git ls-files only see what is in git.
RECURSIVE = re.compile(
    r"(?<!git )\bgrep\b[^|;&]*\s(?:-[A-Za-z]*[rR]|--(?:dereference-)?recursive)|\brg\b[^|;&]*\s(?:-u|--no-ignore)|\bfind\s"
    r"|\bls\b[^|;&]*\s-[A-Za-z]*R|\bcp\b[^|;&]*\s-[A-Za-z]*[rRa]|\btar\b[^|;&]*\s-?[A-Za-z]*c|(?i:-recurse\b|\b(?:robocopy|xcopy)\b)",
)
ROOT = Path(__file__).resolve().parent.parent
KEPT_AWAY = [ROOT / ".local-moved", ROOT.parent.parent / "Private" / "DRW-Unicycle"]
if os.environ.get("DRW_PRIVATE"):
    KEPT_AWAY.append(Path(os.path.abspath(os.environ["DRW_PRIVATE"])))


def plain(text: str) -> str:
    """Lower case, forward slashes, no quotes: one spelling for both shells."""
    return re.sub(r"['\"`]", "", text.replace("\\", "/")).lower()


def texts(value, field: str = ""):
    """(is a path, text) of every path and every command in a tool call, at any depth."""
    if isinstance(value, dict):
        for name, inner in value.items():
            yield from texts(inner, name)
    elif isinstance(value, list):
        for inner in value:
            yield from texts(inner, field)
    elif isinstance(value, str) and (field in PATH_FIELDS or field == "command"):
        yield field != "command", value


def holds_one(folder: Path) -> bool:
    return any(kept.exists() and folder in kept.parents for kept in KEPT_AWAY)


def searched(command: str, cwd: Path) -> list[Path]:
    """The folders a command names, else the one it runs in."""
    named = []
    for word in re.split(r"[\s;|&()<>=,]+", re.sub(r"['\"`]", "", command)):
        drive = re.fullmatch(r"/([A-Za-z])(/.*)?", word)  # as Git Bash writes a drive
        place = f"{drive[1]}:{drive[2] or '/'}" if drive and os.name == "nt" else word
        if word and not word.startswith("-") and (folder := Path(os.path.abspath(cwd / place))).is_dir():
            named.append(folder)
    return named or [cwd]


def reason(call: dict) -> str | None:
    """Why this call is not allowed in a clean-room session, or None."""
    session = str(call.get("session_id") or "no session").lower()
    tool_input = call.get("tool_input") or {}
    given = [(True, str(call.get("cwd") or "")), *texts(tool_input)]
    if call.get("tool_name") == "Glob" and isinstance(tool_input.get("pattern"), str):
        given.append((True, tool_input["pattern"]))
    for _, text in given:
        if any(kept.as_posix().lower() in plain(text) for kept in KEPT_AWAY):
            return "the private folder"
        for what, pattern in FORBIDDEN.items():
            if re.search(pattern, plain(text)):
                return what
        if TRANSCRIPTS.search(plain(text)) and session not in plain(text):
            return "the notes or the transcript of another session"
    cwd = Path(call.get("cwd") or ROOT)
    for is_path, text in given:
        if not is_path and RECURSIVE.search(re.sub(r"['\"`]", "", text)) and any(map(holds_one, searched(text, cwd))):
            return "a search from a folder that holds private material (use the Grep tool, git grep, or name a subfolder)"
    return None


def main() -> int:
    call = json.load(sys.stdin)
    if call.get("hook_event_name") == "SessionStart":
        print("CLEAN-ROOM MODE (the default). This session may work on the open firmware and never sees the private folder or vendor "
              "material: follow docs/firmware-spec/CLEANROOM.md. For app and bench work that needs them the owner starts .\\bench.ps1.")
        if call.get("source") in ("resume", "fork"):
            print("This conversation was resumed. If anything above comes from a bench session, say so and stop: start a new one.")
        return 0
    if why := reason(call):
        print(f"Clean-room guard: blocked, this touches {why}. Do not look for another way. See docs/firmware-spec/CLEANROOM.md; "
              "work that needs it belongs in a bench session (.\\bench.ps1), started by the owner.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
