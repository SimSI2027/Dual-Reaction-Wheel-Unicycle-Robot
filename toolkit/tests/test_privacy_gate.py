"""The privacy gate: a planted hit never reaches the remote, by `git push` or by scripts/push.ps1.

Every planted value is put together here at run time, so that this file holds none of them."""

import gzip
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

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
        self.env.pop("DRW_PRIVATE", None)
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
        (self.path / "scripts").mkdir()
        shutil.copy(ROOT / "scripts" / "push.ps1", self.path / "scripts")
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
    push = clone.git("push", "origin", "main", check=False)
    assert push.returncode == 0
    assert "private words were NOT known here" in push.stderr  # no private folder: it says so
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


@pytest.mark.parametrize("by_name", [False, True])
def test_the_words_come_from_the_private_folder(clone, tmp_path, by_name):
    """Beside the projects, or where DRW_PRIVATE says. Without its list: no push."""
    beside = clone.path.parent.parent / "Private" / "DRW-Unicycle"
    folder = tmp_path / "elsewhere" if by_name else beside
    if by_name:
        clone.env["DRW_PRIVATE"] = str(folder)
    try:
        folder.mkdir(parents=True)
        clone.commit("notes.txt", "a word of the owner's own list: Zanzibarium\n")
        assert "privacy-words" in clone.refused()
        (folder / "private").mkdir()
        (folder / "private" / "privacy-words.txt").write_text("\n", encoding="utf-8")
        assert "is empty" in clone.refused()
        (folder / "private" / "privacy-words.txt").write_text("zanzibarium\n", encoding="utf-8")
        blocked = clone.refused()
        assert "a private word" in blocked
        assert "zanzibarium" not in blocked.lower()  # that there is a hit, never the word
        (folder / "private" / "privacy-words.txt").write_text("something else\n", encoding="utf-8")
        push = clone.git("push", "origin", "main", check=False)
        assert push.returncode == 0
        assert "private words were searched for too" in push.stderr
        assert "something" not in push.stderr
    finally:
        shutil.rmtree(beside.parent, ignore_errors=True)


def test_a_broken_scan_blocks(clone):
    (clone.path / ".githooks" / "privacy_scan.py").unlink()
    clone.commit("notes.txt", "fine\n")
    clone.refused()


# ---- the backstop on GitHub: what got past the gate ----------------------------------------------


def ci_scan(clone):
    scan = clone.run(sys.executable, "-I", ".githooks/privacy_scan.py", "--ci", check=False)
    for value in PLANTED.values():
        assert value not in scan.stdout + scan.stderr  # the log is public
    return scan


def test_the_scan_on_github_passes_a_clean_history(clone):
    signed = "Signed-off-by: dependabot[bot] <support@github.com>"
    clone.commit("notes.txt", "fine\n", message=f"Bump\n\n{signed}")
    clone.git("tag", "-a", "v1", "-m", "Version 1")
    scan = ci_scan(clone)
    assert scan.returncode == 0, scan.stdout + scan.stderr
    assert "2 commits" in scan.stdout


# Without the private words: those are only on the owner's PC.
@pytest.mark.parametrize("kind", [k for k in PLANTED if k != "private word"])
def test_the_scan_on_github_fails_on_what_no_verify_let_through(clone, kind):
    clone.commit("notes.txt", f"seen on {PLANTED[kind]} today\n")
    clone.commit("notes.txt", "removed again\n")
    clone.git("push", "--no-verify", "origin", "main")  # past the gate
    scan = ci_scan(clone)
    assert scan.returncode == 1
    assert kind in scan.stdout


def test_the_scan_on_github_looks_at_other_branches_and_at_tags(clone):
    clone.git("switch", "-c", "other")
    clone.commit("notes.txt", f"{PLANTED['device address']}\n")
    clone.git("push", "--no-verify", "origin", "other")
    clone.git("switch", "main")
    clone.git("branch", "-D", "other")
    assert ci_scan(clone).returncode == 1
    clone.git("push", "origin", "--delete", "other")
    assert ci_scan(clone).returncode == 0
    clone.git("tag", "-a", "v1", "-m", f"from {PLANTED['absolute path']}")
    assert "tag" in ci_scan(clone).stdout


def test_the_scan_on_github_refuses_half_a_history(clone, tmp_path):
    clone.commit("notes.txt", "fine\n")
    clone.git("push", "origin", "main")
    shallow = tmp_path / "shallow"
    clone.run("git", "clone", "--quiet", "--depth", "1", clone.remote.as_uri(), str(shallow))
    clone.path = shallow
    scan = ci_scan(clone)
    assert scan.returncode != 0
    assert "fetch-depth" in scan.stderr


def test_the_workflow_runs_it_on_every_push_and_pull_request():
    file = ROOT / ".github" / "workflows" / "privacy.yml"
    workflow = yaml.safe_load(file.read_text(encoding="utf-8"))
    events = workflow[True]  # YAML reads the key "on" as yes
    assert events["push"] is None  # no filter: every branch, every tag
    assert events["pull_request"] is None
    assert "concurrency" not in workflow
    (job,) = workflow["jobs"].values()
    assert "if" not in job
    assert "continue-on-error" not in job
    assert job["steps"][0]["with"]["fetch-depth"] == 0
    assert job["steps"][-1]["run"] == "python3 -I .githooks/privacy_scan.py --ci"
    assert not any({"if", "continue-on-error"} & step.keys() for step in job["steps"])


@pytest.mark.skipif(not shutil.which("pwsh"), reason="needs PowerShell 7")
def test_the_push_script_blocks_by_itself_and_switches_the_hook_on(clone):
    push = ("pwsh", "-NoProfile", "-File", str(clone.path / "scripts" / "push.ps1"))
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
