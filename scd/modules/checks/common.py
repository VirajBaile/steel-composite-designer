"""Small helpers shared by the check modules."""
from __future__ import annotations

from scd.core.records import CalcRecord, Verdict
from scd.core.references import cite


def chk(key, title, refs, formula, values, result, unit, limit, note="", basis="") -> CalcRecord:
    return CalcRecord.check(key=key, title=title, clause=cite(*refs), formula=formula,
                            values={k: v for k, v in values.items()}, result=result, unit=unit,
                            limit=limit, note=note, basis=basis)


def info(key, title, refs, formula, values, result, unit, note="", basis="") -> CalcRecord:
    return CalcRecord(key=key, title=title, clause=cite(*refs) if refs else "", formula=formula,
                      values=values, result=result, unit=unit, verdict=Verdict.INFO, note=note,
                      basis=basis)


def governing(rows, attr):
    """Row with the largest absolute value of attr, or None."""
    rows = [r for r in rows if getattr(r, attr) != 0]
    return max(rows, key=lambda r: abs(getattr(r, attr))) if rows else None


def warn(key, title, refs, formula, values, result, unit, limit=None, note="", basis="") -> CalcRecord:
    """A WARNING: the code asks for an action; not a failure."""
    return CalcRecord(key=key, title=title, clause=cite(*refs) if refs else "", formula=formula, values=values,
                      result=result, unit=unit, limit=limit, verdict=Verdict.WARN, note=note, basis=basis)


def n(v: float, d: int | None = None) -> str:
    """A number as written in a worked calculation: 330, 1.10, 0.67, 44,792.3, 1.4714E+06."""
    if d is not None:
        return f"{v:,.{d}f}"
    a = abs(v)
    if a == 0:
        return "0"
    if a >= 1e7:
        return f"{v:.4E}"
    if a >= 1000:
        return f"{v:,.0f}" if float(v).is_integer() or a >= 1e5 else f"{v:,.1f}"
    if a >= 100:
        return f"{v:.1f}".rstrip("0").rstrip(".")
    return f"{v:.3f}".rstrip("0").rstrip(".") if a >= 1 else f"{v:.3f}"
