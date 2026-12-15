"""QA rows for Module 1 Design Data against a reference (Excel sheet 2)."""
from __future__ import annotations

from scd.core.qa import QARow

from .calcs import DesignDataReport


def qa_rows(rep: DesignDataReport, reference: dict[str, float], notes: dict[str, str] | None = None) -> list[QARow]:
    notes = notes or {}
    units = {r.key: r.unit for r in rep.records}
    titles = {r.key: r.title for r in rep.records}
    return [QARow("Design data", titles[k], k, units[k], ref, rep.values[k], notes.get(k, ""))
            for k, ref in reference.items()]
