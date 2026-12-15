"""Code-style presentation helpers: subscripts, x10^n numbers and a worked sample for every check."""
from scd.core import symfmt
from scd.modules.checks.runner import run_checks
from scd.project.model import Project


def test_subscripts_symbols_in_text():
    assert symfmt.sub("Md,LT = 13,702", {"Md,LT"}) == "M<sub>d,LT</sub> = 13,702"


def test_large_numbers_use_power_of_ten_and_infinity_is_safe():
    assert symfmt.num(5.177e7, "mm3") == "5.177 × 10<sup>7</sup>"
    assert symfmt.num(float("inf")) == "∞"


def test_every_check_has_a_worked_sample():
    r = run_checks(Project.default())
    missing = [(m, loc, rec.key) for m, by in r.results.items() for loc, recs in by.items() for rec in recs
               if not symfmt.sample(rec) and (rec.values or rec.limit is not None)]  # narrative-only records have no numbers
    assert missing == []


def _recs(module):
    r = run_checks(Project.default())
    return [rec for recs in r.results[module].values() for rec in recs]


def test_seismic_force_symbols_are_zone_and_importance_factor():
    from scd.core.symbols import describe
    assert describe("Z", "seismic_stopper").startswith("Zone factor")
    assert describe("I", "seismic_stopper").startswith("Importance factor")


def test_result_line_stops_before_the_limit():
    for rec in _recs("seismic_stopper") + _recs("stiffeners"):
        for row in symfmt.sample(rec):
            if "parts" in row:
                assert not any("≤" in p for p in row["parts"]), (rec.key, row)


def test_high_shear_stopper_compares_with_mdv():
    for rec in _recs("seismic_stopper"):
        if rec.key.endswith("_m") and "Mdv" in rec.values:
            assert rec.syms()[1] == "Mdv"


def test_pdf_numbers_have_no_e_notation():
    from scd.report.pdf import fnum
    assert "E" not in fnum(5.1767e7, "mm3") and "10⁷" in fnum(5.1767e7, "mm3")


def test_narrative_record_has_no_empty_table_and_shear_formula_is_complete():
    from scd.app.session import record_dict
    r = run_checks(Project.default())
    recs = r.results["uls_shear"]["End span"]
    kv = next(x for x in recs if x.key == "shear_buckling")
    assert symfmt.formula_lines(kv)[0].startswith("K<sub>v</sub> = 5.35")
    d = record_dict(next(x for x in recs if x.key == "shear_end_panel"), "uls_shear")
    assert "basish" in d and "titleh" in d


def test_drag_coefficient_and_multiply_sign():
    assert symfmt.fml("γw x Pz G CD h s", {"γw", "Pz", "CD"}) == "γ<sub>w</sub> × P<sub>z</sub> G C<sub>D</sub> h s"
