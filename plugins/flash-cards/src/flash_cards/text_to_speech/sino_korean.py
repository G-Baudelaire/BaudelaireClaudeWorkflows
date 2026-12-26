from enum import IntEnum


class Digits(IntEnum):
    영 = 0
    일 = 1
    이 = 2
    삼 = 3
    사 = 4
    오 = 5
    육 = 6
    칠 = 7
    팔 = 8
    구 = 9


class SmallUnits(IntEnum):
    십 = 10
    백 = 100
    천 = 1000


class BigUnits(IntEnum):
    만 = 10**4
    억 = 10**8
    조 = 10**12


def read_sino_korean(number: int) -> str:
    if number == 0:
        return Digits.영.name
    reading = ""
    for unit in reversed(BigUnits):
        count, number = divmod(number, unit)
        reading += _read_big_unit(count, unit)
    return reading + _read_under_ten_thousand(number)


def _read_big_unit(count: int, unit: BigUnits) -> str:
    if count == 0:
        return ""
    if count == 1 and unit is BigUnits.만:
        return unit.name
    return _read_under_ten_thousand(count) + unit.name


def _read_under_ten_thousand(number: int) -> str:
    places = [_read_place(number // unit % 10, unit) for unit in reversed(SmallUnits)]
    ones = number % 10
    return "".join(places) + (Digits(ones).name if ones else "")


def _read_place(digit: int, unit: SmallUnits) -> str:
    if digit == 0:
        return ""
    return unit.name if digit == 1 else Digits(digit).name + unit.name
