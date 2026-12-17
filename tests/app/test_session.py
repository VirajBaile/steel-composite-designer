"""The app session: everything the window can ask for, as JSON-ready dicts."""
import json

import pytest

from scd.app.session import Session


def _js(x):
    return json.loads(json.dumps(x))   # must be JSON-serialisable


def test_state_is_json_and_has_modules():
    s = Session()
    st = _js(s.state())
    assert st["project"]["girder"] == "inner"
    assert list(st["project"]["sections"]) == ["End", "Mid"]
    assert st["dirty"] is False and st["path"] is None
    keys = [m["key"] for m in _js(s.meta())["modules"]]
    assert keys[:2] == ["design_data", "section_properties"]


def test_meta_lists_fields_and_grades():
    m = _js(Session().meta())
    assert "M45" in m["concrete_grades"] and "E350" in m["steel_grades"]
    names = [f["name"] for g in m["groups"] for f in g["fields"]]
    assert "span_eff" in names and "concrete_grade" in names


def test_example_loads_pp83():
    s = Session()
    s.open_example()
    assert s.state()["project"]["info"]["structure"].startswith("PP83")


def test_set_design_valid_returns_derived_and_marks_dirty():
    s = Session()
    d = s.state()["project"]["design"]
    d["slab_t"] = 250
    r = _js(s.set_design(d, "outer"))
    assert r["errors"] == []
    assert s.project.deck.t == 250 and s.project.girder == "outer"
    derived = {x["key"]: x for x in r["derived"]}
    assert derived["b_eff_outer"]["result"] == pytest.approx(2625)
    assert s.state()["dirty"] is True


def test_set_design_invalid_keeps_last_valid():
    s = Session()
    d = s.state()["project"]["design"]
    d["span_eff"] = 90000
    r = s.set_design(d, "inner")
    assert any("total span" in e for e in r["errors"])
    assert s.project.design.span_eff == 58174


def test_set_design_bad_types_reported_not_raised():
    s = Session()
    d = s.state()["project"]["design"]
    d["n_girders"] = "abc"
    assert s.set_design(d, "inner")["errors"]


def test_set_section_preview_and_errors():
    s = Session()
    g = s.state()["project"]["sections"]["Mid"]
    g["web_t"] = 22
    r = _js(s.set_section("Mid", g))
    assert r["errors"] == [] and s.project.sections["Mid"].web_t == 22
    assert r["preview"]["class"] in ("Plastic", "Compact", "Semi-Compact", "Slender")
    g["web_t"] = 0
    r = s.set_section("Mid", g)
    assert any("Web thickness" in e for e in r["errors"])
    assert s.project.sections["Mid"].web_t == 22


def test_section_add_rename_delete():
    s = Session()
    s.add_section("Splice I", "Mid")
    assert list(s.project.sections) == ["End", "Mid", "Splice I"]
    s.rename_section("Splice I", "Splice 1")
    assert "Splice 1" in s.project.sections
    with pytest.raises(ValueError):
        s.add_section("Mid", "End")
    s.delete_section("Splice 1")
    s.delete_section("End")
    with pytest.raises(ValueError):
        s.delete_section("Mid")       # keep at least one


def test_run_gives_results_matching_engine():
    s = Session()
    s.open_example()
    s.project.design.web_method = "sp120"         # Excel design note working
    r = _js(s.run())
    mid = next(x for x in r["sections"] if x["label"] == "Mid")
    assert mid["revised"][0]["name"] == "Steel only"
    assert round(mid["revised"][0]["props"]["A"]) == 97618
    assert mid["class"] == "Semi-Compact"
    assert any(rec["key"] == "class_web" for rec in mid["records"])
    assert mid["girder"]["web_d"] == 2275 and mid["deck"]["b_eff"] == 2250


def test_run_refused_when_inputs_invalid():
    s = Session()
    d = s.state()["project"]["design"]
    s.project.design.span_eff = 99999999
    r = s.run()
    assert r["errors"] and "total span" in r["errors"][0]


def test_save_open_roundtrip_and_pdf(tmp_path):
    s = Session()
    s.open_example()
    f = tmp_path / "a.sbd"
    s.save(str(f))
    assert s.state()["dirty"] is False and s.state()["path"] == str(f)
    s2 = Session()
    s2.open(str(f))
    assert s2.project == s.project
    pdf = tmp_path / "a.pdf"
    r = s2.export_pdf(str(pdf))
    assert r["ok"] and pdf.stat().st_size > 10_000


