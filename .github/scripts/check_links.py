# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Does every link inside the repository lead somewhere?

    python .github/scripts/check_links.py

Two things, on the files git knows and nothing else (no network, a second or two):
- in every Markdown file, each relative link: the file or folder exists, and the heading it names is in it;
- in the code (comments included), each path such as docs/guides/safety.md or scripts/refit.py: the file exists, seen from the repository's root,
  from a folder the naming file is in, or from the firmware's or the data pack's folder.

Exit status 1 and one line for each link that is broken. Standard library only.
"""

from __future__ import annotations

import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODE = {".c", ".cs", ".csproj", ".h", ".html", ".js", ".json", ".ld", ".mjs", ".props", ".ps1", ".py", ".toml", ".xaml", ".yaml", ".yml"}
DATA = ("docs/research/data-pack/incoming/", "protocol/recording-example", "web/package-lock.json")  # what a machine wrote
LINK = re.compile(r"!?\[(?:[^\[\]]|\[[^\[\]]*\])*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)|^\s{0,3}\[[^\]]+\]:\s+<?(\S+?)>?\s*$|<(?:a|img|source)\b[^>]*?\b(?:href|src|srcset)=\"([^\"]+)\"", re.M)
# A path as a comment names it. The word before it must not make it a part of something longer.
PATH = re.compile(r"(?<![\w/\\.$}*-])((?:docs|firmware|protocol|toolkit|app|model|web|scripts|\.github|\.githooks)/[\w./-]*?[\w-]\.(?:md|py|toml|ya?ml|json|svg|png|gif|jpg|c|h|cs|xaml|ps1|mjs|js|glb))(?![\w*/<{-])")
MADE = ("docs/firmware/figures/", "web/dist/", "web/build/", "web/node_modules/", "model/renders/preview.png", "firmware/build/")  # a script writes them, or may
BASES = ("", "firmware", "docs/research/data-pack")
MADE_UP = {"toolkit/tests/test_cleanroom_guard.py"}  # names files that do not exist, on purpose


def tracked() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8")
    return sorted({name for name in out.split("\0") if name and (ROOT / name).is_file()})


def without_code(text: str) -> str:
    """The text with code blocks and code spans blanked, line for line: a link in them is an example."""
    def blank(match: re.Match) -> str:
        return re.sub(r"[^\n]", " ", match[0])

    text = re.sub(r"^(\s*)(```+|~~~+).*?^\s*\2\s*$", blank, text, flags=re.M | re.S)
    return re.sub(r"(`+)(?!`)[^\n]*?(?<!`)\1(?!`)", lambda m: "`" * len(m[0]), text)


def anchors(text: str) -> set[str]:
    """The names GitHub gives to the headings, and those set by hand."""
    found, seen = set(re.findall(r"<a\s+(?:id|name)=\"([^\"]+)\"", text)), {}
    fenced = re.sub(r"^(\s*)(```+|~~~+).*?^\s*\2\s*$", "", text, flags=re.M | re.S)
    for heading in re.findall(r"^#{1,6}\s+(.+?)\s*#*\s*$", fenced, flags=re.M):
        words = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", heading)  # a link in a heading counts by its words
        name = re.sub(r"[^\w\- ]", "", words.replace("`", "").replace("*", "").lower()).replace(" ", "-")
        count = seen.get(name, 0)
        seen[name] = count + 1
        found.add(f"{name}-{count}" if count else name)
    return found


def main() -> int:
    files = tracked()
    known = set(files) | {parent.as_posix() for name in files for parent in Path(name).parents}
    texts: dict[str, str] = {}
    broken, links = [], 0

    def read(name: str) -> str:
        if name not in texts:
            texts[name] = (ROOT / name).read_text(encoding="utf-8", errors="replace")
        return texts[name]

    for name in files:
        if name.startswith(DATA):
            continue
        suffix = Path(name).suffix.lower()
        if suffix == ".md":
            text = without_code(read(name))
            for match in LINK.finditer(text):
                target = next(group for group in match.groups() if group)
                if re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:|//", target):
                    continue
                links += 1
                line = text.count("\n", 0, match.start()) + 1
                path, _, heading = urllib.parse.unquote(target).partition("#")
                parts: list[str] = []
                for part in (Path(name).parent / path).as_posix().split("/") if path else name.split("/"):
                    if part == ".." and parts:
                        parts.pop()
                    elif part not in (".", ""):
                        parts.append(part)
                place = "/".join(parts) or "."
                if place not in known:
                    broken.append(f"{name}:{line}: {target}: no such file")
                elif heading and place.endswith(".md") and heading.lower() not in anchors(read(place)):
                    broken.append(f"{name}:{line}: {target}: no such heading")
        elif suffix in CODE and name not in MADE_UP:
            text = read(name)
            bases = {*BASES, *("" if parent == Path(".") else parent.as_posix() for parent in Path(name).parents)}
            for match in PATH.finditer(text):
                links += 1
                if not match[1].startswith(MADE) and not any((f"{base}/{match[1]}" if base else match[1]) in known for base in bases):
                    broken.append(f"{name}:{text.count(chr(10), 0, match.start()) + 1}: {match[1]}: no such file")

    print("\n".join(broken) if broken else f"{links} links and paths, all of them lead somewhere")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
