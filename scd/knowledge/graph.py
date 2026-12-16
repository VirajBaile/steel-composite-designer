"""Assemble and query the IRC code knowledge graph.

Layers, merged in this order:
1. data/extracted/*.json - clause skeleton of IRC:24, IRC:SP:120 and IRC:SP:143 taken from the book bank PDFs
   (tools/knowledge/extract.py). IRC:22 nodes are derived from IRC:SP:120, which prints the IRC:22 clause number
   beside each commentary heading.
2. data/curated.json - summaries, formulas, values, rules, symbols and module links checked against the code text,
   plus IRC:112 / IRC:6 nodes that are not in the book bank (flagged "unverified").
3. data/usage.json - which register keys (scd.core.references) each app module cites, traced from a run of the
   PP83-PP84 example (tools/knowledge/trace_usage.py).
4. scd.core.references.REFS - every clause the app prints is attached to its node(s).
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Iterable

DATA = Path(__file__).resolve().parent / "data"

PREFIX = {  # code label -> id prefix
    "IRC:22-2015": "IRC22", "IRC:SP:120-2018": "SP120", "IRC:24-2010": "IRC24", "IRC:112-2020": "IRC112",
    "IRC:SP:143-2024": "SP143", "IRC:6-2017": "IRC6", "IS 2062:2011": "IS2062", "IS 800:2007": "IS800",
}
CODE_OF = {v: k for k, v in PREFIX.items()}

_CODE_RE = re.compile(r"^\s*(IRC\s*:\s*SP\s*:\s*\d+|IRC\s*:\s*\d+|IS\s*:?\s*\d+)(?:\s*[-:]\s*\d{4})?\s*", re.I)
_SHORT = {"IRC:22": "IRC:22-2015", "IRC:24": "IRC:24-2010", "IRC:112": "IRC:112-2020", "IRC:6": "IRC:6-2017",
          "IRC:SP:120": "IRC:SP:120-2018", "IRC:SP:143": "IRC:SP:143-2024", "IS2062": "IS 2062:2011", "IS800": "IS 800:2007"}

EDGE_TYPES = {
    "part_of": "Sub-clause, table or figure belongs to this clause or code",
    "cites": "Clause text refers to the target",
    "explains": "Commentary (IRC:SP:120) explains the target clause of IRC:22",
    "delegates_to": "Clause says to design to the target clause instead",
    "calls_up": "Code calls up another code",
    "uses": "Clause relies on the target (a table, annex or other clause) for its values",
    "requires": "Clause holds only if the target is satisfied",
    "same_as": "Same rule stated in another code",
    "steel_stage_equivalent": "Target is the steel-only counterpart used by the app",
    "related": "Related provision",
    "gives": "Clause gives this formula",
    "uses_symbol": "Formula uses this symbol",
    "used_by": "App module applies this clause",
    "amends": "Published amendment changes the target clause",
}


@dataclass
class KnowledgeGraph:
    nodes: dict[str, dict] = field(default_factory=dict)
    edges: list[dict] = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    # ------------------------------------------------------------------ building
    def add(self, node: dict) -> dict:
        nid = node["id"]
        if nid in self.nodes:
            cur = self.nodes[nid]
            for k, v in node.items():
                if k == "modules":
                    cur["modules"] = sorted(set(cur.get("modules", [])) | set(v))
                elif v is not None and v != "":
                    cur[k] = v
            return cur
        self.nodes[nid] = dict(node)
        return self.nodes[nid]

    def link(self, source: str, target: str, type_: str, **extra) -> None:
        key = (source, target, type_)
        if key in self._edge_keys:
            return
        self._edge_keys.add(key)
        self.edges.append({"source": source, "target": target, "type": type_, **extra})

    def __post_init__(self):
        self._edge_keys: set = set()
        self._out: dict | None = None
        self._in: dict | None = None

    # ------------------------------------------------------------------ queries
    def node(self, nid: str) -> dict:
        return self.nodes[nid]

    def _index(self):
        if self._out is None:
            self._out, self._in = defaultdict(list), defaultdict(list)
            for e in self.edges:
                self._out[e["source"]].append(e)
                self._in[e["target"]].append(e)
        return self._out, self._in

    def out_edges(self, nid: str, *types: str) -> list[dict]:
        return [e for e in self._index()[0].get(nid, []) if not types or e["type"] in types]

    def in_edges(self, nid: str, *types: str) -> list[dict]:
        return [e for e in self._index()[1].get(nid, []) if not types or e["type"] in types]

    def children(self, nid: str) -> list[str]:
        return [e["source"] for e in self.in_edges(nid, "part_of")]

    def ancestors(self, nid: str) -> list[str]:
        out, cur = [], nid
        while True:
            up = [e["target"] for e in self.out_edges(cur, "part_of")]
            if not up or up[0] in out:
                return out
            cur = up[0]
            out.append(cur)

    def for_module(self, key: str) -> list[dict]:
        """Clauses, tables and figures an app module applies, in code order."""
        ids = {e["source"] for e in self.in_edges(f"mod:{key}", "used_by")}
        return sorted((self.nodes[i] for i in ids), key=_order)

    def modules_of(self, nid: str) -> list[str]:
        return sorted(e["target"][4:] for e in self.out_edges(nid, "used_by"))

    def formulas(self, nid: str) -> list[dict]:
        return [self.nodes[e["target"]] for e in self.out_edges(nid, "gives")]

    def for_ref_key(self, key: str) -> list[str]:
        """Node ids behind a key of scd.core.references.REFS."""
        return [i for i, n in self.nodes.items() if key in n.get("ref_keys", ())]

    def trace(self, nid: str) -> list[str]:
        """Follow delegates_to / same_as / explains from a clause to the provision that actually governs."""
        seen, todo = [], [nid]
        while todo:
            cur = todo.pop(0)
            if cur in seen:
                continue
            seen.append(cur)
            todo += [e["target"] for e in self.out_edges(cur, "delegates_to", "same_as")]
        return seen

    def search(self, text: str, limit: int = 20) -> list[dict]:
        words = [w for w in re.split(r"\W+", text.lower()) if w]
        scored = []
        for n in self.nodes.values():
            hay = " ".join(str(n.get(k, "")) for k in ("number", "title", "summary", "excerpt", "symbol", "description", "expr")).lower()
            s = sum(hay.count(w) for w in words)
            if s and all(w in hay for w in words):
                scored.append((-s - (5 if n.get("summary") else 0), n["id"]))
        return [self.nodes[i] for _, i in sorted(scored)[:limit]]

    # ------------------------------------------------------------------ citations
    def resolve(self, citation: str) -> list[str]:
        """Node ids for a citation as the app prints it, e.g. 'IRC:22-2015 cl. 601.4, Table 1; IRC:SP:120 C.4.3.1'.

        Each item resolves to the most specific node that exists (cl. 603.1.3(4) -> IRC22:603.1.3)."""
        out: list[str] = []
        for _, nid in self.resolve_items(citation):
            if nid and nid not in out:
                out.append(nid)
        return out

    def resolve_items(self, citation: str) -> list[tuple[str, str | None]]:
        res = []
        code = None
        for part in re.split(r";", citation):
            m = _CODE_RE.match(part)
            if m:
                code = _norm_code(m.group(1))
                part = part[m.end():]
            if code is None or code not in PREFIX:
                continue
            annex = None
            for item in _items(part):
                nid = self._find(PREFIX[code], item)
                if item.startswith("Annex"):
                    annex = nid
                elif nid is None and annex and not item.startswith(("Table", "Fig.")):
                    nid = annex          # 'Annex C, cl. C1.2' / 'Appendix IV, section 5(B)': the annex itself
                res.append((f"{code} {item}", nid))
        return res

    def _find(self, pre: str, item: str) -> str | None:
        item = item.strip()
        m = re.match(r"(?:Annex(?:ure)?|Appendix)\s+([A-Z]{1,4}|\d+)(?:[.\s]+(.+))?$", item)
        if m:
            letter, rest = m.group(1), m.group(2)
            if rest and re.match(r"^[\d.]+$", rest):  # 'Annex I.1.1' -> I.1.1
                cand = [f"{pre}:{letter}.{rest}"]
            else:
                cand = []
            cand += [f"{pre}:Annex {letter}"]
            for c in cand:
                got = self._climb(c)
                if got:
                    return got
            return None
        m = re.match(r"(Table|Fig\.?)\s*((?:[IVX]+\.|[A-Z]?\.?)[\d.]+[a-z]?)", item)
        if m:
            label = ("Table " if m.group(1) == "Table" else "Fig. ") + m.group(2)
            return f"{pre}:{label}" if f"{pre}:{label}" in self.nodes else None
        m = re.match(r"(?:cl\.|clause|section)?\s*([A-Z]{0,3}\.?[\dIVX]+(?:\.\d+)*)", item, re.I)
        if m:
            num = m.group(1)
            if pre == "IRC22" and re.match(r"^I{1,3}\.", num):
                return self._climb(f"IRC22:{num}")
            return self._climb(f"{pre}:{num}")
        return None

    def _climb(self, nid: str) -> str | None:
        while nid:
            if nid in self.nodes:
                return nid
            if nid.endswith(".0") and nid[:-2] in self.nodes:
                return nid[:-2]
            pre, _, num = nid.partition(":")
            if "." not in num:
                return None
            nid = f"{pre}:{num.rsplit('.', 1)[0]}"
        return None

    # ------------------------------------------------------------------ export and checks
    def to_dict(self) -> dict:
        return {"meta": self.meta, "edge_types": EDGE_TYPES, "nodes": sorted(self.nodes.values(), key=_order),
                "edges": self.edges}

    def validate(self) -> list[str]:
        errs = []
        for e in self.edges:
            for end in ("source", "target"):
                if e[end] not in self.nodes:
                    errs.append(f"edge {e['type']} {e['source']} -> {e['target']}: missing {end}")
            if e["type"] not in EDGE_TYPES:
                errs.append(f"unknown edge type {e['type']}")
        for n in self.nodes.values():
            if n["kind"] in ("clause", "table", "figure", "annex") and n.get("code") not in PREFIX:
                errs.append(f"{n['id']}: unknown code {n.get('code')}")
        return errs

    def stats(self) -> dict:
        kinds, codes, etypes = defaultdict(int), defaultdict(int), defaultdict(int)
        for n in self.nodes.values():
            kinds[n["kind"]] += 1
            if n.get("code"):
                codes[n["code"]] += 1
        for e in self.edges:
            etypes[e["type"]] += 1
        return {"nodes": len(self.nodes), "edges": len(self.edges), "kinds": dict(kinds), "codes": dict(codes),
                "edge_types": dict(etypes)}


# ---------------------------------------------------------------------- helpers
def _norm_code(raw: str) -> str:
    c = re.sub(r"\s+", "", raw).upper()
    return _SHORT.get(c, c)


def _items(part: str) -> list[str]:
    """Split 'cl. 509.2.1.3, 510.2' / 'Annex C, cl. C1.2, Table C.1' / 'Tables B.3, B.4' into single items."""
    part = re.sub(r"\([^)]*\)", "", part)            # 603.1.3(4) -> 603.1.3 ; Table 2 (contd)
    out, kind = [], "cl."
    for raw in re.split(r",|/|&|\band\b", part):
        raw = raw.strip()
        if not raw:
            continue
        m = re.match(r"(Tables?|Figs?\.?|Annex(?:ure)?|Appendix|cl\.|clauses?|section)\s*(.*)$", raw, re.I)
        if m:
            k = m.group(1).lower()
            kind = ("Table" if k.startswith("table") else "Fig." if k.startswith("fig") else
                    "Annex" if k.startswith(("annex", "appendix")) else "cl.")
            raw = m.group(2).strip()
        tok = raw.split()[0] if raw.split() else ""
        if not tok:
            if kind == "Annex":
                continue
            continue
        if re.match(r"^[A-Z]?\.?[\dIVX][\w.]*$", tok) or kind == "Annex":
            if kind == "Table":
                out.append(f"Table {tok}")
            elif kind == "Fig.":
                out.append(f"Fig. {tok}")
            elif kind == "Annex":
                out.append(f"Annex {raw}")
            else:
                out.append(tok)
    return out


def _numkey(s: str):
    parts = re.split(r"[.\s]", s)
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in parts if p]  # 509.10 after 509.9


def _order(n: dict):
    kind_rank = {"code": 0, "clause": 1, "annex": 1, "table": 2, "figure": 3, "formula": 4, "symbol": 5, "module": 6}
    return (n.get("code") or "~", kind_rank.get(n["kind"], 9), _numkey(str(n.get("number") or n["id"])))


def _load(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def _prefix_of(nid: str) -> str:
    return nid.split(":", 1)[0]


# ---------------------------------------------------------------------- assembly
def build() -> KnowledgeGraph:
    g = KnowledgeGraph()
    cur = _load("curated.json")
    g.meta = {"about": cur["about"], "verification_levels": cur["verification_levels"],
              "layers": ["data/extracted/*.json", "data/curated.json", "data/usage.json", "scd.core.references.REFS"]}

    for c in cur["codes"]:
        g.add(c)
    for m in cur["modules"]:
        g.add(m)

    # 1. extracted skeletons
    extracted = {k: _load(f"extracted/{k}.json") for k in ("irc22", "irc112", "irc24", "sp120", "sp143")
                 if (DATA / "extracted" / f"{k}.json").exists()}
    for key, data in extracted.items():
        verified = "text"
        for n in data["nodes"]:
            nn = {k: v for k, v in n.items() if k not in ("cites",)}
            nn.setdefault("verified", verified)
            nn["source"] = f"{data['code']} p.{n['page']}" if n.get("page") else f"{data['code']} (PDF p.{n['pdf_page']})"
            g.add(nn)

    # 2. IRC:22 nodes derived from the IRC:SP:120 margin numbers
    for n in extracted["sp120"]["nodes"]:
        num = n.get("irc22")
        if not num:
            continue
        num = re.sub(r"\.0$", "", num)
        nid = f"IRC22:{num}"
        if nid in g.nodes:                      # IRC:22 text extracted: SP:120 only explains it
            g.link(n["id"], nid, "explains")
            continue
        g.add({"id": nid, "code": "IRC:22-2015", "kind": "clause", "number": num if not num.startswith("I") else f"Annex {num}",
               "title": n["title"], "verified": "via IRC:SP:120",
               "source": f"Number and title as quoted in IRC:SP:120 {n['number']}, p.{n.get('page')}"})
        g.link(n["id"], nid, "explains")
    if "IRC22:Annex I" not in g.nodes:
        g.add({"id": "IRC22:Annex I", "code": "IRC:22-2015", "kind": "annex", "number": "Annex I", "title": "Moment of resistance",
               "verified": "via IRC:SP:120", "source": "IRC:SP:120 Appendix I"})
    g.nodes["IRC22:Annex I"]["title"] = g.nodes["IRC22:Annex I"].get("title") or "Moment of Resistances"

    # 3. curated nodes (may create IRC:22 / IRC:112 / IRC:6 / IS nodes)
    for n in cur["nodes"]:
        n = dict(n)
        pre = _prefix_of(n["id"])
        n.setdefault("code", CODE_OF.get(pre))
        if n["id"] not in g.nodes:
            n.setdefault("kind", "clause")
            n.setdefault("number", n["id"].split(":", 1)[1])
            n.setdefault("title", "")
        formulas = n.pop("formulas", [])
        modules = n.pop("modules", [])
        same = n.pop("same_as", None)
        n.pop("parent", None) if n.get("parent") is None else None
        g.add(n)
        if same:
            g.link(n["id"], same, "same_as")
        for f in formulas:
            fid = f["id"]
            g.add({"kind": "formula", "code": g.nodes[n["id"]].get("code"), "number": f.get("name") or fid[2:], "title": f.get("name", ""),
                   **f, "id": fid, "clause": n["id"]})
            g.link(n["id"], fid, "gives")
            for s in f["symbols"]:
                g.link(fid, f"sym:{s}", "uses_symbol")
        for m in modules:
            g.link(n["id"], f"mod:{m}", "used_by", via="curated")

    # symbols: curated descriptions, completed from scd.core.symbols where a formula uses a symbol not listed
    from scd.core.symbols import DESC
    for s in cur["symbols"]:
        g.add({"kind": "symbol", **s})
    for e in list(g.edges):
        if e["type"] == "uses_symbol" and e["target"] not in g.nodes:
            sym = e["target"][4:]
            g.add({"id": e["target"], "kind": "symbol", "symbol": sym, "description": DESC.get(sym, "")})

    # 4. parents
    for n in list(g.nodes.values()):
        if n["kind"] not in ("clause", "table", "figure", "annex"):
            continue
        par = n.get("parent")
        if not par:
            par = _parent_guess(g, n)
        if par and par in g.nodes and par != n["id"]:
            n["parent"] = par
            g.link(n["id"], par, "part_of")
        else:
            code_node = f"code:{_prefix_of(n['id'])}"
            if code_node in g.nodes:
                g.link(n["id"], code_node, "part_of")

    # 5. references found in the clause text (extracted layer); stubs only for codes not extracted
    extracted_prefixes = {data["nodes"][0]["id"].split(":")[0] for data in extracted.values() if data["nodes"]}
    for key, data in extracted.items():
        for n in data["nodes"]:
            for r in n.get("cites", []):
                code = r["code"]
                if code not in PREFIX:
                    continue
                item = {"clause": r["number"], "table": f"Table {r['number']}", "figure": f"Fig. {r['number']}",
                        "annex": f"Annex {r['number']}"}[r["kind"]]
                tgt = g._find(PREFIX[code], item)
                if tgt is None and PREFIX[code] not in extracted_prefixes and r["kind"] in ("table", "figure"):
                    tgt = f"{PREFIX[code]}:{item}"
                    g.add({"id": tgt, "code": code, "kind": r["kind"], "number": item, "title": "", "stub": True,
                           "verified": "unverified", "source": f"Cited in {n['id']}"})
                    g.link(tgt, f"code:{PREFIX[code]}", "part_of")
                if tgt and tgt != n["id"] and tgt not in g.ancestors(n["id"]):
                    g.link(n["id"], tgt, "cites")

    # 6. curated edges
    for e in cur["edges"]:
        for end in (e["source"], e["target"]):
            if end not in g.nodes:
                pre = _prefix_of(end)
                g.add({"id": end, "code": CODE_OF.get(pre), "kind": "clause", "number": end.split(":", 1)[1], "title": "",
                       "stub": True, "verified": "unverified" if pre in ("IRC6", "IS800") else "text",
                       "source": "Named in the curated layer"})
                par = _parent_guess(g, g.nodes[end])
                g.link(end, par or f"code:{pre}", "part_of")
        g.link(e["source"], e["target"], e["type"])

    # 6b. published amendments
    for a in cur.get("amendments", []):
        g.add({k: v for k, v in a.items() if k != "items"} | {"items": len(a["items"])})
        g.link(a["id"], f"code:{_prefix_of(a['items'][0]['target'])}", "part_of")
        for it in a["items"]:
            t = it["target"]
            if t not in g.nodes:
                pre = _prefix_of(t)
                g.add({"id": t, "code": CODE_OF.get(pre), "kind": "clause", "number": t.split(":", 1)[1], "title": "",
                       "stub": True, "verified": "text", "source": a["title"]})
                par = _parent_guess(g, g.nodes[t])
                g.link(t, par or f"code:{pre}", "part_of")
            g.link(a["id"], t, "amends", change=it["change"])
            g.nodes[t].setdefault("amended", []).append({"by": a["title"], "change": it["change"]})

    # 7. the app's clause register and the modules that cite each key
    from scd.core.references import REFS
    for key, ref in REFS.items():
        if ref.code not in PREFIX:
            continue
        _cite_nodes(g, ref.text, ref.title, f"App citation '{key}' ({ref.checked})")
        for nid in g.resolve(ref.text):
            n = g.nodes[nid]
            n["ref_keys"] = sorted(set(n.get("ref_keys", [])) | {key})
    usage = _load("usage.json")
    for mod, info in usage["modules"].items():
        for key in info["ref_keys"]:
            ref = REFS.get(key)
            if not ref or ref.code not in PREFIX:
                continue
            for nid in g.resolve(ref.text):
                g.link(nid, f"mod:{mod}", "used_by", via=f"app cites '{key}'")
                n = g.nodes[nid]
                n["modules"] = sorted(set(n.get("modules", [])) | {mod})
    # 8. basis of design (Annex A of the report) and input help: attach each item to the clauses it cites
    from scd.modules.checks.basis import BASIS
    from scd.modules.checks.help import HELP
    for i, b in enumerate(BASIS, start=1):
        for nid in _cite_nodes(g, b.clause, b.item, f"Basis of design: {b.topic}"):
            g.nodes[nid].setdefault("basis", []).append({"topic": b.topic, "item": b.item, "source": b.source})
    for key, text in HELP.items():
        for cit in find_citations(text):
            for nid in _cite_nodes(g, cit, "", f"Input help '{key}'"):
                hk = g.nodes[nid].setdefault("help_keys", [])
                if key not in hk:
                    hk.append(key)

    for e in g.edges:
        if e["type"] == "used_by":
            n = g.nodes[e["source"]]
            n["modules"] = sorted(set(n.get("modules", [])) | {e["target"][4:]})
    g._out = None
    return g


def _cite_nodes(g: KnowledgeGraph, text: str, title: str, source: str) -> list[str]:
    """Resolve a citation; items in codes outside the book bank (or not in the skeleton) become stub nodes."""
    out = []
    for label, nid in g.resolve_items(text):
        if nid is None:
            m = re.match(r"^(IS \d+:\d{4}|\S+)\s+(.*)$", label)
            code, item = m.group(1), m.group(2)
            pre = PREFIX[code]
            nid = f"{pre}:{item}"
            if nid not in g.nodes:
                kind = "table" if item.startswith("Table") else "figure" if item.startswith("Fig") else "clause"
                g.add({"id": nid, "code": code, "kind": kind, "number": item, "title": title, "stub": True,
                       "verified": "unverified", "source": source})
                par = _parent_guess(g, g.nodes[nid])
                g.link(nid, par or f"code:{pre}", "part_of")
        if nid not in out:
            out.append(nid)
    return out


_PROSE_RE = re.compile(
    r"(IRC\s*:\s*(?:SP\s*:\s*)?\d+(?:-\d{4})?|IS\s*\d+(?::\d{4})?)?\s*"
    r"((?:cl\.|Clause|Table|Tables|Fig\.|Annex(?:ure)?|Appendix)\s*[A-Z]?\.?[\dIVX]+(?:\.\d+)*[a-z]?(?:\([^)]*\))?)")


def find_citations(text: str) -> list[str]:
    """Citations inside prose, e.g. 'Kv (IRC:24 cl. 509.4.2.2)' -> ['IRC:24 cl. 509.4.2.2']; a clause with no code
    takes the code named last before it."""
    out, code = [], None
    for m in _PROSE_RE.finditer(text):
        if m.group(1):
            code = m.group(1)
        if code:
            out.append(f"{code} {m.group(2)}")
    return out


def _parent_guess(g: KnowledgeGraph, n: dict) -> str | None:
    pre, _, num = n["id"].partition(":")
    if n["kind"] != "clause" or "." not in num:
        return None
    up = num.rsplit(".", 1)[0]
    for cand in (f"{pre}:{up}", f"{pre}:{up}.0"):
        if cand in g.nodes:
            return cand
    if pre == "IRC22" and re.match(r"^I{1,3}$", up):
        return f"IRC22:Annex {up}" if f"IRC22:Annex {up}" in g.nodes else None
    return g._climb(f"{pre}:{up}")


@lru_cache(maxsize=1)
def get_graph() -> KnowledgeGraph:
    return build()
