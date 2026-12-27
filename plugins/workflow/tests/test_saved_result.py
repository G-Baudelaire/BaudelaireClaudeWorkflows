from plugins.workflow.tests.temporary_repo import TemporaryRepo


def test_checks_again_only_after_a_change(repo: TemporaryRepo) -> None:
    saved: list[bool] = []
    for content in ("a = 1\n", "a = 1\n", "a = 2\n"):
        repo.write("a.py", content)
        saved.append(repo.save_unless_passed())
    assert saved == [True, False, True]


def test_does_not_check_again_after_a_commit(repo: TemporaryRepo) -> None:
    repo.write("a.py", "a = 1\n")
    assert repo.save_unless_passed()
    repo.commit()
    assert not repo.save_unless_passed()


def test_leaves_the_index_alone(repo: TemporaryRepo) -> None:
    repo.write("a.md", "a\n")
    assert repo.save_unless_passed()
    assert repo.list_untracked() == "?? a.md\n"