def test_open_bad_file_gives_message(tmp_path):
    f = tmp_path / "bad.sbd"
    f.write_text("{nope")
    r = Session().open(str(f))
    assert r["ok"] is False and "bad.sbd" in r["error"]


def test_set_info():
    s = Session()
    s.set_info({"client": "X", "project": "P", "unknown": 1})
    assert s.project.info.client == "X"


def test_run_carries_excel_style_layout():
    s = Session()
    s.open_example()
    s.project.design.web_method = "sp120"         # Excel design note working
    mid = next(x for x in _js(s.run())["sections"] if x["label"] == "Mid")
    assert round(mid["web_rev"]["start"], 1) == 534.3
    assert mid["class_table"]["overall"] == ["Slender", "Slender"]
    assert any(r["case"] == "Welded section" for r in mid["class_table"]["rows"])
    comp = mid["revised"][0]["components"]
    assert comp[1]["name"] == "Web above hole" and round(comp[1]["h"], 1) == 534.3


def test_forces_default_edit_and_save(tmp_path):
    s = Session()
    st = s.state()
    assert [l["name"] for l in st["project"]["forces"]["locations"]] == ["End span", "Splice I", "Splice II", "Mid span"]
    f = st["project"]["forces"]
    f["locations"][3]["combos"]["ULS"][0]["My"] = -100
    r = s.set_forces(f)
    assert r["errors"] == [] and any("negative" in w for w in r["warnings"])
    s.save(str(tmp_path / "p.sbd"))
    s2 = Session()
    s2.open(str(tmp_path / "p.sbd"))
    assert s2.state()["project"]["forces"]["locations"][3]["combos"]["ULS"][0]["My"] == -100


def test_forces_reject_bad_section_and_follow_renames():
    s = Session()
    f = s.state()["project"]["forces"]
    f["locations"][0]["section"] = "Nope"
    assert s.set_forces(f)["errors"]
    s.rename_section("Mid", "Midspan")
    assert s.state()["project"]["forces"]["locations"][3]["section"] == "Midspan"


def test_forces_excel_template_and_import(tmp_path):
    s = Session()
    out = tmp_path / "t.xlsx"
    assert s.forces_template(str(out))["ok"]
    from scd.modules.forces.excel import read_workbook, write_workbook
    f = read_workbook(out)
    f.locations[3].combos["ULS"][0].My = 555
    write_workbook(f, out)
    r = s.forces_import(str(out))
    assert r["ok"] and s.state()["project"]["forces"]["locations"][3]["combos"]["ULS"][0]["My"] == 555


def test_old_files_get_default_forces():
    s = Session()
    s.open_example()
    assert len(s.state()["project"]["forces"]["locations"]) == 4


def test_run_includes_design_checks():
    import json
    from scd.app.session import Session
    s = Session()
    s.open_example()
    r = s.run()
    c = r["checks"]
    assert not c["errors"] and c["locations"] == ["End span", "Splice I", "Splice II", "Mid span"]
    assert "uls_flexure" in c["results"] and c["summary"]
    json.loads(json.dumps(r, allow_nan=False))


def test_set_checks_validates():
    from scd.app.session import Session
    s = Session()
    assert s.set_checks({"stud_dia": 21})["errors"]
    assert s.set_checks({"stud_dia": 22})["errors"] == []
    assert s.project.checks.stud_dia == 22 and s.state()["project"]["checks"]["stud_dia"] == 22


def test_meta_lists_check_modules_ready():
    from scd.app.session import Session
    m = Session().meta()
    ready = [x["number"] for x in m["modules"] if x["ready"]]
    assert ready == list(range(1, 16)) and m["check_groups"]


def test_empty_forces_get_excel_placeholders_on_open(tmp_path):
    from scd.project.model import default_forces
    s = Session()
    s.project.forces = default_forces(s.project.sections)
    out = tmp_path / "empty.sbd"
    s.save(str(out))
    s2 = Session()
    assert s2.open(str(out))["ok"]
    f = s2.project.forces
    assert sum(1 for l in f.locations for t in l.combos for r in l.combos[t] if r.My) > 0
    assert any(l.combos["Construction"] and l.combos["Construction"][0].My for l in f.locations)
    assert "placeholder" in s2.state()["forces_note"].lower()


