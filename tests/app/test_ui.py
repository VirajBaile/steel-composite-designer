"""Drive the real page in a headless browser. Skipped where Playwright or Chrome is not installed."""
import shutil

import pytest

from scd.app.server import App, start

pw = pytest.importorskip("playwright.sync_api")
CHROME = shutil.which("google-chrome") or shutil.which("chromium")


@pytest.fixture
def page(tmp_path):
    if not CHROME:
        pytest.skip("no Chrome")
    app = App(key="k", data_dir=tmp_path)
    srv = start(app)
    errors = []
    with pw.sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME)
        pg = b.new_page(viewport={"width": 1500, "height": 900})
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(f"http://127.0.0.1:{app.port}/?k=k")
        pg.wait_for_selector(".hero")
        yield pg, app, errors
        b.close()
    srv.shutdown()
    assert errors == []


def test_every_page_renders(page):
    pg, app, _ = page
    for target in ("dd:geometry", "dd:deck", "dd:materials", "dd:connections", "info", "sec:Mid", "report", "welcome"):
        pg.evaluate(f"go('{target}')")
        pg.wait_for_timeout(100)
        assert pg.locator(".page").count() == 1


def test_typing_a_design_value_updates_project_and_sketch(page):
    pg, app, _ = page
    pg.click("[data-tab=dd]")
    pg.fill("[data-f=spacing]", "3")       # m
    pg.wait_for_timeout(700)
    assert app.session.project.design.spacing == 3000
    assert "3,000 mm" in pg.inner_text("#right")


def test_invalid_value_shows_banner_and_keeps_last_valid(page):
    pg, app, _ = page
    pg.click("[data-tab=dd]")
    pg.fill("[data-f=span_eff]", "80")
    pg.wait_for_timeout(700)
    assert "total span" in pg.inner_text("#ddBanner")
    assert app.session.project.design.span_eff == 58174


def test_edit_plate_and_run(page):
    pg, app, _ = page
    pg.click("[data-tab=sec]")
    pg.click("[data-cmd='go:sec:Mid']")
    pg.fill("[data-web=web_t]", "22")
    pg.wait_for_timeout(700)
    assert app.session.project.sections["Mid"].web_t == 22
    pg.keyboard.press("F5")
    pg.wait_for_selector(".bigclass")                 # Run from an input page opens Results (revised section)
    assert "revised" in pg.inner_text(".page").lower()
    assert "Semi-Compact" in pg.inner_text(".bigclass") or "Slender" in pg.inner_text(".bigclass")


def test_example_and_outer_girder(page):
    pg, app, _ = page
    pg.click("[data-cmd=example]")
    pg.wait_for_selector("text=Geometry")
    pg.click("[data-cmd='girder:outer']")
    pg.wait_for_timeout(500)
    assert app.session.project.girder == "outer" and app.session.project.deck.b_eff == pytest.approx(2625)


def test_forces_pages_render(page):
    pg, app, _ = page
    pg.click("[data-tab=forces]")
    pg.wait_for_selector(".ftbl")                      # the Forces tab opens straight on the first input table
    assert "Construction stage (bare steel)" in pg.inner_text(".page")
    assert "Import from Excel" in pg.inner_text(".page")
    pg.evaluate("go('forces')")
    pg.wait_for_selector("text=Our sign convention")
    assert "Moment-y" in pg.inner_text(".ftmap")
    assert "End span" not in pg.inner_text(".page")    # convention only (Viraj, v0.16)
    for i in range(4):
        pg.evaluate(f"go('forces:{i}')")
        pg.wait_for_selector(".ftbl")
    assert "Copy and paste" in pg.inner_text(".page")   # the paste help now sits with the table


def test_typing_a_force_saves_it(page):
    pg, app, _ = page
    pg.evaluate("go('forces:3')")          # Mid span
    pg.fill("[data-fc='ULS.0.My']", "12500")
    pg.wait_for_timeout(800)
    loc = app.session.project.forces.locations[3]
    assert loc.name == "Mid span" and loc.combos["ULS"][0].My == 12500


