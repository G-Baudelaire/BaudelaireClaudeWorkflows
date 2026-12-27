from pathlib import Path

import pytest

from plugins.workflow.tests.temporary_repo import TemporaryRepo


def test_ignores_changed_files_set_outside_the_tests(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("changed", "a.py")
    assert "changed" not in TemporaryRepo(tmp_path, tmp_path).env
