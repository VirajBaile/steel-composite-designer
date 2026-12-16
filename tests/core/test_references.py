"""Every clause the app prints must come from the checked register in scd.core.references."""
import pytest
from scd.core.references import REFS, cite, is_cited, used_codes
from scd.modules.design_data.calcs import run_design_data
from scd.modules.design_data.model import DesignData
from scd.modules.section_properties.runner import run_section_calcs
from tests.fixtures.pp83_84a import MID, END, DECK


def _records():
    recs = list(run_design_data(DesignData(), 600).records)
    for g in (MID, END):
        recs += run_section_calcs("x", g, DECK, 7.5, 15, method="sp120").records
    return recs


def test_every_record_cites_the_register():
    bad = [(r.key, r.clause) for r in _records() if not is_cited(r.clause)]
    assert not bad, bad


def test_checked_clause_numbers():
    assert REFS["modular_ratio"].clause == "cl. 604.3"          # SP:120 C.4.3, not 603.2.2
    assert REFS["classification"].code == "IRC:22-2015"
    assert "Fig. 4b" in REFS["slender_web"].clause
    assert REFS["web_revision"].code == "IRC:SP:120-2018" and REFS["web_revision"].clause == "Annexure 2"


def test_cite_joins_and_rejects_unknown():
    assert cite("eff_width") == "IRC:22-2015 cl. 603.2.1"
    with pytest.raises(KeyError):
        cite("no_such_ref")


def test_classification_records_cite_irc22():
    recs = {r.key: r for r in run_section_calcs("x", MID, DECK, 7.5, 15, method="sp120").records}
    assert "IRC:22-2015" in recs["class_web"].clause
    assert "603.1.3" in recs["effective_web"].clause and "Annexure 2" in recs["effective_web"].clause
    es = {r.key: r for r in run_design_data(DesignData(), 600).records}["Es_Ecm"]
    assert "604.3" in es.clause


def test_used_codes_lists_each_code_once():
    codes = used_codes(r.clause for r in _records())
    assert [c for c in codes if c == "IRC:22-2015"] == ["IRC:22-2015"]
    assert "IS 2062:2011" in codes and "IRC:SP:120-2018" in codes
