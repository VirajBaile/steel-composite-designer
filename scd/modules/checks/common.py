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
