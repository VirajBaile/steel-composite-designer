import pytest
from scd.modules.forces.model import (COMBO_TYPES, COMPONENTS, ForceRow, Forces, Location, default_forces,
                                     forces_from_dict, parse_paste, stage_split)


def test_default_layout_matches_viraj_template():
    f = default_forces(["End", "Mid"])
    assert [l.name for l in f.locations] == ["End span", "Splice I", "Splice II", "Mid span"]
    mid = f.locations[-1]
    assert mid.section == "Mid" and f.locations[0].section == "End"
    assert [len(mid.combos[t]) for t in COMBO_TYPES] == [8, 3, 1, 4, 4, 1, 1]
    assert mid.combos["ULS"][0].name == "Comb 1"
    assert COMPONENTS == ("N", "Vy", "Vz", "Mx", "My", "Mz")


def test_roundtrip_dict():
    f = default_forces(["End", "Mid"])
    f.locations[3].combos["ULS"][0].My = 29612
    g = forces_from_dict(f.to_dict())
    assert g.locations[3].combos["ULS"][0].My == 29612
    assert g.factors == f.factors


def test_stage_split_takes_out_factored_permanent_moments():
    loc = Location("Mid span", "Mid")
    loc.perm_steel.My, loc.perm_long.My = 6000.0, 2400.0
    f = Forces([loc])
    row = ForceRow("Comb 1", My=30000.0)
    s = stage_split(f, loc, "ULS", row)
    assert s == pytest.approx({"steel": 1.35 * 6000, "long": 1.35 * 2400, "short": 30000 - 1.35 * 8400})


def test_flip_sign_of_my():
    loc = Location("Mid span", "Mid", flip_my=True)
    loc.combos["ULS"].append(ForceRow("Comb 1", My=-100.0))
    assert loc.design_row(loc.combos["ULS"][0]).My == 100.0


def test_warns_when_midspan_uls_moment_is_hogging():
    f = default_forces(["Mid"])
    f.locations[-1].combos["ULS"][0].My = -500
    assert any("Mid span" in w and "negative" in w for w in f.warnings())


def test_validate_rejects_unknown_section_and_duplicate_names():
    f = Forces([Location("A", "Nope"), Location("A", "Mid")])
    errs = f.validate(["Mid"])
    assert any("Nope" in e for e in errs) and any("twice" in e for e in errs)


@pytest.mark.parametrize("text,expected", [
    ("1\t2\t3\t4\t5\t6", [[1, 2, 3, 4, 5, 6]]),
    ("Comb 1\t1,234.5\t-2\t3\t4\t5\t6\r\nComb 2\t7\t8\t9\t10\t11\t12\r\n", [["Comb 1", 1234.5, -2, 3, 4, 5, 6], ["Comb 2", 7, 8, 9, 10, 11, 12]]),
    ("5  6   7", [[5, 6, 7]]),
])
def test_parse_paste(text, expected):
    assert parse_paste(text) == expected


def test_excel_template_roundtrip(tmp_path):
    from scd.modules.forces.excel import read_workbook, write_workbook
    f = default_forces(["End", "Mid"])
    f.locations[3].combos["ULS"][1].My = 29612.5
    f.locations[3].combos["Rare"][0].Vz = -994
    f.locations[0].perm_long.My = 1342
    f.locations[0].flip_my = True
    path = tmp_path / "forces.xlsx"
    write_workbook(f, path)
    g = read_workbook(path)
    assert [l.name for l in g.locations] == [l.name for l in f.locations]
    assert g.locations[3].combos["ULS"][1].My == 29612.5 and g.locations[3].combos["Rare"][0].Vz == -994
    assert g.locations[0].perm_long.My == 1342 and g.locations[0].flip_my and g.locations[0].section == "End"
    assert [len(g.locations[3].combos[t]) for t in COMBO_TYPES] == [8, 3, 1, 4, 4, 1, 1]


def test_excel_import_tolerates_added_rows(tmp_path):
    import openpyxl
    from scd.modules.forces.excel import read_workbook, write_workbook
    f = default_forces(["Mid"])
    path = tmp_path / "f.xlsx"
    write_workbook(f, path)
    wb = openpyxl.load_workbook(path)
    ws = wb["Mid span"]
    r = next(i for i in range(1, ws.max_row + 1) if ws.cell(i, 2).value == "Comb 8")
    ws.insert_rows(r + 1)
    ws.cell(r + 1, 2, "Comb 9"); ws.cell(r + 1, 7, 123)
    wb.save(path)
    uls = read_workbook(path).locations[-1].combos["ULS"]
    assert len(uls) == 9 and uls[-1].My == 123
