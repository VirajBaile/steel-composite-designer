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
class Step:
    """One line of a worked calculation, IRC:SP:120 worked-example style:
    sym = formula = numbers substituted = value unit."""
    sym: str
    formula: str = ""
    subst: str = ""
    value: float | None = None
    unit: str = ""
    desc: str = ""
    text: str = ""          # a plain statement instead of a value (e.g. "Hence, PNA lies within the top flange")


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
    steps: list[Step] = field(default_factory=list)     # worked calculation, printed vertically
    table: list[list[str]] = field(default_factory=list)  # a case table (first row = header)
    sketch: dict = field(default_factory=dict)            # data for a figure, e.g. {"type": "pna", ...}
    result_sym: str = ""     # e.g. "M" for the demand
    limit_sym: str = ""      # e.g. "Md" for the capacity

    def syms(self) -> tuple[str, str]:
        """Symbols for the demand and the capacity: result_sym/limit_sym, else a clean left/right side of the formula."""
        import re
        clean = re.compile(r"^[A-Za-z\u0370-\u03FF|][\w\u0370-\u03FF,|/.]{0,9}$")
        rs, ls = self.result_sym, self.limit_sym
        f = self.formula if isinstance(self.formula, str) else ""
        m = re.match(r"\s*(\S+)\s*(=|≤)\s*(\S+)", f)
        if m and not rs and clean.match(m.group(1)):
            rs = m.group(1)
            if not ls and m.group(2) == "≤" and clean.match(m.group(3).rstrip(";,")):
                ls = m.group(3).rstrip(";,")
        first = f.split(";")[0]
        if ":" in first:
            first = first.split(":")[-1]
            rs = self.result_sym
        if "≤" in first and first.count("≤") == 1:
            left, right = (x.strip() for x in first.split("≤"))
            right = re.sub(r"\s+\([A-Za-z][^()]*\)?\s*$", "", right).split(";")[0].strip()
            if "=" in right:
                right = right.split("=")[0].strip()
            if not rs and 0 < len(left) <= 14 and "=" not in left:
                rs = left
            while right.count("(") > right.count(")"):
                right = right[:right.rfind("(")].strip()
            if not self.limit_sym:
                ls = right if 0 < len(right) <= 24 else ""
        if "≥" in first and not self.result_sym:
            return "Required", self.limit_sym or "Provided"
        return rs or ("Design value" if self.limit is not None else "Result"), ls or "Capacity"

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
