"""Clause side window: citations in the text become links; a clause resolves to its page in the code PDF."""
from pathlib import Path

from scd.knowledge import codes


def test_linkify_marks_each_citation_with_its_code():
    h = codes.linkify("Steel alone (IRC:22 cl. 603.3.3.1, IRC:SP:120 C.3.3.3.1). Strength to IRC:24 cl. 509.2.1.2.")
    assert 'data-cite="IRC:22-2015 cl. 603.3.3.1"' in h
    assert 'data-cite="IRC:SP:120-2018 C.3.3.3.1"' in h
    assert 'data-cite="IRC:24-2010 cl. 509.2.1.2"' in h
    assert h.count("<a ") == 3


def test_bare_clause_takes_the_last_code():
    h = codes.linkify("IRC:22 Annex I.1.1 Table I.1. Connectors spaced to cl. 606.9, so Class 1 (cl. 603.1.3(1)).")
    assert 'data-cite="IRC:22-2015 cl. 606.9"' in h
    assert 'data-cite="IRC:22-2015 cl. 603.1.3(1)"' in h
    assert 'data-cite="IRC:22-2015 Table I.1"' in h


def test_unknown_clause_stays_plain_text():
    assert "<a" not in codes.linkify("See IRC:24 cl. 999.9.9 and EN 1993-1-5 cl. 5.")


def test_chips_from_record_clause():
    ch = codes.chips("IRC:24-2010 Annex C, cl. C1.2, Table C.1; IRC:24-2010 cl. 509.3.1")
    assert [c["id"] for c in ch] == ["IRC24:Annex C", "IRC24:Table C.1", "IRC24:509.3.1"]
    assert ch[-1]["label"] == "IRC:24 cl. 509.3.1"


def test_clause_info_gives_page_title_and_text():
    it = codes.clause_info("IRC:24-2010 cl. 509.4.1.1")["items"][0]
    assert it["id"] == "IRC24:509.4.1.1" and it["pdf_page"] == 99 and it["prefix"] == "IRC24"
    assert "shear area" in it["excerpt"].lower()


def test_clause_info_shows_amendments():
    it = codes.clause_info("IRC:22-2015 cl. 603.1.3(4)")["items"][0]
    assert it["amended"] and "2017" in it["amended"][0]["by"]


def test_find_pdf_exact_name_then_pattern(tmp_path: Path):
    (tmp_path / "22. IRC 22 - 2015 - STEEL COMPOSITE BRIDGES.pdf").write_bytes(b"%PDF")
    (tmp_path / "IRC SP 120 2018.pdf").write_bytes(b"%PDF")
    (tmp_path / "IRC SP 120 2024 revised.pdf").write_bytes(b"%PDF")
    assert codes.find_pdf("IRC22", tmp_path).name.startswith("22. IRC 22")
    assert codes.find_pdf("SP120", tmp_path).name == "IRC SP 120 2024 revised.pdf"   # newest revision wins
    assert codes.find_pdf("IRC24", tmp_path) is None


def test_default_folder_walks_up_to_the_book_bank(tmp_path: Path):
    bank = tmp_path / "Steel Bridge Book Bank"
    bank.mkdir()
    exe = tmp_path / "SCD" / "dist_v1" / "app"
    exe.mkdir(parents=True)
    assert codes.default_dir([exe]) == bank


def test_server_serves_clause_and_pdf(tmp_path: Path):
    import json
    import urllib.request

    from scd.app.server import App, start
    bank = tmp_path / "codes"
    bank.mkdir()
    (bank / "24. IRC 24 - 2010 - STEEL BRIDGES.pdf").write_bytes(b"%PDF-1.4 test")
    app = App(key="k", data_dir=tmp_path / "data")
    srv = start(app)
    try:
        base = f"http://127.0.0.1:{app.port}"
        post = lambda n, b: json.loads(urllib.request.urlopen(urllib.request.Request(
            f"{base}/api/{n}", json.dumps(b).encode(), {"X-App-Key": "k", "Content-Type": "application/json"})).read())
        assert post("set_codes_dir", {"path": str(bank)})["ok"]
        out = post("clause", {"cite": "IRC:24-2010 cl. 509.4.1.1"})
        assert out["items"][0]["pdf"].startswith("24. IRC 24") and out["codes_dir"] == str(bank)
        r = urllib.request.urlopen(urllib.request.Request(f"{base}/api/codepdf/IRC24", headers={"X-App-Key": "k"}))
        assert r.headers["Content-Type"] == "application/pdf" and r.read().startswith(b"%PDF")
        try:
            urllib.request.urlopen(f"{base}/api/codepdf/IRC24")       # no key: refused
            raise AssertionError("served without the key")
        except urllib.error.HTTPError as e:
            assert e.code == 403
    finally:
        srv.shutdown()


def test_annex_letter_is_linked():
    assert 'data-cite="IRC:24-2010 Annex C"' in codes.linkify("General expression, IRC:24 Annex C cl. C1.2.")


def test_amendment_files_never_replace_the_code(tmp_path: Path):
    (tmp_path / "22. IRC 22 - 2015 - STEEL COMPOSITE BRIDGES.pdf").write_bytes(b"%PDF")
    (tmp_path / "AMMENDMENTS AND ERRATA TO IRC 22 FROM 2017 TO 2020.pdf").write_bytes(b"%PDF")
    assert codes.find_pdf("IRC22", tmp_path).name.startswith("22. IRC 22")
