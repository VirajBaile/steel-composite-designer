"""IS 2062:2011 structural steel grades (Table 2)."""
from math import sqrt

# grade: (fu, fy t<20, fy 20<=t<=40, fy t>40)  [MPa]
GRADES: dict[str, tuple[float, float, float, float]] = {
    "E250": (410, 250, 240, 230),
    "E275": (430, 275, 265, 255),
    "E300": (440, 300, 290, 280),
    "E350": (490, 350, 330, 320),
    "E410": (540, 410, 390, 380),
    "E450": (570, 450, 430, 420),
    "E550": (650, 550, 530, 520),
    "E600": (730, 600, 580, 570),
    "E650": (780, 650, 630, 620),
}


def _row(grade: str) -> tuple[float, float, float, float]:
    try:
        return GRADES[grade]
    except KeyError:
        raise ValueError(f"Unknown IS 2062 grade '{grade}'. Use one of {', '.join(GRADES)}.") from None


def fy(grade: str, t: float) -> float:
    """Yield stress for an element of total thickness t (mm).

    Stacked plates of one flange use their combined thickness.
    """
    if t <= 0:
        raise ValueError("Plate thickness must be greater than 0 mm.")
    _, f1, f2, f3 = _row(grade)
    if t < 20:
        return f1
    if t <= 40:
        return f2
    return f3


def fu(grade: str) -> float:
    return _row(grade)[0]


def epsilon(fy_: float) -> float:
    """IRC:24 Table 2 note 2: epsilon = (250/fy)^0.5."""
    return sqrt(250.0 / fy_)


def flange_fy(grade: str, plates) -> float:
    """fy of a flange made of plates as entered: each plate takes fy for its own thickness, the flange the lowest.

    Two 25 mm plates give 330 MPa for E350; one 50 mm plate 320 MPa (IS 2062 Table 2, QA 2026-12-16).
    """
    return min(fy(grade, p.t) for p in plates)
