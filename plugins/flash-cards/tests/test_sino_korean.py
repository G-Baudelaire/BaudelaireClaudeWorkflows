import pytest
from flash_cards.text_to_speech.sino_korean import read_sino_korean


@pytest.mark.parametrize(
    ("number", "expected"),
    [
        (0, "영"),
        (7, "칠"),
        (10, "십"),
        (21, "이십일"),
        (111, "백십일"),
        (4100, "사천백"),
        (10_000, "만"),
        (10_001, "만일"),
        (20_000, "이만"),
        (110_000, "십일만"),
        (100_000_000, "일억"),
        (100_010_000, "일억만"),
        (1_000_000_000_000, "일조"),
        (1_234_567_890, "십이억삼천사백오십육만칠천팔백구십"),
    ],
)
def test_reads_numbers(number: int, expected: str) -> None:
    assert read_sino_korean(number) == expected
