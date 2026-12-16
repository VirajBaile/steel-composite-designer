"""Basis of design as a flow chart (Viraj 2026-12-16): each box opens its check, each clause opens the code."""
from scd.app.session import Session
from scd.modules.checks.flow import design_flow


def test_flow_lanes_in_design_order():
    lanes = design_flow()
    assert [l["title"].split(" · ")[0] for l in lanes] == ["1", "2", "3", "4", "5", "6"]
    assert "bare steel" in lanes[1]["title"]
    assert [s["key"] for s in lanes[1]["steps"]] == ["uls_flexure_construction", "uls_shear_construction"]


def test_every_step_has_a_page_and_clauses():
    for lane in design_flow():
        for s in lane["steps"]:
            assert s["page"] and s["title"] and s["module"]
            assert s["cites"], s["key"]
            assert all(c["id"] and c["cite"] for c in s["cites"])


def test_construction_box_cites_the_ltb_annex():
    st = {s["key"]: s for l in design_flow() for s in l["steps"]}
    ids = [c["id"] for c in st["uls_flexure_construction"]["cites"]]
    assert "IRC24:509.2.2" in ids and "IRC24:Table C.1" in ids


def test_meta_carries_the_flow():
    assert Session().meta()["flow"] == design_flow()
