import pytest
from flash_cards.text_to_speech.text_normalisation import build_speech_text


@pytest.mark.parametrize(
    ("card_text", "expected"),
    [
        ("잘 지냈어(요)?", "잘 지냈어요?"),
        ("(네/예), 맞아요", "네, 맞아요"),
        ("이 / 가", "이"),
        ("저는 ___이에요/예요", "저는 이에요"),
        ("₩1,200", "천이백원"),
        ("₩ 500", "오백원"),
        ("4100원", "사천백원"),
        ("A-58번", "에이 오십팔번"),
        ("kbs", "케이 비 에스"),
        ("<b>물</b><br>주세요", "물 주세요"),
        ("물 [...] 주세요", "물 주세요"),
        ("", ""),
    ],
)
def test_builds_speech_text(card_text: str, expected: str) -> None:
    assert build_speech_text(card_text) == expected
