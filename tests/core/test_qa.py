import openpyxl
import pytest
from scd.core.qa import QARow, write_qa_workbook


def test_qarow_difference():
    r = QARow(section="Mid", stage="Steel only", item="A", unit="mm2", reference=100.0, app=101.0)
    assert r.diff_pct == pytest.approx(1.0)
    assert r.status(tol_pct=0.5) == "CHECK" and r.status(tol_pct=2) == "MATCH"
    assert QARow("Mid", "x", "y", "", None, 5.0).status() == "NO REF"


def test_workbook_written(tmp_path):
    rows = [QARow("Mid", "Steel only", "A", "mm2", 99250.0, 99250.0),
            QARow("End", "Steel only", "I", "mm4", 6.8213e10, 6.5503e10, note="Excel uses mid NA")]
    path = tmp_path / "qa.xlsx"
    write_qa_workbook("Section Properties", "0.1.0", rows, path)
    ws = openpyxl.load_workbook(path).active
    header = [c.value for c in ws[3]]
    assert header[:8] == ["Section", "Stage", "Item", "Unit", "Excel", "App", "Diff %", "Status"]
    assert ws.cell(4, 8).value == "MATCH" and ws.cell(5, 8).value == "CHECK"
