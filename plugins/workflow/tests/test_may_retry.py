from collections.abc import Sequence

import pytest

from plugins.workflow.tests.temporary_repo import TemporaryRepo


@pytest.mark.parametrize(
    "failures, retried",
    [
        ([5, 5, 5], [True, True, False]),
        ([5, 4, 4, 4], [True, True, True, False]),
        ([5, 3, 4, 3], [True, True, True, False]),
        (range(20, 10, -1), [True] * 9 + [False]),
    ],
)
def test_retries_until_progress_stops(
    repo: TemporaryRepo, failures: Sequence[int], retried: list[bool]
) -> None:
    results = [
        repo.may_retry(failing, continuing=number > 0)
        for number, failing in enumerate(failures)
    ]
    assert results == retried


def test_counts_again_after_a_new_message(repo: TemporaryRepo) -> None:
    continuing = [False, True, False, True, True]
    results = [repo.may_retry(5, each) for each in continuing]
    assert results == [True, True, True, True, False]
