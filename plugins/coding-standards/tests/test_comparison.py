import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "hooks"))

from comparison import (
    BranchPointError,
    Problem,
    find_branch_point,
    find_new_problems,
    list_changes,
)

PADDING = "".join(f"line {number}\n" for number in range(20))


def test_ignores_problems_already_on_main(repo):
    write_file(repo, "old.txt", PADDING + "bad one\nedited\n")
    assert list_new_subjects(repo) == []


def test_reports_problems_added_to_an_existing_file(repo):
    write_file(repo, "old.txt", "bad two\n" + PADDING + "bad one\n")
    assert list_new_subjects(repo) == [("old.txt", "bad two")]


def test_reports_a_repeat_of_an_existing_problem(repo):
    write_file(repo, "old.txt", PADDING + "bad one\nbad one\n")
    assert list_new_subjects(repo) == [("old.txt", "bad one")]


def test_reports_uncommitted_staged_and_committed_files(repo):
    write_file(repo, "committed.txt", "bad c\n")
    commit_all(repo)
    write_file(repo, "staged.txt", "bad s\n")
    run_git(repo, "add", "staged.txt")
    write_file(repo, "untracked.txt", "bad u\n")
    files = {file for file, _ in list_new_subjects(repo)}
    assert files == {"committed.txt", "staged.txt", "untracked.txt"}


def test_renaming_a_file_keeps_its_old_problems_exempt(repo):
    run_git(repo, "mv", "old.txt", "renamed.txt")
    assert list_new_subjects(repo) == []


def test_ignores_deleted_and_gitignored_files(repo):
    (repo / "old.txt").unlink()
    write_file(repo, ".gitignore", "ignored.txt\n")
    write_file(repo, "ignored.txt", "bad\n")
    assert list_new_subjects(repo) == []


def test_handles_unusual_file_names(repo):
    write_file(repo, "a folder/한국어 file.txt", "bad\n")
    assert list_new_subjects(repo) == [("a folder/한국어 file.txt", "bad")]


def test_ignores_later_commits_on_main(repo):
    run_git(repo, "checkout", "-q", "main")
    write_file(repo, "colleague.txt", "bad\n")
    commit_all(repo)
    run_git(repo, "checkout", "-q", "feature")
    assert list_new_subjects(repo) == []


def test_covers_unpushed_commits_made_on_main(repo):
    run_git(repo, "checkout", "-q", "main")
    run_git(repo, "update-ref", "refs/remotes/origin/main", "main")
    write_file(repo, "new.txt", "bad\n")
    commit_all(repo)
    assert list_new_subjects(repo) == [("new.txt", "bad")]


def test_fails_clearly_when_the_base_branch_is_missing(repo):
    with pytest.raises(BranchPointError, match="trunk"):
        find_branch_point(repo, "trunk")


def test_leaves_the_repo_untouched(repo):
    write_file(repo, "staged.txt", "bad\n")
    run_git(repo, "add", "staged.txt")
    before = describe_repo(repo)
    list_new_subjects(repo)
    assert describe_repo(repo) == before


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "-b", "main", path], check=True)
    run_git(path, "config", "user.name", "t")
    run_git(path, "config", "user.email", "t@example.com")
    write_file(path, "old.txt", PADDING + "bad one\n")
    commit_all(path)
    run_git(path, "checkout", "-q", "-b", "feature")
    return path


def write_file(repo, name, content):
    path = repo / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(content)


def list_new_subjects(repo):
    branch_point = find_branch_point(repo, "main")
    changes = list_changes(repo, branch_point)
    problems = find_new_problems(repo, branch_point, changes, check_bad_lines)
    return [(problem.file, problem.subject) for problem in problems]


def check_bad_lines(folder, files):
    return [
        Problem(file, "no-bad", line, number, "found a bad line")
        for file in files
        for number, line in enumerate((folder / file).read_text().splitlines(), 1)
        if line.startswith("bad")
    ]


def commit_all(repo):
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-q", "-m", "change")


def describe_repo(repo):
    status = run_git(repo, "status", "--porcelain")
    return status + run_git(repo, "worktree", "list")


def run_git(repo, *args):
    command = ["git", *args]
    result = subprocess.run(command, cwd=repo, check=True, capture_output=True)
    return result.stdout.decode()
