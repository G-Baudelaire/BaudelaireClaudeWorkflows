import re
from enum import StrEnum

from .sino_korean import read_sino_korean


class LetterReadings(StrEnum):
    A = "에이"
    B = "비"
    C = "씨"
    D = "디"
    E = "이"
    F = "에프"
    G = "지"
    H = "에이치"
    I = "아이"
    J = "제이"
    K = "케이"
    L = "엘"
    M = "엠"
    N = "엔"
    O = "오"
    P = "피"
    Q = "큐"
    R = "알"
    S = "에스"
    T = "티"
    U = "유"
    V = "브이"
    W = "더블유"
    X = "엑스"
    Y = "와이"
    Z = "제트"


def build_speech_text(card_text: str) -> str:
    text = _strip_markup(card_text)
    text = _choose_first_options(text)
    text = _spell_out_numbers(text)
    text = _spell_out_letters(text)
    return re.sub(r"\s+", " ", text.replace("-", " ")).strip()


def _strip_markup(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\[[^\]]*\]", "", text)
    return text.replace("_", "")


def _choose_first_options(text: str) -> str:
    text = re.sub(r"\(([^)]*)\)", lambda match: match.group(1).split("/")[0], text)
    return re.sub(r"(\S+?)\s*/\s*\S+", r"\1", text)


def _spell_out_numbers(text: str) -> str:
    text = re.sub(r"₩\s*([\d,]+)", r"\1원", text)
    return re.sub(r"\d[\d,]*", _read_number, text)


def _read_number(match: re.Match[str]) -> str:
    return read_sino_korean(int(match.group().replace(",", "")))


def _spell_out_letters(text: str) -> str:
    return re.sub(r"[A-Za-z]", _read_letter, text)


def _read_letter(match: re.Match[str]) -> str:
    return LetterReadings[match.group().upper()] + " "