def test_paste_block_fills_rows_and_adds_more(page):
    pg, app, _ = page
    pg.evaluate("go('forces:3')")
    pg.click("[data-fc='Rare.0.name']")
    text = "R1\t0\t0\t310\t0\t8,250.5\t0\nR2\t0\t0\t300\t0\t8000\t0\nR3\t0\t0\t1\t0\t1\t0\nR4\t0\t0\t1\t0\t1\t0\nR5\t0\t0\t2\t0\t2\t0"
    pg.evaluate("""(t) => { const el = document.querySelector("[data-fc='Rare.0.name']");
        const dt = new DataTransfer(); dt.setData('text', t);
        el.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true})); }""", text)
    pg.wait_for_timeout(800)
    rows = app.session.project.forces.locations[3].combos["Rare"]
    assert len(rows) == 5 and rows[0].name == "R1" and rows[0].My == 8250.5 and rows[4].Vz == 2


def test_flip_my_and_add_location(page):
    pg, app, _ = page
    pg.evaluate("go('forces:0')")
    pg.click("label.tog")
    pg.wait_for_timeout(500)
    assert app.session.project.forces.locations[0].flip_my is True
    pg.click(".nrow[data-cmd=addLoc]")
    pg.fill("#mIn", "Quarter span")
    pg.click("#mOk")
    pg.wait_for_selector("text=Forces at Quarter span")
    assert [l.name for l in app.session.project.forces.locations][-1] == "Quarter span"


def test_design_checks_pages(page):
    pg, app, _ = page
    pg.evaluate("CMD.example()")
    pg.wait_for_timeout(400)
    pg.keyboard.press("F5")
    pg.wait_for_selector(".bigclass")
    pg.evaluate("go('chk:summary')")
    pg.wait_for_selector("text=Utilisation by module and location")
    assert "NOT OK" in pg.inner_text(".page")
    pg.keyboard.press("F5")                           # Run on a checks page stays there
    pg.wait_for_timeout(1200)
    assert "Utilisation by module and location" in pg.inner_text(".page")            # mid-span construction stage (known difference)
    for k in ("uls_flexure", "uls_shear", "sls", "fatigue", "shear_studs", "stiffeners", "welds", "inputs"):
        pg.evaluate(f"go('chk:{k}')")
        pg.wait_for_timeout(80)
        assert pg.locator(".page").count() == 1
    pg.evaluate("go('chk:uls_flexure')")
    pg.click("[data-chkloc='Mid span']")
    txt = pg.inner_text(".page")
    assert "Construction stage moment" in txt
    full = pg.text_content(".page")
    assert "CODE BASIS" in txt.upper() and "IRC:24 cl. 509.2.1.3" in txt and pg.locator(".cbasis a.cl").count() > 5     # justification shown open, clause-led and clickable (v0.18)
    assert "Plastic section modulus" in txt and pg.locator("table.wk.xl td.vl .box").count() > 5   # Excel columns (v0.17)
    assert "4.1 Construction stage: bare steel girder" in txt and "4.2 Service stage: composite section" in txt
    assert "S. No." not in txt                                                  # one location shown: no repeated table


def test_basis_of_design_page(page):
    pg, app, _ = page
    pg.evaluate("go('chk:basis')")
    pg.wait_for_selector("text=Points to confirm")
    assert pg.locator(".fl-lane").count() == 6 and pg.locator(".fl-box").count() == 17      # flow chart (v0.18)
    pg.evaluate("document.querySelectorAll('.page details').forEach((d) => d.open = true)")   # full list kept, folded
    txt = pg.inner_text(".page")
    for s in ("Basis of design", "IRC:112-2020 cl. 12.2.1", "Design note", "Assumption", "LTB effective length",
              "CONSTRUCTION STAGE: BARE STEEL GIRDER"):
        assert s in txt, s
    pg.locator(".fl-box", has_text="Vertical shear").click()
    assert pg.evaluate("S.page") == "chk:uls_shear"
    pg.evaluate("go('chk:basis')")
    pg.locator(".fl-box a.cl").first.click()
    pg.wait_for_selector("#clwin .cw-t")
    assert "IRC:22" in pg.inner_text("#clwin .cw-t") and pg.evaluate("S.page") == "chk:basis"


def test_check_input_saves(page):
    pg, app, _ = page
    pg.evaluate("go('chk:inputs')")
    pg.fill("[data-ck=stud_spacing_end]", "175")
    pg.wait_for_timeout(700)
    assert app.session.project.checks.stud_spacing_end == 175
    pg.locator("[data-ck=stud_dia]").locator("xpath=..").locator("select.pick").select_option("16")
    pg.wait_for_timeout(700)
    assert app.session.project.checks.stud_dia == 16                  # IRC:22 Table 7 drop-down (v0.16)
    assert pg.locator("[data-ck=stud_dia]").evaluate("e => e.style.display") == "none"


