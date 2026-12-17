# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Nothing personal leaves this PC: scans every commit that is about to be pushed. Standard library only.

    python .githooks/privacy_scan.py origin/main..HEAD    # by hand, any range git knows
    python .githooks/privacy_scan.py --pre-push origin    # as the hook: the pushed refs on standard input
    python .githooks/privacy_scan.py --ci                 # on GitHub: the checked-out commit, every branch, every tag

Each commit is scanned on its own (added lines, file names, message, author), because a line that a later commit
removes is still published. Exit code 0 only if nothing was found; every error counts as a hit.
More words, one a line, can stand in `private/privacy-words.txt` of the private folder (never committed): the folder that
DRW_PRIVATE names, else the owner's beside the projects, else `.local`. A private folder without that file stops the scan.

On GitHub the scan knows the patterns only: the private words are on the owner's PC and stay there. It names the place and
the kind of a hit, never the value, because the log is public.
"""

from __future__ import annotations

import gzip
import os
import platform
import re
import subprocess
import sys

PATTERNS = {
    "device address": re.compile(r"(?<![0-9A-Fa-f])(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f])"),
    "serial port": re.compile(r"\bCOM\d+\b|/dev/(?:tty|cu\.)\w+"),
    "absolute path": re.compile(r"\b[A-Za-z]:\\{1,2}[A-Za-z]\w*(?:\\{1,2}\w+)?|\b[A-Za-z]:/[A-Za-z]\w*|/Users/\w+|/home/\w+"),
    "e-mail address": re.compile(r"[\w.+-]+(?:\[bot\])?@[\w-]+\.[\w.]+"),
}
# Invented values, exactly as the documentation and the tests write them. Nothing real goes in here.
EXAMPLES = {
    "AA:BB:CC:DD:EE:FF", "12:34:56:AB:CD:EF", "11:22:33:44:55:66", "0A:1B:2C:3D:4E:5F",
    "02:00:00:00:00:01", "02:AB:CD:EF:00:10", "noreply@github.com",
}  # fmt: skip
TEST_FOLDERS = ("toolkit/tests/", "app/tests/")  # the tests' serial ports are invented
# GitHub's own addresses: no-reply ones, and the one Dependabot signs its commits with.
IDENTITY = re.compile(r"(?:\d+\+)?[\w-]+(?:\[bot\])?@users\.noreply\.github\.com|(?:noreply|support)@github\.com")
# Everything up to here was scanned by hand on 2026-12-17. Its 84 hits, all from before the gate, are examples and invented names.
REVIEWED = "83dd0146083e459eb3b434ba9246dab9a53e57a1"
ZERO = re.compile(r"0+")


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


def text(data: bytes) -> str:
    return data.decode("utf-8", errors="replace")


def private_folder() -> tuple[str, bool]:
    """(folder, whether it must hold the words), as toolkit/src/stm32bc/folders.py finds it."""
    if named := os.environ.get("DRW_PRIVATE"):
        return named, True
    top = text(git("rev-parse", "--show-toplevel")).strip()
    beside = os.path.join(os.path.dirname(os.path.dirname(top)), "Private", "DRW-Unicycle")
    return (beside, True) if os.path.isdir(beside) else (os.path.join(top, ".local"), False)


def private_words() -> tuple[re.Pattern[str] | None, bool]:
    """(the words as one pattern, whether the owner's own list is among them)."""
    words = [os.environ.get(v, "") for v in ("USERNAME", "USER", "COMPUTERNAME")] + [platform.node()]
    words.append(os.path.basename(os.path.expanduser("~")))
    folder, must = private_folder()
    extra = os.path.join(folder, "private", "privacy-words.txt")
    if must and not os.path.isfile(extra):
        sys.exit("privacy scan: the private folder has no private/privacy-words.txt, so the private words are not known")
    listed: list[str] = []
    if os.path.exists(extra):
        with open(extra, encoding="utf-8-sig") as file:
            listed = [word for line in file if len(word := line.strip()) >= 3]
    if must and not listed:
        sys.exit("privacy scan: private/privacy-words.txt is empty, so the private words are not known")
    words = sorted({re.escape(w) for w in words + listed if len(w) >= 3}, key=len, reverse=True)
    return re.compile("|".join(words), re.IGNORECASE) if words else None, bool(listed)


class Scan:
    def __init__(self, public: bool = False) -> None:
        self.public = public
        self.private, self.listed = (None, False) if public else private_words()
        self.lines = 0
        self.hits: list[str] = []

    def line(self, where: str, line: str, file: str = "") -> None:
        self.lines += 1
        if self.private and self.private.search(line):
            self.hits.append(f"{where}: a private word (user, computer or a listed one)")
        for what, pattern in PATTERNS.items():
            if what == "serial port" and file.startswith(TEST_FOLDERS):
                continue
            for match in pattern.finditer(line):
                found = match.group(0)
                if found.upper() in EXAMPLES or found in EXAMPLES:
                    continue
                if what == "e-mail address" and IDENTITY.fullmatch(found):
                    continue
                self.hits.append(f"{where}: {what}" if self.public else f"{where}: {what}: {found}")

    def binary(self, where: str, data: bytes) -> None:
        if data[:2] == b"\x1f\x8b":
            for number, line in enumerate(text(gzip.decompress(data)).splitlines(), 1):
                self.line(f"{where} (unpacked) line {number}", line)
        elif self.private:
            for coding in ("latin-1", "utf-16-le"):
                if self.private.search(data.decode(coding, errors="replace")):
                    self.hits.append(f"{where}: a private word in a binary file")

    def commit(self, sha: str) -> None:
        short = sha[:8]
        author, committer, message = text(git("show", "-s", "--format=%an <%ae>%x00%cn <%ce>%x00%B", sha)).split("\0", 2)
        for who in (author, committer):
            self.line(f"{short} author", who)
        for line in message.splitlines():
            self.line(f"{short} message", line)
        # For a merge: only what the merge itself changed; its commits are scanned on their own.
        show = ["show", "--remerge-diff", "--no-renames", "--no-ext-diff", "--no-textconv", "--no-color", "--format="]
        for entry in text(git(*show, "--numstat", "-z", sha)).split("\0"):
            if entry.count("\t") < 2:
                continue
            added, _, name = entry.strip("\n").split("\t", 2)
            self.line(f"{short} file name", name)
            if added == "-" and git("ls-tree", sha, "--", f":(top,literal){name}"):
                self.binary(f"{short} {name}", git("cat-file", "blob", f"{sha}:{name}"))
        name, body = "", False
        for line in text(git("-c", "core.quotePath=false", *show, "--unified=0", sha)).split("\n"):
            if line.startswith("diff --git "):
                body = False
            elif line.startswith("@@"):
                body = True
            elif not body and line.startswith("+++ "):
                name = line[4:].strip().strip('"').removeprefix("b/")
            elif body and line.startswith("+"):
                self.line(f"{short} {name}", line[1:], name)


def exists(thing: str) -> bool:
    return subprocess.run(["git", "cat-file", "-e", thing], capture_output=True, check=False).returncode == 0


def online() -> tuple[list[str], list[str]]:
    """(commits, annotated tags) of everything that is on GitHub, after the part that was reviewed."""
    if text(git("rev-parse", "--is-shallow-repository")).strip() != "false":
        sys.exit("privacy scan: the whole history is needed (fetch-depth: 0)")
    seen = ["--not", REVIEWED] if exists(REVIEWED) else []
    commits = text(git("rev-list", "HEAD", "--remotes=origin", "--tags", *seen)).split()
    tags = text(git("for-each-ref", "--format=%(objecttype) %(objectname)", "refs/tags")).splitlines()
    return commits, [line.split()[1] for line in tags if line.startswith("tag ")]


def pushed(remote: str) -> tuple[list[str], list[str]]:
    """(commits, annotated tags) that the push would publish, from the lines git gives the hook."""
    commits, tags = [], []
    for line in sys.stdin.read().splitlines():
        _, local, _, known = line.split()
        if ZERO.fullmatch(local):
            continue  # a deletion publishes nothing
        seen = ["--not", f"--remotes={remote}"]
        if not ZERO.fullmatch(known) and exists(known):
            seen.append(known)
        commits += text(git("rev-list", local, *seen)).split()
        if text(git("cat-file", "-t", local)).strip() == "tag":
            tags.append(local)
    return list(dict.fromkeys(commits)), tags


def main(argv: list[str]) -> int:
    public = argv == ["--ci"]
    if public:
        commits, tags = online()
    elif len(argv) == 2 and argv[0] == "--pre-push":
        commits, tags = pushed(argv[1])
    elif argv and not argv[0].startswith("-"):
        commits, tags = text(git("rev-list", *argv)).split(), []
    else:
        print(__doc__)
        return 2
    scan = Scan(public)
    for sha in commits:
        scan.commit(sha)
    for tag in tags:
        for line in text(git("cat-file", "tag", tag)).splitlines():
            scan.line(f"tag {tag[:8]}", line)
    for hit in scan.hits:
        print(f"  {hit}")
    print(f"privacy scan: {len(commits)} commits, {scan.lines} lines, {len(scan.hits)} found")
    if not public:  # says that the list was used, never a word of it
        print(f"privacy scan: the owner's private words were {'searched for too' if scan.listed else 'NOT known here'}")
    return 1 if scan.hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
