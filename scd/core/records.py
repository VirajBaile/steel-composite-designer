"""Calculation records: the single source for the results grid and the report."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Verdict(Enum):
    OK = "OK"
    NOT_OK = "NOT OK"
    INFO = "INFO"
    WARN = "WARNING"   # not a failure: the code asks for an action (e.g. revise a slender section)


@dataclass
class CalcRecord:
    key: str
    title: str
    clause: str
    formula: str
    values: dict[str, tuple[float, str]] = field(default_factory=dict)
    result: float = 0.0
    unit: str = ""
    limit: float | None = None
    verdict: Verdict = Verdict.INFO
    note: str = ""
    basis: str = ""   # why this method or limit applies: the codal justification printed under the check

    @property
    def utilisation(self) -> float | None:
        if self.limit is None or self.limit == 0:
            return None
        return self.result / self.limit

    @classmethod
    def check(cls, *, key: str, title: str, clause: str, formula: str,
              values: dict[str, tuple[float, str]], result: float, unit: str,
              limit: float, note: str = "", basis: str = "") -> "CalcRecord":
        """A record whose verdict is decided only by result <= limit."""
        verdict = Verdict.OK if result <= limit else Verdict.NOT_OK
        return cls(key=key, title=title, clause=clause, formula=formula, values=values,
                   result=result, unit=unit, limit=limit, verdict=verdict, note=note, basis=basis)