def test_fill_placeholder_forces_on_request():
    from scd.project.model import default_forces
    s = Session()
    s.project.forces = default_forces(s.project.sections)
    r = s.fill_placeholder_forces()
    assert not r["errors"] and [l.name for l in s.project.forces.locations] == ["End span", "Splice I", "Splice II", "Mid span"]


# ----- bridge layout (Module 1, v0.13)
def test_state_has_bridge_layout_and_components():
    st = _js(Session().state())
    assert st["project"]["layout"]["spans"] == [57174.0]
    b = st["bridge"]
    assert b["errors"] == [] and b["plan"]["girders"][0]["name"] == "G1"
    assert any(c["key"] == "splices" and c["count"] == 44 for c in b["components"])


def test_set_layout_validates_and_marks_dirty():
    s = Session()
    lay = _js(s.state())["project"]["layout"]
    lay["splices"] = [20000, 10000]
    out = s.set_layout(lay)
    assert out["errors"] and s.dirty is False
    lay["splices"] = [15000, 30000, 47000]
    out = s.set_layout(lay)
    assert out["errors"] == [] and s.dirty is True
    assert out["bridge"]["components"][1]["count"] == 33


def test_sync_layout_copies_counts_into_check_inputs():
    s = Session()
    assert s.state()["bridge"]["diffs"]                 # Excel check inputs differ from the drawing layout
    s.sync_layout()
    assert s.state()["bridge"]["diffs"] == []
    assert s.project.checks.stiffener_spacing == 2500


def test_renaming_a_section_renames_its_zones():
    s = Session()
    s.rename_section("Mid", "Midspan")
    assert [z.section for z in s.project.layout.zones] == ["End", "Midspan", "End"]
    s.delete_section("Midspan")
    assert [z.section for z in s.project.layout.zones] == ["End", "End", "End"]


def test_fewer_girders_trims_the_stopper_lists():
    s = Session()
    d = _js(s.state())["project"]["design"]
    d["n_girders"] = 8
    assert s.set_design(d, "inner")["errors"] == []
    lay = s.project.layout
    assert lay.long_stopper_girders == list(range(1, 9)) and lay.n_bearings == 8
    assert all(b <= 7 for b in lay.trans_stopper_bays)
    assert s.state()["bridge"]["errors"] == []


def test_total_span_follows_the_spans():
    s = Session()
    lay = _js(s.state())["project"]["layout"]
    lay["span_type"], lay["spans"] = "continuous", [40000, 45000]
    assert s.set_layout(lay)["errors"] == []
    assert s.project.design.span_total == 85000 + 2 * s.project.design.bearing_to_ej


def test_splice_symbols_say_what_they_are_in_the_splice_module():
    from scd.core.symbols import describe
    assert "gap" in describe("c", "splice") and "cover plate" in describe("L", "splice")


def test_splice_cover_plates_must_stay_clear_of_a_taper():
    s = Session()
    lay = _js(s.state())["project"]["layout"]
    lay["splices"][0] = 10500          # centre clear of the taper (10.82 m) but the 1 080 mm plates reach 11.04 m
    errs = s.set_layout(lay)["errors"]
    assert any("cover plates" in e for e in errs)


def test_effective_span_is_the_full_girder_length():
    s = Session()
    assert s.project.design.span_eff == 58174            # 57 174 bearing c/c + 2 x 500 (Viraj)
    lay = _js(s.state())["project"]["layout"]
    lay["spans"] = [50000]
    lay["splices"] = [10070, 22070, 34070, 40000]
    lay["bracing_x"] = [2570 + 5000 * k for k in range(9)]
    assert s.set_layout(lay)["errors"] == []
    assert s.project.design.span_eff == 51000


def test_design_data_steel_grade_reaches_every_section():
    """Viraj 2026-12-17: changing E350 to E450 in Design Data left MdLT unchanged (sections kept their own grade)."""
    s = Session()
    d = _js(s.state())["project"]["design"]
    d["steel_grade"] = "E450"
    assert s.set_design(d, "inner")["errors"] == []
    assert {g.grade for g in s.project.sections.values()} == {"E450"}