def test_modules_11_to_15_pages(page):
    pg, app, _ = page
    pg.keyboard.press("F5")                          # a new project already holds the placeholder forces
    pg.wait_for_selector(".bigclass")
    pg.evaluate("go('chk:summary')")
    pg.wait_for_selector("text=Utilisation by module and location")
    txt = pg.inner_text(".page")
    for s in ("Splices", "End Cross Girder", "End cross girder", "Intermediate cross frame", "Transverse stoppers"):
        assert s in txt, s
    for k, want in (("splice", "Web bolts"), ("tension_flange", "Holes in the tension"), ("cross_girder", "Jacking"),
                    ("bracing", "Top lateral member"), ("seismic_stopper", "Seismic force on the span")):
        pg.evaluate(f"go('chk:{k}')")
        pg.wait_for_timeout(120)
        assert want in pg.inner_text(".page"), k
    pg.evaluate("go('chk:splice')")
    pg.click("[data-chkloc='Splice II']")
    assert "Splice details used: set 2" in pg.inner_text(".page")
    pg.evaluate("go('chk:inputs')")
    assert "Splice II: bottom flange" in pg.inner_text(".page")


def test_forces_home_page_has_entry_tables(page):
    pg, app, _ = page
    pg.evaluate("go('forces:3')")                            # entry tables sit on each location page (v0.16)
    pg.wait_for_selector(".ftbl")
    txt = pg.inner_text(".page")
    assert "Construction stage (bare steel)" in txt and "Forces at Mid span" in txt
    pg.fill("[data-fc='Construction.0.My']", "4321")
    pg.wait_for_timeout(800)
    assert app.session.project.forces.locations[3].combos["Construction"][0].My == 4321


def test_component_pages_have_inputs_and_live_sketch(page):
    """Viraj: splices, studs, stiffeners, bracing... are input-then-design, with sketches (v0.10.0)."""
    pg, app, _ = page
    for mk, field in (("splice", "s1_top_nl"), ("shear_studs", "studs_per_row"), ("stiffeners", "int_stiff_b"),
                      ("bracing", "br_angle_b"), ("seismic_stopper", "st_l_e")):
        pg.evaluate(f"go('chk:{mk}')")
        pg.wait_for_selector(f"details.comp [data-ck='{field}']")
        assert pg.locator("#compSketch svg").count() >= 1, mk
    pg.evaluate("go('chk:shear_studs')")
    pg.wait_for_selector("[data-ck='studs_per_row']")
    before = pg.locator("#compSketch .stud").count()
    pg.fill("[data-ck='studs_per_row']", "4")
    pg.wait_for_timeout(800)
    assert pg.locator("#compSketch .stud").count() > before
    assert app.session.project.checks.studs_per_row == 4
    pg.evaluate("go('chk:splice')")
    pg.wait_for_selector("select[data-ck='bolt_fub']")
    pg.select_option("select[data-ck='bolt_fub']", "800")
    pg.wait_for_timeout(800)
    assert app.session.project.checks.bolt_fub == 800


def test_splice_page_has_3d_assembly_view(page):
    """Viraj (v0.11): a 3D view of the girder, splice plates and bolts, with an assembly animation, in the software."""
    pg, app, _ = page
    pg.evaluate("go('chk:splice')")
    pg.wait_for_selector("#v3d")
    pg.wait_for_function("window.SCD3D && window.SCD3D.ready")
    pg.wait_for_function("document.getElementById('v3info').textContent.includes('bolts')")
    info = pg.inner_text("#v3info")
    assert "8 plates" in info
    import re
    nb = lambda t: int(re.search(r"(\d+) bolts", t).group(1))
    n0 = nb(info)
    pg.fill("#right [data-ck='s1_web_nr']", "20")       # 5 rows fewer, both sides of the joint, 3 columns: 30 bolts
    pg.wait_for_function(f"!document.getElementById('v3info').textContent.includes(' {n0} bolts')")
    n1 = nb(pg.inner_text("#v3info"))
    assert n0 - n1 == 30
    pg.evaluate("go('chk:uls_flexure')")
    pg.wait_for_timeout(200)
    assert pg.locator("#v3d").count() == 0


