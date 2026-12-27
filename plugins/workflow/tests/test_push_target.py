from pathlib import Path

import pytest

from plugins.workflow.tests.temporary_repo import TemporaryRepo

COMMIT = "git commit -m \"$(cat <<'EOF'\n{message}\nEOF\n)\""


@pytest.fixture(scope="module")
def pushing_repo(
    tmp_path_factory: pytest.TempPathFactory, plugin_data: Path
) -> TemporaryRepo:
    folder = tmp_path_factory.mktemp("push")
    repo = TemporaryRepo(folder / "repo", plugin_data)
    repo.write("web/a.md", "a\n")
    repo.start_branch()
    repo.git("branch", "fix-commit-hook")
    (folder / "a b").symlink_to(repo.path)
    add_ticket(repo, folder / "ticket")
    return repo


def add_ticket(repo: TemporaryRepo, path: Path) -> None:
    ticket = repo.add_worktree(path)
    ticket.write("b.md", "b\n")
    ticket.commit()
    repo.git("tag", "ticket-tag", "ticket")


@pytest.mark.parametrize(
    "command",
    [
        "git push",
        "git push -u origin HEAD",
        "git push -u origin feature",
        "git push origin feature:other",
        "git push origin +HEAD:refs/heads/other",
        "git push --force-with-lease",
        "git push -o ci.skip origin feature 2>&1 | tail -n 5",
        "git push origin feature > log.txt 2>&1",
        'git push -u origin "$(git branch --show-current)"',
        "git push origin fix-commit-hook",
        "git push origin main",
        "git fetch && git push",
        "git push && git commit -m x",
        "cd web && git -C .. push --force",
        'cd "$(git rev-parse --show-toplevel)" && git push',
        "(cd / && ls); git push",
        'git -C "../a b" push',
        "git --git-dir=.git --work-tree=. push",
        "CI=1 git push 2>&1 | tail",
        "GIT_SSH_COMMAND='ssh -i x' git push",
        "command git push",
        "if true; then git push; fi",
        "for i in 1 2; do git push && break; done",
        "x=$(git push 2>&1)",
        'echo "$(git push)" `git status`',
        'echo "`date`" && git push',
        'echo "built on `date +%F`"; git push -u origin HEAD',
        "x=`git push 2>&1`",
        "echo `echo \\`git push\\``",
        "timeout 60 git push",
        "nice git push",
        "nice -n 5 git push",
        "env -u X CI=1 git push",
        "sudo -u me git push",
        "arr=(a b); git push",
        "# don't wait\ngit push",
        "git \\\n  push",
        "cat <<EOF\ntext\nEOF\ngit push",
        "bash <<EOF\ngit push\nEOF",
    ],
)
def test_checks_a_push_of_this_checkout(
    pushing_repo: TemporaryRepo, command: str
) -> None:
    assert pushing_repo.read_push(command).stdout == "checked\n"


@pytest.mark.parametrize(
    "command",
    [
        "git stash push",
        "git log $(date) --grep push",
        "git checkout push",
        "# git push",
        'git commit -m "check before git push"',
        'git commit -m "first; git push later"',
        'git commit -m "on `date`" -m "first; git push --all"',
        "echo 'an unclosed ` before git push'",
        "arr=(git push --all)",
        "arr+=(\n  git push\n  --all\n)",
        "git commit -m 'first\ngit push\n'",
        COMMIT.format(message='Say when "git push" isn\'t safe\n\ngit push'),
        "cat > notes.sh <<'EOF'\ngit push\nEOF",
        "cat <<< 'x\ngit push'",
        "git push origin --delete ticket",
        "git push -d origin ticket",
        "git push origin :ticket",
        "git -C ../ticket push origin --delete ticket",
    ],
)
def test_ignores_what_sends_no_code(pushing_repo: TemporaryRepo, command: str) -> None:
    assert pushing_repo.read_push(command).stdout == "ignored\n"


@pytest.mark.parametrize(
    "command",
    [
        "git -C ../ticket push",
        "cd ../ticket && git push",
        "cd .. && cd ticket && git push",
        "cd && git push",
        "cd - && git push",
        "cd $TICKET && git push",
        "git --git-dir ../ticket/.git push",
        "GIT_DIR=../ticket/.git git push",
        "git --work-tree=../ticket push",
        "git push; git -C ../ticket push",
    ],
)
def test_refuses_a_push_of_another_checkout(
    pushing_repo: TemporaryRepo, command: str
) -> None:
    result = pushing_repo.read_push(command)
    assert result.returncode == 2
    assert "`cd` into it in a separate command first" in result.stderr


@pytest.mark.parametrize(
    "command",
    [
        "git push origin ticket",
        "git push origin feature ticket:feature",
        "git push origin tag ticket-tag",
        "git push origin missing",
        "git push origin 'refs/heads/*'",
        'git push origin "$BRANCH"',
        "git push --all",
        "git push --branches origin",
        "git push --mirror",
        "git push origin :",
        "git push --tags",
    ],
)
def test_refuses_a_push_of_other_commits(
    pushing_repo: TemporaryRepo, command: str
) -> None:
    result = pushing_repo.read_push(command)
    assert result.returncode == 2
    assert "`git push -u origin HEAD`" in result.stderr


@pytest.mark.parametrize(
    "command",
    [
        "git add -A && git commit -m x && git push",
        "git -c user.name=t commit -m x; git push",
        "git switch ticket && git push",
        "git push && git checkout ticket && git push",
        "git merge ticket && git push",
        "git pull --rebase && git push",
        "git rebase main && git push",
        "git cherry-pick ticket && git push",
        "git revert HEAD; git push",
        "git reset --hard ticket; git push",
        "git am a.patch && git push",
    ],
)
def test_must_be_separate_from_what_changes_the_commit(
    pushing_repo: TemporaryRepo, command: str
) -> None:
    result = pushing_repo.read_push(command)
    assert result.returncode == 2
    assert "push in a separate command" in result.stderr


@pytest.mark.parametrize("command", ["git push origin v1", "git push --tags"])
def test_allows_tags_on_commits_that_are_already_pushed(
    repo: TemporaryRepo, command: str
) -> None:
    repo.git("tag", "v1")
    repo.write("a.md", "a\n")
    repo.commit()
    assert repo.read_push(command).stdout == "checked\n"
