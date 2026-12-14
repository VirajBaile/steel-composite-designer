import pytest
from scd.core.records import CalcRecord, Verdict
from scd.core.units import kN, kNm, to_kN, to_kNm


def _rec(result, limit):
    return CalcRecord.check(key="x", title="t", clause="c", formula="f",
                            values={}, result=result, unit="", limit=limit)


def test_check_ok():
    r = _rec(11.6, 11.84)
    assert r.verdict is Verdict.OK
    assert r.utilisation == pytest.approx(11.6 / 11.84)


def test_check_not_ok():
    assert _rec(12.0, 11.84).verdict is Verdict.NOT_OK


def test_info_record_has_no_utilisation():
    r = CalcRecord(key="a", title="A", clause="", formula="", values={}, result=1.0, unit="mm")
    assert r.verdict is Verdict.INFO and r.utilisation is None


def test_units_roundtrip():
    assert to_kN(kN(5.0)) == pytest.approx(5.0)
    assert kNm(1.0) == 1e6 and to_kNm(2e6) == 2.0
