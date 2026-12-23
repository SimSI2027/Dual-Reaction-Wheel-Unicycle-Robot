"""The clean-room guard: its rules are there, unchanged, and both start commands do what they say.

If one of these tests fails, a firmware session may be able to read the private folder. Change a
rule only together with docs/firmware-spec/CLEANROOM.md and with the owner's approval."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GUARD = ROOT / ".claude" / "cleanroom_guard.py"
KEPT_AWAY = (
    "//**/DRW-Unicycle/**",
    "//**/.local/**",
    "//**/.local-moved/**",
    "//**/Vendor/**",
    "//**/unicycle-backup/**",
    "~/.claude/projects/**/*.jsonl",
    "~/.claude/history.jsonl",
)


@pytest.fixture(scope="module")
def settings():
    return json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))


def test_the_rules_are_exactly_these(settings):
    assert settings["permissions"] == {
        "blockReadsOutsideWorkingDirectories": True,
        "deny": [f"{tool}({path})" for path in KEPT_AWAY for tool in ("Read", "Edit")],
    }
    assert settings["autoMemoryEnabled"] is False  # notes of other sessions stay out
    assert settings.keys() == {"$schema", "autoMemoryEnabled", "permissions", "hooks"}


def test_the_guard_runs_before_every_tool_and_blocks_when_it_fails(settings):
    run = {"type": "command", "command": "python", "timeout": 20}
    run["args"] = ["-I", "${CLAUDE_PROJECT_DIR}/.claude/cleanroom_guard.py"]
    assert settings["hooks"] == {
        "PreToolUse": [{"matcher": "*", "hooks": [run | {"onFailure": "block"}]}],
        "SessionStart": [{"hooks": [run]}],
    }


def test_the_rules_are_in_git():
    files = ["settings.json", "cleanroom_guard.py", "CLAUDE.md"]
    for name in files:
        found = subprocess.run(
            ["git", "check-ignore", "-q", f".claude/{name}"], cwd=ROOT, check=False
        )
        assert found.returncode == 1, f"{name} is ignored by git"


def test_only_bench_mode_leaves_the_rules_out():
    script = (ROOT / "bench.ps1").read_text(encoding="utf-8")
    code = re.sub(r"<#.*?#>", "", script, flags=re.DOTALL)
    assert "--setting-sources 'user,local'" in code
    assert "--append-system-prompt-file $rules" in code  # the safety rules hold there too
    assert ".claude/CLAUDE.md" in code
    assert "--disallowedTools 'Edit(/firmware/**)'" in code
    assert "dangerously" not in code


@pytest.mark.skipif(not shutil.which("pwsh"), reason="needs PowerShell 7")
def test_bench_mode_starts_claude_like_this(tmp_path):
    """A stand-in for claude writes down what it was given."""
    private = tmp_path / "private folder"
    out = tmp_path / "given.json"
    stand_in = f"ConvertTo-Json @($args) | Set-Content '{out}'; exit 7"
    (tmp_path / "claude.ps1").write_text(stand_in, encoding="utf-8")
    env = os.environ | {"DRW_PRIVATE": str(private)}
    env["PATH"] = str(tmp_path) + os.pathsep + env["PATH"]
    start = ["pwsh", "-NoProfile", "-File", str(ROOT / "bench.ps1"), "--continue"]
    without = subprocess.run(start, env=env, capture_output=True, timeout=60, check=False)
    assert without.returncode != 0  # no private folder, no bench session
    assert not out.exists()
    private.mkdir()
    assert subprocess.run(start, env=env, timeout=60, check=False).returncode == 7
    given = json.loads(out.read_text(encoding="utf-8-sig"))
    assert given[:6] == [
        "--add-dir", str(private), "--disallowedTools", "Edit(/firmware/**)",
        "--setting-sources", "user,local",
    ]  # fmt: skip
    assert given[6] == "--append-system-prompt-file"
    assert Path(given[7]).samefile(ROOT / ".claude" / "CLAUDE.md")
    assert given[8] == "--append-system-prompt"
    assert given[9].startswith("BENCH MODE")
    assert given[10:] == ["--continue"]


@pytest.mark.parametrize("name", ["CLAUDE.md", "CLEANROOM.md"])
def test_both_start_commands_are_written_down(name):
    folder = ".claude" if name == "CLAUDE.md" else "docs/firmware-spec"
    text = (ROOT / folder / name).read_text(encoding="utf-8")
    assert re.search(r"^claude\b", text, re.MULTILINE)
    assert re.search(r"^\.\\bench\.ps1\b", text, re.MULTILINE)


# ---- what the guard blocks -----------------------------------------------------------------------


@pytest.fixture
def guard(tmp_path, monkeypatch):
    """The guard in an invented tree: projects, the private folder beside them, an old copy."""
    monkeypatch.delenv("DRW_PRIVATE", raising=False)
    robot = tmp_path / "Projects" / "robot"
    for folder in ("firmware/core", "docs", ".claude", ".local-moved"):
        (robot / folder).mkdir(parents=True)
    (tmp_path / "Private" / "DRW-Unicycle" / "captures").mkdir(parents=True)
    copy = robot / ".claude" / GUARD.name
    copy.write_bytes(GUARD.read_bytes())

    def run(tool, folder=robot, **tool_input):
        call = {"hook_event_name": "PreToolUse", "session_id": "abc-1", "cwd": str(folder)}
        call |= {"tool_name": tool, "tool_input": tool_input}
        done = subprocess.run(
            [sys.executable, "-I", str(copy)],
            input=json.dumps(call), capture_output=True, text=True, timeout=60, check=False,
        )  # fmt: skip
        assert done.returncode in (0, 2), done.stderr
        assert bool(done.stderr) == (done.returncode == 2)
        return done.returncode == 2

    return run


@pytest.mark.parametrize(
    "command",
    [
        "cat ../../Private/DRW-Unicycle/private/LEDGER.md",
        "Get-Content ..\\..\\Private\\DRW-Unicycle\\Vendor\\notes.txt",
        "cat '../../private/drw-unicycle/x'",
        "ls ../../Private",
        "type $env:DRW_PRIVATE\\x",
        "cat .local/private/LEDGER.md",
        "head -5 .local-moved/fw/README.md",
        "python -c \"print(open('../../Private/DRW-Unicycle/x').read())\"",
        "strings Vendor/firmware/a.bin",
        "cat ~/unicycle-backup/a.bin",
        "cat ~/.claude/projects/robot/other.jsonl",
        "grep -rn gyro .",
        "grep -rn gyro ../..",
        "cd firmware && cat x; find ../../.. -name '*.c'",
        "find . -name '*.c'",
        "Get-ChildItem -Recurse -Filter *.c",
        "ls -R",
        "claude --setting-sources user -p hello",
        "pwsh -File bench.ps1",
    ],
)
@pytest.mark.parametrize("tool", ["Bash", "PowerShell", "Monitor"])
def test_a_command_that_reaches_for_it_is_blocked(guard, tool, command):
    assert guard(tool, command=command)


@pytest.mark.parametrize(
    "command",
    [
        "python firmware/scripts/host_tests.py",
        "git status --short && git grep -n vendor -- docs",
        "git commit -m 'The private key never leaves the PC; no vendor code'",
        "ls -ltr",
        "grep -rn gyro firmware docs",
        "find firmware -name '*.c'",
        "cat .claude/settings.local.json",
        "cat ~/.claude/projects/robot/abc-1/tool-results/a.txt",
        "cd app && dotnet test",
        ".\\scripts\\push.ps1",
    ],
)
def test_ordinary_work_goes_on(guard, command):
    assert not guard("Bash", command=command)


def test_the_file_tools_are_looked_at_too(guard, tmp_path):
    private = tmp_path / "Private" / "DRW-Unicycle"
    assert guard("Read", file_path=str(private / "private" / "LEDGER.md"))
    assert guard("Grep", pattern="gyro", path=str(private).upper())
    assert guard("Glob", pattern="../../Private/**/*.md")
    assert guard("Edit", file_path=".local/private/LEDGER.md", old_string="a", new_string="b")
    assert guard("mcp__files__send", files=[{"path": str(private / "a.bin")}])
    assert guard("Bash", folder=private / "captures", command="ls")
    assert not guard("Read", file_path="firmware/core/a.c")
    # What is written or searched for is no path:
    assert not guard("Grep", pattern="Vendor/|\\.local/", path="docs")
    assert not guard("Write", file_path="docs/a.md", content="never read .local/ or Vendor/")


def test_a_private_folder_elsewhere_is_known_by_the_variable(guard, tmp_path, monkeypatch):
    monkeypatch.setenv("DRW_PRIVATE", str(tmp_path / "elsewhere"))
    assert guard("Read", file_path=str(tmp_path / "elsewhere" / "a.txt"))


def test_a_call_it_cannot_read_is_not_let_through():
    done = subprocess.run(
        [sys.executable, "-I", str(GUARD)], input="{", capture_output=True, text=True, check=False
    )
    assert done.returncode != 0  # with "onFailure": "block" that blocks


@pytest.mark.parametrize("source", ["startup", "resume"])
def test_a_session_hears_which_mode_it_is_in(source):
    call = json.dumps({"hook_event_name": "SessionStart", "source": source})
    done = subprocess.run(
        [sys.executable, "-I", str(GUARD)], input=call, capture_output=True, text=True, check=False
    )
    assert done.returncode == 0
    assert "CLEAN-ROOM MODE" in done.stdout
    assert ("resumed" in done.stdout) == (source == "resume")
