"""The privacy gate: a planted hit never reaches the remote, by `git push` or by push.ps1.

Every planted value is put together here at run time, so that this file holds none of them."""

import gzip
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / ".githooks"
PLANTED = {
    "device address": ":".join(["9C", "A5", "25", "0B", "7E", "31"]),
    "serial port": "COM" + "17",
    "absolute path": "D:" + "\\Work\\robot",
    "e-mail address": "someone" + "@" + "mail.example",
    "private word": "Plantedname",
}

pytestmark = [
    pytest.mark.real_time,
    pytest.mark.skipif(not shutil.which("git"), reason="needs git"),
]


class Clone:
    """A repository with the gate, and the bare remote it pushes to."""

    def __init__(self, folder):
        self.path, self.remote = folder / "clone", folder / "remote.git"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env |= {
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "USER": PLANTED["private word"],  # stands in for this PC's user name
            "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
        }
        self.path.mkdir()
        self.run("git", "init", "--bare", "-b", "main", str(self.remote))
        self.git("init", "-b", "main")
        self.git("config", "user.name", "ED")
        self.git("config", "user.email", "1+someone@users.noreply.github.com")
        self.git("remote", "add", "origin", str(self.remote))
        shutil.copytree(GATE, self.path / ".githooks", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(ROOT / "push.ps1", self.path)
        (self.path / ".gitattributes").write_text("* text=auto eol=lf\n", encoding="utf-8")
        self.git("config", "core.hooksPath", ".githooks")
        self.commit("notes.txt", "nothing personal\n")
        first = self.git("push", "origin", "main", check=False)
        assert first.returncode == 0, first.stderr

    def run(self, *command, check=True):
        return subprocess.run(
            command, cwd=self.path, env=self.env, check=check, capture_output=True, timeout=120,
            encoding="utf-8", errors="replace",
        )  # fmt: skip

    def git(self, *args, check=True):
        return self.run("git", *args, check=check)

    def commit(self, name, content, message="A change"):
        data = content if isinstance(content, bytes) else content.encode()
        (self.path / name).write_bytes(data)
        self.git("add", "-A")
        self.git("commit", "-m", message)

    def published(self):
        return self.run("git", "--git-dir", str(self.remote), "for-each-ref").stdout

    def refused(self, *ref):
        """The push fails, says why, and the remote is exactly as it was."""
        before = self.published()
        push = self.git("push", "origin", *(ref or ("main",)), check=False)
        assert push.returncode != 0
        assert "PUSH BLOCKED" in push.stderr
        assert self.published() == before
        return push.stderr


@pytest.fixture
def clone(tmp_path):
    return Clone(tmp_path)


def test_a_clean_commit_is_pushed(clone):
    before = clone.published()
    clone.commit("notes.txt", "still nothing personal, example AA:BB:CC:DD:EE:FF\n")
    assert clone.git("push", "origin", "main", check=False).returncode == 0
    assert clone.published() != before


@pytest.mark.parametrize("kind", PLANTED)
def test_a_planted_hit_is_blocked(clone, kind):
    clone.commit("notes.txt", f"seen on {PLANTED[kind]} today\n")
    assert kind.split()[0] in clone.refused()


def test_a_hit_that_a_later_commit_removes_is_still_blocked(clone):
    clone.commit("notes.txt", f"port {PLANTED['serial port']}\n")
    clone.commit("notes.txt", "port removed\n")
    clone.refused()


def test_a_hit_in_the_message_the_file_name_or_the_author_is_blocked(clone):
    clone.commit("notes.txt", "a\n", message=f"Tried {PLANTED['serial port']}")
    assert "message" in clone.refused()
    clone.git("commit", "--amend", "-m", "Tried it")
    clone.commit(f"{PLANTED['private word']}.txt", "b\n")
    assert "file name" in clone.refused()
    clone.git("reset", "--hard", "HEAD~1")
    clone.git("commit", "--amend", "--no-edit", f"--author=ED <{PLANTED['e-mail address']}>")
    assert "author" in clone.refused()


def test_a_hit_in_a_new_branch_a_tag_or_a_packed_recording_is_blocked(clone):
    clone.git("tag", "-a", "v1", "-m", f"from {PLANTED['absolute path']}")
    assert "tag" in clone.refused("v1")
    clone.git("switch", "-c", "other")
    clone.commit("run.csv.gz", gzip.compress(f"1,{PLANTED['device address']}\n".encode()))
    assert "unpacked" in clone.refused("other")


def test_a_hit_made_only_in_a_merge_is_blocked(clone):
    clone.git("switch", "-c", "other")
    clone.commit("other.txt", "fine\n")
    clone.git("switch", "main")
    clone.commit("main.txt", "fine\n")
    clone.git("merge", "--no-commit", "--no-ff", "other")
    clone.commit("notes.txt", f"{PLANTED['e-mail address']}\n", message="Merge")
    clone.refused()


def test_a_broken_scan_blocks(clone):
    (clone.path / ".githooks" / "privacy_scan.py").unlink()
    clone.commit("notes.txt", "fine\n")
    clone.refused()


@pytest.mark.skipif(not shutil.which("pwsh"), reason="needs PowerShell 7")
def test_the_push_script_blocks_by_itself_and_switches_the_hook_on(clone):
    push = ("pwsh", "-NoProfile", "-File", str(clone.path / "push.ps1"))
    clone.commit("notes.txt", "fine\n")
    clone.git("config", "--unset", "core.hooksPath")
    assert clone.run(*push, check=False).returncode == 0
    assert clone.git("config", "core.hooksPath").stdout.strip() == ".githooks"
    before = clone.published()

    clone.commit("notes.txt", f"port {PLANTED['serial port']}\n")
    # no help from the hook:
    (clone.path / ".githooks" / "pre-push").write_bytes(b"#!/bin/sh\nexit 0\n")
    blocked = clone.run(*push, check=False)
    assert blocked.returncode != 0
    assert "PUSH BLOCKED" in blocked.stdout + blocked.stderr
    assert clone.published() == before
