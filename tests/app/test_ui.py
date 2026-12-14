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
    assert app.session.project.design.span_eff == 57045


def test_edit_plate_and_run(page):
    pg, app, _ = page
    pg.click("[data-tab=sec]")
    pg.click("[data-cmd='go:sec:Mid']")
    pg.fill("[data-web=web_t]", "22")
    pg.wait_for_timeout(700)
    assert app.session.project.sections["Mid"].web_t == 22
    pg.keyboard.press("F5")
    pg.wait_for_selector(".bigclass")
    assert "Semi-Compact" in pg.inner_text(".bigclass") or "Slender" in pg.inner_text(".bigclass")


def test_example_and_outer_girder(page):
    pg, app, _ = page
    pg.click("[data-cmd=example]")
    pg.wait_for_selector("text=Geometry")
    pg.click("[data-cmd='girder:outer']")
    pg.wait_for_timeout(500)
    assert app.session.project.girder == "outer" and app.session.project.deck.b_eff == pytest.approx(2625)
