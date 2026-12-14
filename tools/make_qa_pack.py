"""Build the QA packs for PP83-PP84-A: calc-sheet PDF + Excel comparison per module.

Usage: python tools/make_qa_pack.py OUTPUT_DIR
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scd.core.qa import write_qa_workbook  # noqa: E402
from scd.modules.design_data import MODULE as DD_MODULE  # noqa: E402
from scd.modules.design_data.calcs import run_design_data  # noqa: E402
from scd.modules.design_data.qa import qa_rows as dd_rows  # noqa: E402
from scd.modules.section_properties import MODULE as SP_MODULE  # noqa: E402
from scd.modules.section_properties.qa import qa_rows  # noqa: E402
from scd.modules.section_properties.runner import run_section_calcs  # noqa: E402
from scd.project.io import load  # noqa: E402
from scd.report.pdf import build_pdf  # noqa: E402
from tests.fixtures.pp83_84a_reference import STAGES, reference_mm  # noqa: E402
from tests.fixtures.pp83_84a_sheet2 import NOTES as SHEET2_NOTES, SHEET2  # noqa: E402

NOTES = {("End", "Composite m=7.5"): "Excel rows 606-608 use the mid-span depth 2350 mm (known difference #5)"}


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    p = load(ROOT / "tests" / "fixtures" / "pp83_84a.sbd")

    dd = run_design_data(p.design, next(iter(p.sections.values())).top[0].b)
    write_qa_workbook(DD_MODULE.name, DD_MODULE.version, dd_rows(dd, SHEET2, SHEET2_NOTES),
                      out / "QA_Module1_Design_Data.xlsx", tol_pct=1e-4)

    reports = [run_section_calcs(k, g, p.deck, p.m_short, p.m_long) for k, g in p.sections.items()]
    rows = []
    for rep in reports:
        note = NOTES.get((rep.label, "Composite m=7.5"), "")
        notes = {("Composite m=7.5", it): note for it in ("I", "ybot", "ytop_girder", "ytop_deck",
                                                         "Zbot", "Ztop_girder", "Ztop_deck")} if note else {}
        rows += qa_rows(rep, {s: reference_mm(rep.label, s) for s in STAGES}, notes)
    write_qa_workbook(SP_MODULE.name, SP_MODULE.version, rows, out / "QA_Module2_Section_Properties.xlsx", tol_pct=1e-4)
    build_pdf(p, reports, out / "QA_Modules1-2_PP83-PP84-A.pdf")
    print(f"QA pack written to {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "qa_pack"))
