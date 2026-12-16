"""The IRC code knowledge graph: builds cleanly, covers every clause the app cites, links every module."""
import json

import pytest

from scd.core.references import REFS
from scd.knowledge.graph import DATA, PREFIX, build, find_citations
from scd.modules.checks import MODULES


@pytest.fixture(scope="module")
def g():
    return build()


def test_graph_is_consistent(g):
    assert g.validate() == []
    s = g.stats()
    assert s["codes"]["IRC:24-2010"] > 500 and s["codes"]["IRC:SP:120-2018"] > 100
    assert s["codes"]["IRC:SP:143-2024"] > 150 and s["codes"]["IRC:22-2015"] > 150
    assert s["codes"]["IRC:112-2020"] > 400


@pytest.mark.parametrize("key", [k for k, r in REFS.items() if r.code in PREFIX])
def test_every_app_citation_resolves(g, key):
    items = g.resolve_items(REFS[key].text)
    assert items and all(nid for _, nid in items), items
    assert g.for_ref_key(key)


@pytest.mark.parametrize("mod", [m.key for m in MODULES] + ["design_data", "forces", "section_properties"])
def test_every_module_has_clauses(g, mod):
    assert f"mod:{mod}" in g.nodes
    assert len(g.for_module(mod)) >= 2


@pytest.mark.parametrize("mod", ["design_data", "section_properties", "forces", "uls_flexure", "uls_shear"])
def test_focus_modules_are_curated(g, mod):
    curated = [n for n in g.for_module(mod) if n.get("summary")]
    assert len(curated) >= 4, [n["id"] for n in curated]


@pytest.mark.parametrize("text, expected", [
    ("IRC:24-2010 cl. 509.4.1.1", ["IRC24:509.4.1.1"]),
    ("IRC:22-2015 cl. 603.1.3(4), Fig. 4b", ["IRC22:603.1.3", "IRC22:Fig. 4b"]),
    ("IRC:24-2010 Annex C, cl. C1.2, Table C.1", ["IRC24:Annex C", "IRC24:Table C.1"]),
    ("IRC:24-2010 cl. 509.2.1.3, 510.2", ["IRC24:509.2.1.3", "IRC24:510.2"]),
    ("IRC:22-2015 Annex I.1.1, Table I.1", ["IRC22:I.1.1", "IRC22:Table I.1"]),
    ("IRC:SP:120-2018 Annexure 2", ["SP120:Annex 2"]),
    ("IRC:22-2015 cl. 601.4, Table 1; IRC:SP:120 C.4.3.1", ["IRC22:601.4", "IRC22:Table 1", "SP120:C.4.3.1"]),
])
def test_resolve(g, text, expected):
    assert g.resolve(text) == expected


def test_sp120_explains_irc22(g):
    for n in json.loads((DATA / "extracted" / "sp120.json").read_text(encoding="utf-8"))["nodes"]:
        if n.get("irc22"):
            assert [e for e in g.out_edges(n["id"], "explains")], n["id"]
    assert g.nodes["IRC22:603.3.3.2"]["verified"] == "text"
    assert g.nodes["IRC22:603.3.3.2"]["page"] == "18"


def test_amendments(g):
    assert len(g.out_edges("amd:IRC22-1-2017", "amends")) == 12
    assert g.nodes["IRC22:Fig. 4b"]["amended"]
    assert any("dc(eff)" in f["expr"] for f in g.formulas("IRC22:Fig. 4b"))
    assert "least" in g.nodes["IRC22:606.4.2"]["amended"][0]["change"].lower()


def test_delegation_chain(g):
    assert g.trace("SP143:7") == ["SP143:7", "IRC24:509.4"]
    assert "IRC24:510.2" in g.trace("IRC22:603.3.3.3")


def test_formulas_and_symbols(g):
    shear = g.formulas("IRC24:509.4.2.2")
    assert any("τb" in f["expr"] for f in shear)
    for e in g.edges:
        if e["type"] == "uses_symbol":
            assert g.nodes[e["target"]]["kind"] == "symbol"


def test_unverified_codes_are_flagged(g):
    for n in g.nodes.values():
        if n.get("code") in ("IRC:6-2017", "IS 800:2007") and n["kind"] != "code":
            assert n["verified"] == "unverified", n["id"]


def test_prose_citations():
    assert find_citations("Kv (IRC:24 cl. 509.4.2.2); see also Table C.1") == ["IRC:24 cl. 509.4.2.2", "IRC:24 Table C.1"]


def test_usage_file_names_real_keys():
    usage = json.loads((DATA / "usage.json").read_text(encoding="utf-8"))
    for mod, info in usage["modules"].items():
        assert set(info["ref_keys"]) <= set(REFS), mod
