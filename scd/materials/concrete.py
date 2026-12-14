"""IRC:112-2020 Table 6.5 concrete properties (MPa)."""
from dataclasses import dataclass

_FCK = [15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90]
_FCTM = [1.6, 1.9, 2.2, 2.5, 2.8, 3.0, 3.3, 3.5, 3.7, 4.0, 4.4, 4.5, 4.7, 4.8, 4.9, 5.0]
_ECM_GPA = [27, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 38, 39, 40, 40, 41]

GRADES: list[str] = [f"M{f}" for f in _FCK]


@dataclass(frozen=True)
class Concrete:
    grade: str
    fck: float
    fcm: float
    fctm: float
    Ecm: float


def concrete(grade: str) -> Concrete:
    try:
        i = GRADES.index(grade)
    except ValueError:
        raise ValueError(f"Unknown concrete grade '{grade}'. Use one of {', '.join(GRADES)}.") from None
    fck = _FCK[i]
    return Concrete(grade, fck, fck + 10, _FCTM[i], _ECM_GPA[i] * 1000)
