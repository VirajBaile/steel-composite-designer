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
        assert len(p["options"]) >= 2, name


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
