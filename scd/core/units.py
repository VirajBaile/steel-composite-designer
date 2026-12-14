"""Unit helpers. The engine works in N and mm; these convert at the edges."""

def kN(v: float) -> float:
    """kN -> N."""
    return v * 1e3


def to_kN(v: float) -> float:
    """N -> kN."""
    return v / 1e3


def kNm(v: float) -> float:
    """kNm -> Nmm."""
    return v * 1e6


def to_kNm(v: float) -> float:
    """Nmm -> kNm."""
    return v / 1e6
