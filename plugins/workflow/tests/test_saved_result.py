from plugins.workflow.tests.temporary_repo import TemporaryRepo


def test_checks_again_only_after_a_change(repo: TemporaryRepo) -> None:
    passed: list[bool] = []
    for content in ("a = 1\n", "a = 1\n", "a = 2\n"):
        repo.write("a.py", content)
        passed.append(repo.passed_before())
    assert passed == [False, True, False]


def test_does_not_check_again_after_a_commit(repo: TemporaryRepo) -> None:
    repo.write("a.py", "a = 1\n")
    assert not repo.passed_before()
    repo.commit()
    assert repo.passed_before()


def test_leaves_the_index_alone(repo: TemporaryRepo) -> None:
    repo.write("a.md", "a\n")
    assert not repo.passed_before()
    assert repo.list_untracked() == "?? a.md\n"
