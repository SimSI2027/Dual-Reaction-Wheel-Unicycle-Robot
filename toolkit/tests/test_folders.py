"""Captures, reports and dumps go to the private folder, outside the repository."""

from pathlib import Path

import pytest

from stm32bc import folders
from stm32bc.cli import build_parser


@pytest.fixture
def repository(tmp_path, monkeypatch):
    monkeypatch.delenv(folders.VARIABLE, raising=False)
    monkeypatch.setattr(folders, "REPOSITORY", tmp_path / "Projects" / "robot")
    return tmp_path


def test_the_owners_folder_is_found_beside_the_projects(repository):
    beside = repository / "Private" / "DRW-Unicycle"
    beside.mkdir(parents=True)
    assert folders.private_folder() == beside


def test_a_clone_without_it_uses_the_ignored_folder(repository):
    assert folders.private_folder() == Path(".local")


def test_the_variable_wins(repository, monkeypatch):
    (repository / "Private" / "DRW-Unicycle").mkdir(parents=True)
    monkeypatch.setenv(folders.VARIABLE, str(repository / "other"))
    assert folders.private_folder() == repository / "other"


def test_the_commands_write_there(repository, monkeypatch):
    monkeypatch.setenv(folders.VARIABLE, str(repository / "other"))
    args = build_parser().parse_args(["bt-info"])
    assert args.out == repository / "other" / "captures"
