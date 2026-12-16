from scd.core.code_values import PICKS, picks_for_ui
from scd.modules.checks.inputs import GROUPS as CK_GROUPS, STUD_DIAS, CheckInputs
from scd.modules.design_data.fields import SPEC as DD_SPEC
from scd.modules.design_data.model import DesignData

CK_NAMES = {n for _, rows in CK_GROUPS for n, *_ in rows}


def test_every_pick_names_a_real_numeric_input():
    for name in PICKS:
        assert name in CK_NAMES or (name in DD_SPEC and DD_SPEC[name][3] is not None), name


def test_every_pick_cites_a_code_and_has_options():
    for name, p in PICKS.items():
        assert p["source"].strip(), name
        assert len(p["options"]) >= 1, name


def test_stud_diameter_is_strict_and_matches_irc22_table7():
    p = PICKS["stud_dia"]
    assert p["strict"] is True
    assert tuple(v for v, _ in p["options"]) == STUD_DIAS


def test_defaults_are_in_the_lists():
    """The shipped default of each picked input is one of the code values offered."""
    ck, dd = CheckInputs(), DesignData()
    for name, p in PICKS.items():
        obj = ck if name in CK_NAMES else dd
        vals = [v for v, _ in p["options"]]
        assert any(abs(getattr(obj, name) - v) < 1e-9 for v in vals), (name, getattr(obj, name), vals)


def test_ui_payload_is_plain_json():
    ui = picks_for_ui()
    assert ui["gamma_mw"]["options"][1] == [1.5, "1.50 field welds"]
    assert isinstance(ui["stud_dia"]["options"][0], list)


def test_only_table_values_where_the_code_gives_one():
    """Device QA 2026-12-16: list only what the cited table holds; 'Other' covers the rest."""
    assert [v for v, _ in PICKS["gamma_m0"]["options"]] == [1.10]
    assert [v for v, _ in PICKS["stud_fu"]["options"]] == [495.0]
    assert max(v for v, _ in PICKS["stud_height"]["options"]) == 100.0
    cats = [v for v, _ in PICKS["detail_flange"]["options"]]
    assert 67.0 in cats and 27.0 in cats and 74.0 not in cats


def test_worked_rows_carry_their_own_formula_value_and_unit():
    """v0.17 Excel columns: description | symbol | = | formula | value | unit."""
    from scd.core import symfmt
    from scd.modules.checks.runner import run_checks
    from scd.project.model import Project
    rec = next(r for r in run_checks(Project.default()).results["uls_shear"]["End span"] if r.key == "shear_buckling")
    kv = next(r for r in symfmt.sample(rec, "uls_shear") if r.get("sym") == "K<sub>v</sub>")
    assert kv["fx"] and kv["fx"][0].startswith("5.35") and kv["val"] and kv["unit"] == ""


def test_table_c1_has_the_default_and_every_case_is_complete():
    from scd.core.code_values import C123
    ck = CheckInputs()
    assert any((c1, c2, c3) == (ck.c1, ck.c2, ck.c3) for _, _, c1, c2, c3 in C123)     # default = SS + UDL, K = 1
    assert len(C123) == 10 + 27 and all(len(c) == 5 for c in C123)
