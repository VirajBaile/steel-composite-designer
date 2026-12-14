"""QA rows for Module 1: revised section properties against a reference."""
from __future__ import annotations

from scd.core.qa import QARow

from .runner import SectionReport

ITEMS = [("A", "mm2"), ("I", "mm4"), ("ybot", "mm"), ("ytop_girder", "mm"), ("ytop_deck", "mm"),
         ("Zbot", "mm3"), ("Ztop_girder", "mm3"), ("Ztop_deck", "mm3")]


def qa_rows(rep: SectionReport, reference: dict[str, dict[str, float | None]],
            notes: dict[tuple[str, str], str] | None = None) -> list[QARow]:
    """reference[stage][item] in mm units; items with no app value (steel deck items) are skipped."""
    notes = notes or {}
    rows = []
    for st in rep.revised:
        ref = reference.get(st.name, {})
        for item, unit in ITEMS:
            app = getattr(st.props, item)
            if app is None:
                continue
            rows.append(QARow(rep.label, st.name, item, unit, ref.get(item), app,
                              notes.get((st.name, item), "")))
    return rows
