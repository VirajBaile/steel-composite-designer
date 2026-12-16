from scd.modules.section_properties.qa import qa_rows
from scd.modules.section_properties.runner import run_section_calcs
from tests.fixtures.pp83_84a import MID, DECK
from tests.fixtures.pp83_84a_reference import reference_mm, STAGES


def test_qa_rows_cover_all_stage_values():
    rep = run_section_calcs("Mid", MID, DECK, 7.5, 15, method="sp120")
    rows = qa_rows(rep, {s: reference_mm("Mid", s) for s in STAGES})
    assert len(rows) == 6 + 8 + 8
    assert all(r.status() == "MATCH" for r in rows)
