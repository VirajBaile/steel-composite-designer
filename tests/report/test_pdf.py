from pypdf import PdfReader
from scd.modules.section_properties.runner import run_section_calcs
from scd.project.model import Project, ProjectInfo
from scd.report.pdf import build_pdf
from tests.fixtures.pp83_84a import MID, END


def _project(logo=""):
    return Project(info=ProjectInfo(project="Ahmedabad ROB-3", structure="PP83-PP84", logo_path=logo),
                   sections={"End": END, "Mid": MID})


def _reports(p):
    return [run_section_calcs(k, g, p.deck, p.m_short, p.m_long, method="sp120") for k, g in p.sections.items()]


def test_pdf_contents(tmp_path):
    p = _project()
    out = tmp_path / "note.pdf"
    build_pdf(p, _reports(p), out)
    r = PdfReader(out)
    text = "\n".join(pg.extract_text() for pg in r.pages)
    assert len(r.pages) >= 4
    for s in ("IRC:24-2010 cl. 503.7, Table 2", "Semi-Compact", "97,618", "Ahmedabad ROB-3",
              "2. Section properties", "WARNING", "page 1 of",
              # Module 1 Design Data
              "IRC:22-2015 cl. 603.2.1", "Effective width, outer girder (IRC:22)", "2,625", "24,500",
              "Design shear strength of fillet weld", "IRC:112-2020 Table 6.5", "Total span", "59.074"):
        assert s in text, s


def test_missing_logo_does_not_raise(tmp_path):
    p = _project(logo=str(tmp_path / "nope.png"))
    build_pdf(p, _reports(p), tmp_path / "x.pdf")


def test_pdf_has_design_note_style_section_pages(tmp_path):
    p = _project()
    out = tmp_path / "note.pdf"
    build_pdf(p, _reports(p), out)
    text = "\n".join(pg.extract_text() for pg in PdfReader(out).pages)
    for s in ("Section classification for End section", "Welded section", "Not applicable",
              "Revised web width", "Ineffective excess width of web", "450.9", "532.5", "2,193.4",
              "Revised section properties, Steel only", "Web above hole", "Deck slab / m"):
        assert s in text, s


def test_pdf_cites_codes_and_lists_them(tmp_path):
    p = _project()
    out = tmp_path / "note.pdf"
    build_pdf(p, _reports(p), out)
    text = "\n".join(pg.extract_text() for pg in PdfReader(out).pages)
    for s in ("Code references", "IRC:SP:120-2018 Annexure 2", "IRC:22-2015 cl. 603.1.3(4), Fig. 4b",
              "IRC:22-2015 cl. 604.3", "IRC:22-2015 cl. 603.1.4, Fig. 5, Table 2", "IS 2062:2011 Table 2",
              "Ref.: IRC:22-2015 cl. 603.1"):
        assert s in text, s
    assert "603.2.2" not in text


def test_pdf_design_forces_chapter(tmp_path):
    from scd.modules.forces.model import ForceRow, default_forces
    p = _project()
    p.forces = default_forces(p.sections)
    mid = p.forces.locations[3]
    mid.perm_steel.My, mid.perm_long.My = 4000, 2000
    mid.combos["ULS"][0] = ForceRow("ULS 1", Vz=-320, My=12345)
    mid.combos["Rare"][0] = ForceRow("Rare 1", My=8765)
    out = tmp_path / "note.pdf"
    build_pdf(p, _reports(p), out)
    text = "\n".join(pg.extract_text() for pg in PdfReader(out).pages)
    for s in ("3. Design forces", "Moment-y", "Mid span: section Mid", "12,345.0", "8,765.0",
              "4,245.0",            # 12345 - 1.35*4000 - 1.35*2000
              "No combination forces entered", "16. Code references",
              "PP83-PP84  |  Steel Composite Designer v"):
        assert s in text, s


def test_pdf_design_check_chapters(tmp_path):
    from tests.fixtures.pp83_84a_forces import example_project
    p = example_project(_project())
    out = tmp_path / "checks.pdf"
    build_pdf(p, _reports(p), out)
    text = "\n".join(pg.extract_text() for pg in PdfReader(out).pages)
    for s in ("Summary of design checks", "4. ULS Design Check: shear, then flexure", "10. Web-Flange Welds (Module 10)",
              "Plastic moment of resistance, composite section", "IRC:22-2015 Annex I.1.1", "IRC:24-2010 cl. 509.7.2.4",
              "Spacing for full shear connection SL2", "γ", "√", "NOT OK", "IRC:22-2015 cl. 606.10"):
        assert s in text, s
    # one ULS chapter, shear first (Viraj 2026-12-24): Vd, then construction, then service
    i = text.index("4. ULS Design Check: shear, then flexure (Modules 4")
    assert i < text.index("4.1 Design shear strength of the web", i) < text.index("4.2 Construction stage", i) \
        < text.index("4.3 Service stage", i) < text.index("6. SLS Stresses and Deflection (Module 6)", i)
    assert "5. ULS Shear (Module 5)" not in text


def test_pdf_basis_of_design(tmp_path):
    # every check carries its justification, and Annex A lists the assumptions with clauses
    from tests.fixtures.pp83_84a_forces import example_project
    p = example_project(_project())
    out = tmp_path / "basis.pdf"
    build_pdf(p, _reports(p), out)
    text = "\n".join(pg.extract_text() for pg in PdfReader(out).pages)
    for s in ("Annex A. Basis of design", "Points to confirm", "Basis", "IRC:112-2020 cl. 12.2.1",
              "IRC:24-2010 cl. 509.7.9", "IRC:22-2015 cl. 606.6", "Design note"):
        assert s in text, s
