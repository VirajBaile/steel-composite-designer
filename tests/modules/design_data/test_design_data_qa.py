from scd.modules.design_data.calcs import run_design_data
from scd.modules.design_data.model import DesignData
from scd.modules.design_data.qa import qa_rows
from tests.fixtures.pp83_84a_sheet2 import NOTES, SHEET2


def test_all_sheet2_values_match():
    rows = qa_rows(run_design_data(DesignData(), 600), SHEET2, NOTES)
    assert len(rows) == len(SHEET2)
    assert {r.item: r.status(tol_pct=1e-4) for r in rows} == {k: "MATCH" for k in SHEET2}
    assert any("known difference #6" in r.note for r in rows)