def test_stiffener_and_cross_frame_pages_have_3d_views(page):
    """Viraj (v0.12): 3D views of the stiffeners and of the cross frame with its gusset connection, frame type selectable."""
    pg, app, _ = page
    pg.evaluate("go('chk:stiffeners')")
    pg.wait_for_function("window.SCD3D && document.getElementById('v3info') && document.getElementById('v3info').textContent.includes('studs')")
    pg.evaluate("go('chk:bracing')")
    pg.wait_for_function("document.getElementById('v3info') && document.getElementById('v3info').textContent.includes('X frame')")
    pg.select_option("select[data-ck='br_type']", "3")
    pg.wait_for_function("document.getElementById('v3info').textContent.includes('K frame')")
    pg.wait_for_timeout(500)
    assert app.session.project.checks.br_type == 3


def test_bridge_layout_pages_render_with_the_whole_bridge_in_3d(page):
    """Viraj (v0.13): Module 1 shows the whole bridge in 3D: girders, splices, bracing, diaphragms, arrestors."""
    pg, app, _ = page
    for target in ("dd:spans", "dd:girders", "dd:bracing", "dd:stiff"):   # Viraj (v0.13.5): 3D only on Bridge 3D
        pg.evaluate(f"go('{target}')")
        pg.wait_for_selector("[data-go='dd:bridge']")
        assert pg.locator(".page").count() == 1 and pg.locator("#v3d").count() == 0
    pg.evaluate("go('dd:bridge')")
    pg.wait_for_function("window.SCD3D && window.SCD3D.ready")
    pg.wait_for_function("document.getElementById('v3info').textContent.includes('splices')")
    info = pg.inner_text("#v3info")
    assert "11 girders" in info and "44 splices" in info and "110 intermediate cross frames" in info
    assert "Field splices (bolted)" in pg.inner_text("#content")
    legend = pg.inner_text("#v3legend")
    assert "Girder, End section" in legend and "Girder, Mid section" in legend and "Girder, taper" in legend
    assert "Cross frames" in legend and "Seismic stoppers" in legend and "Bolts" in legend
    assert "bolts shown" in info
    assert pg.is_checked("[data-layer='pedestals']")          # pedestals shown so the stoppers read against them (v0.13.10)
    assert pg.locator("[data-layer='lstop']").count() == 1 and pg.locator("[data-layer='tstop']").count() == 1
    assert not pg.is_checked("[data-layer='piers']")          # pier caps hidden at first (Viraj, v0.13.7)
    pg.click("[data-v3v='stop']")                             # Stoppers view: underside of the start support (v0.13.8)
    assert pg.evaluate("document.querySelector('#v3d canvas') !== null")


def test_editing_a_splice_distance_updates_the_project(page):
    pg, app, _ = page
    pg.evaluate("go('dd:girders')")
    pg.wait_for_selector("[data-lyl='splices.0']")
    pg.fill("[data-lyl='splices.0']", "9.5")
    pg.wait_for_function("S.st.project.layout.splices[0] === 9500", timeout=15000)
    assert app.session.project.layout.splices[0] == 9500
    pg.fill("[data-lyl='splices.0']", "30")            # after splice 2: refused, banner shown, last valid kept
    pg.wait_for_function("document.getElementById('lyBanner').textContent.includes('increase')", timeout=15000)
    assert "increase" in pg.inner_text(".lyerr")          # also beside the box (v0.13.4)
    assert app.session.project.layout.splices[0] == 9500


def test_adding_a_span_makes_the_girder_continuous(page):
    pg, app, _ = page
    pg.evaluate("go('dd:spans')")
    pg.click("[data-lyadd='spans']")
    pg.wait_for_timeout(700)
    lay = app.session.project.layout
    assert lay.span_type == "continuous" and len(lay.spans) == 2


def test_layout_values_can_be_copied_into_the_check_inputs(page):
    pg, app, _ = page
    pg.evaluate("go('dd:bridge')")
    pg.click("[data-cmd2='syncLayout']")
    pg.wait_for_timeout(700)
    assert app.session.project.checks.stiffener_spacing == 2500


def test_choosing_curved_shows_the_radius_box(page):
    pg, app, _ = page
    pg.evaluate("go('dd:spans')")
    pg.select_option("[data-ly='alignment']", "curved")
    pg.wait_for_selector("[data-ly='radius']", timeout=15000)
    assert app.session.project.layout.alignment == "curved" and app.session.project.layout.radius == 300000
