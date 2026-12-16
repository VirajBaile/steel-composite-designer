"""IRC:112-2020 Table 6.5 concrete properties (MPa)."""
from dataclasses import dataclass

_FCK = [15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90]
_FCTM = [1.6, 1.9, 2.2, 2.5, 2.8, 3.0, 3.3, 3.5, 3.7, 4.0, 4.4, 4.5, 4.7, 4.8, 4.9, 5.0]
_ECM_GPA = [27, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 38, 39, 40, 40, 41]

GRADES: list[str] = [f"M{f}" for f in _FCK]

# IRC:22-2015 Annex III Table III.1 note (from IRC:112 Table 6.5): Ecm is for quartzite/granite aggregates.
AGGREGATES: dict[str, tuple[str, float]] = {
    "quartzite": ("Quartzite / granite", 1.0),
    "limestone": ("Limestone", 0.9),
    "sandstone": ("Sandstone", 0.7),
    "basalt": ("Basalt", 1.2),
}
MIN_GRADE_FCK = 25.0      # IRC:22-2015 Annex III.2: structural concrete of minimum grade M25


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
