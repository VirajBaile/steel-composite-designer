"""ULS flexure is written out like the IRC:SP:120 worked example 7.2(C) and Viraj's sheet 6A."""
from pypdf import PdfReader

from scd.modules.checks.runner import run_checks
from scd.modules.section_properties.runner import run_section_calcs
from scd.project.model import Project
from scd.report.pdf import build_pdf


def _mp(loc):
    p = Project.default()
    p.design.web_method = "sp120"                     # Excel sheet 6A works on the SP:120 Annexure 2 web
    r = run_checks(p)
    return next(x for x in r.results["uls_flexure"][loc] if x.key == "plastic_mp")


def test_plastic_moment_steps_match_excel_sheet_6a():
    rec = next(rec for loc in ("End span", "Mid span", "Splice I", "Splice II")
               for rec in [_mp(loc)] if abs(rec.values["As"][0] - 78868) < 1)
    st = {s.sym: s.value for s in rec.steps if s.sym}
    assert abs(st["a"] - 18.66) < 0.01 and abs(st["beff ds"] - 450000) < 1
    assert abs(st["a As"] - 1471410) < 50 and abs(st["beff ds + 2a Af"] - 1009701) < 50
    assert abs(st["xu"] - 844) < 1 and abs(st["Mp"] - 27820) < 5
    assert [r[-1] for r in rec.table[1:]] == ["Not applicable", "Not applicable", "Applicable"]
    assert any("hence the plastic neutral axis lies within the web" in s.text for s in rec.steps)


def test_pdf_prints_worked_steps_and_case_table(tmp_path):
    p = Project.default()
    out = tmp_path / "n.pdf"
    build_pdf(p, [run_section_calcs(k, g, p.deck, p.m_short, p.m_long, method="sp120") for k, g in p.sections.items()], out, run_checks(p))
    txt = "".join(pg.extract_text() for pg in PdfReader(out).pages)
    for s in ("Cross-sectional area of steel beam", "Table I.1 Positive moment capacity", "steel (Fig. I.3)",
              "Applicable", "/1.10) / {(0.67/1.50)", "Component", "where,", "A sample calculation is presented for",
              "Hence, the plastic neutral axis lies within the web"):
        assert s in txt, s
