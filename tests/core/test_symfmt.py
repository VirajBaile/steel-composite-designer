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
               if not symfmt.sample(rec)]
    assert missing == []
