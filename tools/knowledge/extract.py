"""Extract the clause skeleton of the IRC codes in the book bank into JSON.

Run from the repository root with the book bank folder as the argument:

    python tools/knowledge/extract.py "<path to Steel Bridge Book Bank>" ["<another folder>" ...]

Needs `pdftotext` (poppler) on PATH. Writes scd/knowledge/data/extracted/*.json: one node per clause heading, table,
figure and annex, with the PDF page, the printed page, a short opening excerpt and the clause references found in its
text. These files are committed, so the app never needs the PDFs or poppler. Curated content (formulas, symbols,
module links) lives in scd/knowledge/data/curated/ and is merged on top by scd/knowledge/graph.py.

IRC:22-2015 itself is not in the book bank (only its scanned amendments), so its skeleton is derived from
IRC:SP:120-2018, which prints the IRC:22 clause number in the margin of every commentary heading.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "scd" / "knowledge" / "data" / "extracted"

SOURCES = {
    "irc22": ("IRC:22-2015", "22. IRC 22 - 2015 - STEEL COMPOSITE BRIDGES.pdf"),
    "irc112": ("IRC:112-2020", "112.0 IRC 112 - 2020 - CODE OF PRACTICE FOR CONCRETE BRIDGES.pdf"),
    "irc24": ("IRC:24-2010", "24. IRC 24 - 2010 - STEEL BRIDGES.pdf"),
    "sp120": ("IRC:SP:120-2018", "22.1 IRC SP 120 - 2018 - EXPLAINATORY HANDBOOK TO IRC 22.pdf"),
    "sp143": ("IRC:SP:143-2024", "IRC SP 143 2024.pdf"),
}

EXCERPT = 220


def pdf_pages(pdf: Path) -> list[str]:
    txt = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=False).stdout
    return txt.split("\f")


def printed_page(page: str) -> str | None:
    lines = [ln.strip() for ln in page.splitlines() if ln.strip()]
    for ln in reversed(lines[-4:]):
        if re.fullmatch(r"\(?[ivx]+\)?|\d{1,3}", ln):
            return ln.strip("()")
    for ln in lines[:3]:
        if re.fullmatch(r"\d{1,3}", ln):
            return ln
    return None


def clean(s: str) -> str:
    s = re.sub(r"[\x00-\x08\x0b-\x1f]", "", s)
    s = re.sub(r"\s+", " ", s).strip(" .:-–")
    return s


# ------------------------------------------------------------------ references found in clause text
REF_RE = re.compile(
    r"(?P<kind>Clauses?|Cl\.|Table|Annex(?:ure)?|Appendix|Fig\.?)\s*[-–]?\s*"
    r"(?P<num>[A-Z]?(?:\d+(?:\.\d+)*[a-z]?|[IV]+(?:\.\d+)*)\b)"
    r"(?:\s*(?:\([a-z0-9]+\))*)?"
    r"(?:\s*(?:of|in)\s*(?P<code>IRC\s*:\s*(?:SP\s*:\s*)?\d+|IS\s*:?\s*\d+))?",
)


def norm_code(code: str | None) -> str | None:
    if not code:
        return None
    c = re.sub(r"\s+", "", code).upper()
    return {"IRC:22": "IRC:22-2015", "IRC:24": "IRC:24-2010", "IRC:112": "IRC:112-2020", "IRC:6": "IRC:6-2017",
            "IRC:SP:120": "IRC:SP:120-2018", "IRC:SP:143": "IRC:SP:143-2024"}.get(c, c)


def find_refs(body: str, own_code: str) -> list[dict]:
    out: list[dict] = []
    seen = set()
    for m in REF_RE.finditer(body):
        kind = m["kind"].lower().rstrip(".s")
        kind = {"cl": "clause", "annexure": "annex", "appendix": "annex", "fig": "figure"}.get(kind, kind)
        num = m["num"]
        code = norm_code(m["code"])
        if code is None and kind == "clause":
            if re.fullmatch(r"5\d\d(\.\d+)*", num):
                code = "IRC:24-2010"
            elif re.fullmatch(r"6\d\d(\.\d+)*", num):
                code = "IRC:22-2015"
        code = code or own_code
        key = (kind, num, code)
        if key in seen:
            continue
        seen.add(key)
        out.append({"kind": kind, "number": num, "code": code})
    return out


# ------------------------------------------------------------------ per-code heading patterns
def headings_irc24(pages):
    pat = re.compile(r"^\s{0,10}(5\d\d(?:\.\d+)+)\.?\s{1,20}([A-Z(][^\n]{2,90})$")
    top = re.compile(r"^\s{0,50}(5\d\d)\s+([A-Z][A-Z ,\-]{4,60})\s*$")
    tab = re.compile(r"^\s*Table\s+([A-G]?\.?\d+[a-d]?)\s+([A-Z][^\n]{3,110})$")
    fig = re.compile(r"^\s*Fig\.?\s+([A-G]?\.?\d+[a-z]?)\s+([A-Z][^\n]{3,110})$")
    ann = re.compile(r"^\s*ANNEX\s*[-–]?\s*([A-G])\s*$")
    yield from _scan(pages, (pat, top), tab, fig, ann, skip_before=8)


def headings_irc22(pages):
    pat = re.compile(r"^\s{0,10}(6[01]\d(?:\.\d+)+)\.?\s{1,20}([A-Z(][^\n]{2,90})$")
    ann_cl = re.compile(r"^\s{0,10}(I{1,3}\.\d+(?:\.\d+)*)\s+([A-Z][^\n]{2,90})$")
    tab = re.compile(r"^\s*Table\s+([I]{0,3}\.?\d+)\s+([A-Z][^\n]{3,110})$")
    fig = re.compile(r"^\s*Fig\.?\s*([I]{0,3}\.?\d+[a-z]?)\s+([A-Z][^\n]{3,110})$")
    ann = re.compile(r"^\s*ANNEXURE\s*[-–]\s*(I{1,3})\s*$")
    yield from _scan(pages, (pat, ann_cl), tab, fig, ann, skip_before=7)


def headings_irc112(pages):
    pat = re.compile(r"^\s{0,10}(\d{1,2}\.\d+(?:\.\d+)*)\.?\s{1,14}([A-Z(][^\n]{2,90})$")
    ann_cl = re.compile(r"^\s{0,10}(A\d{1,2}\.\d+(?:\.\d+)*)\s+([A-Z][^\n]{2,90})$")
    tab = re.compile(r"^\s*(?:Table|TABLE)\s+(\d{1,2}\.\d+[A-Za-z]?)\s+([A-Z][^\n]{3,110})$")
    fig = re.compile(r"^\s*Fig\.?\s*(\d{1,2}\.\d+[a-z]?|A\d-?\.?\d+)\s+([A-Z][^\n]{3,110})$")
    ann = re.compile(r"^\s*ANNEXURE\s+(A-\d{1,2})\s*$")
    yield from _scan(pages, (pat, ann_cl), tab, fig, ann, skip_before=12)


def headings_sp120(pages):
    pat = re.compile(r"^\s{0,10}(C\.(?:\d+|[IV]+)(?:\.\d+)*)\s+(.*?)\s{2,}(?:Cl\.\s*)?((?:6\d\d|[IV]+)(?:\.\d+)*)\s*&?\s*$")
    pat2 = re.compile(r"^\s{0,10}(C\.(?:\d+|[IV]+)(?:\.\d+)*)\s+([A-Z][^\n]{2,90})$")
    tab = re.compile(r"^\s*Table\s+(\d+\.\d+):?\s+([A-Z][^\n]{3,110})$")
    fig = re.compile(r"^\s*Fig\.?\s+([lI1]+\.\d+|\d+(?:\.\d+)?[a-z]?)\s+([A-Z][^\n]{3,110})$")
    ann = re.compile(r"^\s*(APPENDIX|ANNEXURE)\s*[-–]\s*([IV1-4]+)\s*,?\s*$")
    yield from _scan(pages, (pat, pat2), tab, fig, ann, skip_before=13)


def headings_sp143(pages):
    pat = re.compile(r"^\s{0,10}(\d{1,2}(?:\.\d+)+)\.?\s{1,8}([A-Z][^\n]{2,90})$")
    top = re.compile(r"^\s{0,60}(\d{1,2})\s*[.,]\s*([A-Z][A-Z ,\-&!™@]{4,200})\s*$")
    tab = re.compile(r"^\s*Table\s+(\d+\.\d+)\s+([A-Z][^\n]{3,110})$")
    fig = re.compile(r"^\s*Fig\.?\s+(\d+\.\d+(?:\([a-z]\))?)\s+([A-Z][^\n]{3,110})$")
    yield from _scan(pages, (pat, top), tab, fig, None, skip_before=9)


def _scan(pages, pats, tab, fig, ann, skip_before):
    if not isinstance(pats, tuple):
        pats = (pats,)
    for pno, page in enumerate(pages, start=1):
        if pno < skip_before:
            continue
        pp = printed_page(page)
        for ln in page.splitlines():
            for pat in pats:
                m = pat.match(ln)
                if m:
                    yield ("clause", m.groups(), pno, pp, ln)
                    break
            else:
                m = tab.match(ln)
                if m:
                    yield ("table", m.groups(), pno, pp, ln)
                    continue
                m = fig.match(ln)
                if m:
                    yield ("figure", m.groups(), pno, pp, ln)
                    continue
                if ann:
                    m = ann.match(ln)
                    if m:
                        yield ("annex", m.groups(), pno, pp, ln)
                        continue
            yield ("text", None, pno, pp, ln)


def depth(num: str) -> int:
    return num.count(".")


def parent_of(num: str) -> str | None:
    return num.rsplit(".", 1)[0] if "." in num else None


def build(stream, code: str, prefix: str, clause_ok=lambda n, t: True, title_fix=lambda t: t):
    nodes: dict[str, dict] = {}
    order: list[str] = []
    cur = None
    body: list[str] = []
    cur_annex = None

    def flush():
        if cur is None:
            return
        text = clean(" ".join(body))
        n = nodes[cur]
        n["excerpt"] = (text[:EXCERPT] + "…") if len(text) > EXCERPT else text
        n["cites"] = [r for r in find_refs(" ".join(body), code)
                      if not (r["code"] == code and r["kind"] == "clause" and r["number"] == n.get("number"))]

    for kind, groups, pno, pp, ln in stream:
        if kind == "text":
            body.append(ln)
            continue
        if kind == "annex":
            letter = groups[-1]
            cur_annex = letter
            nid = f"{prefix}:Annex {letter}"
            if nid not in nodes:
                flush()
                nodes[nid] = {"id": nid, "code": code, "kind": "annex", "number": f"Annex {letter}", "title": "",
                              "pdf_page": pno, "page": pp}
                order.append(nid)
                cur, body = nid, []
            continue
        num, title = groups[0], clean(groups[1])
        extra = groups[2] if len(groups) > 2 else None
        if kind == "clause":
            if not clause_ok(num, title):
                body.append(ln)
                continue
            nid = f"{prefix}:{num}"
            if nid in nodes:  # contents page or repeated heading: keep the first body heading after contents
                if nodes[nid].get("_from_toc"):
                    nodes[nid].update(pdf_page=pno, page=pp, _from_toc=False)
                    flush()
                    cur, body = nid, []
                else:
                    body.append(ln)
                continue
            flush()
            title = title_fix(title)
            untitled = False
            m_dash = re.match(r"^(.{3,70}?)\s+[-–]\s*\S", title)
            if m_dash:
                title = m_dash.group(1)
            elif len(title) > 55 or title[:1].islower() or re.match(r"^(The|This|When|Where|In|For|If|Any|All|A|An|Provisions|Beams)\b", title) and len(title.split()) > 5:
                untitled = True
            node = {"id": nid, "code": code, "kind": "clause", "number": num, "title": title,
                    "pdf_page": pno, "page": pp}
            if untitled:
                node["untitled"] = True  # sub-clause with no heading: title is its opening words
            if extra:
                node["irc22"] = extra
            par = parent_of(num)
            for cand in (par, f"{par}.0") if par else ():
                if f"{prefix}:{cand}" in nodes and cand != num:
                    node["parent"] = f"{prefix}:{cand}"
                    break
            nodes[nid] = node
            order.append(nid)
            cur, body = nid, []
        else:
            num = num.replace("l", "I") if kind == "figure" and num.startswith("l") else num
            label = ("Table " if kind == "table" else "Fig. ") + num
            nid = f"{prefix}:{label}"
            if nid in nodes:
                body.append(ln)
                continue
            flush()
            nodes[nid] = {"id": nid, "code": code, "kind": kind, "number": label, "title": title,
                          "pdf_page": pno, "page": pp}
            if cur and nodes[cur]["kind"] in ("clause", "annex"):
                nodes[nid]["parent"] = cur
            order.append(nid)
            cur, body = nid, []
    flush()
    for n in nodes.values():
        n.pop("_from_toc", None)
    return [nodes[i] for i in order]


def main(*banks: str) -> None:
    def find(name: str) -> Path | None:
        for b in banks:
            if (Path(b) / name).exists():
                return Path(b) / name
        return None

    class _Bank:
        def __truediv__(self, name):
            return find(name)
    bank_p = _Bank()
    OUT.mkdir(parents=True, exist_ok=True)

    # IRC:22-2015 (full text, on Viraj's PC). Without it the graph derives IRC:22 from IRC:SP:120.
    f = find(SOURCES["irc22"][1])
    if f:
        irc22 = build(headings_irc22(pdf_pages(f)), "IRC:22-2015", "IRC22",
                      clause_ok=lambda n, t: not re.search(r"\s{3,}\d+\s*$", t) and len(t) < 95)
        _synth_tops(irc22, "IRC22", "IRC:22-2015", IRC22_TOP)
        for n in irc22:
            if n["kind"] == "clause" and re.match(r"I{1,3}\.", n["number"]) and "parent" not in n:
                n["parent"] = "IRC22:Annex " + n["number"].split(".")[0]
        _dump("irc22", "IRC:22-2015", SOURCES["irc22"][1], irc22)
    f = find(SOURCES["irc112"][1])
    if f:
        irc112 = build(headings_irc112(pdf_pages(f)), "IRC:112-2020", "IRC112",
                       clause_ok=lambda n, t: (n.startswith("A") or int(n.split(".")[0]) <= 18) and not re.search(r"\s{3,}\d+\s*$", t) and len(t) < 95)
        _synth_tops(irc112, "IRC112", "IRC:112-2020", IRC112_TOP)
        for n in irc112:
            m = re.match(r"A(\d{1,2})\.", n["number"])
            if n["kind"] == "clause" and m and "parent" not in n:
                n["parent"] = f"IRC112:Annex A-{m.group(1)}"
        _dump("irc112", "IRC:112-2020", SOURCES["irc112"][1], irc112)

    # IRC:24 -- contents pages are 3-6; body headings start after
    pages = pdf_pages(bank_p / SOURCES["irc24"][1])  # contents on pages 3-7
    irc24 = build(headings_irc24(pages), "IRC:24-2010", "IRC24",
                  clause_ok=lambda n, t: not re.search(r"\s{3,}\d+\s*$", t) and len(t) < 95)
    _dump("irc24", "IRC:24-2010", SOURCES["irc24"][1], irc24)

    pages = pdf_pages(bank_p / SOURCES["sp120"][1])
    sp120 = build(headings_sp120(pages), "IRC:SP:120-2018", "SP120",
                  title_fix=lambda t: re.sub(r"\s{2,}.*$", "", t))
    for n in sp120:
        if n["kind"] == "clause" and "parent" not in n:
            m = re.match(r"C\.(I{1,3}|IV)\.", n["number"])
            if m:
                n["parent"] = f"SP120:Annex {m.group(1)}"
    _dump("sp120", "IRC:SP:120-2018", SOURCES["sp120"][1], sp120)

    pages = pdf_pages(bank_p / SOURCES["sp143"][1])
    sp143 = build(headings_sp143(pages), "IRC:SP:143-2024", "SP143",
                  clause_ok=lambda n, t: int(n.split(".")[0]) <= 14 and not re.search(r",\s*[A-Z]", t[:25]))
    have = {n["number"] for n in sp143}
    for num in [*SP143_TOP, "5.4"]:
        if num not in have:  # heading lost in the scan's OCR: place it at its first sub-clause
            first = next((i for i, n in enumerate(sp143) if n["kind"] == "clause" and n["number"].startswith(num + ".")), None)
            if first is None:
                continue
            node = {"id": f"SP143:{num}", "code": "IRC:SP:143-2024", "kind": "clause", "number": num,
                    "title": "Torsion, Distortion and Warping" if num == "5.4" else "", "pdf_page": sp143[first]["pdf_page"],
                    "page": sp143[first]["page"], "excerpt": "", "cites": []}
            if num == "5.4":
                node["parent"] = "SP143:5"
            sp143.insert(first, node)
            for n in sp143:
                if n["kind"] == "clause" and parent_of(n["number"]) == num:
                    n["parent"] = node["id"]
    tops = {n["number"]: n for n in sp143 if "." not in n["number"] and n["kind"] == "clause"}
    for num, title in SP143_TOP.items():
        if num in tops:
            tops[num]["title"] = title
    for n in sp143:
        if n["kind"] == "clause" and "." in n["number"] and "parent" not in n:
            top = n["number"].split(".")[0]
            if top in tops:
                n["parent"] = tops[top]["id"]
        if n["kind"] == "clause" and n["title"].isupper():
            n["title"] = n["title"].title()
    _dump("sp143", "IRC:SP:143-2024", SOURCES["sp143"][1], sp143)


def _synth_tops(nodes: list[dict], pre: str, code: str, tops: dict[str, str]) -> None:
    """Top-level sections whose heading the scan does not catch: insert them at their first sub-clause."""
    have = {n["number"]: n for n in nodes}
    for num, title in tops.items():
        if num in have:
            have[num]["title"] = title
            continue
        first = next((i for i, n in enumerate(nodes) if n["kind"] == "clause" and n["number"].startswith(num + ".")), None)
        if first is None:
            continue
        node = {"id": f"{pre}:{num}", "code": code, "kind": "clause", "number": num, "title": title,
                "pdf_page": nodes[first]["pdf_page"], "page": nodes[first]["page"], "excerpt": "", "cites": []}
        nodes.insert(first, node)
        have[num] = node
    for n in nodes:
        if n["kind"] == "clause" and "parent" not in n and "." in n["number"]:
            up = n["number"].rsplit(".", 1)[0]
            if up in have and have[up]["id"] != n["id"]:
                n["parent"] = have[up]["id"]


IRC22_TOP = {"600": "General", "601": "Limit State Method of Design", "602": "Material", "603": "Design for Ultimate Limit State",
             "604": "Design for Serviceability Limit State", "605": "Design for Fatigue Limit", "606": "Shear Connector",
             "607": "Composite Columns", "608": "Filler Beam Decks for Bridges", "609": "Precast Slab on Steel Beams",
             "610": "Construction & Erection", "611": "Testing Method", "612": "Fire Resistance", "613": "Maintenance"}
IRC112_TOP = {"2": "Introduction", "3": "Definitions and Notations", "4": "General", "5": "Basis of Design",
              "6": "Material Properties and their Design Values", "7": "Analysis",
              "8": "Ultimate Limit State of Linear Elements for Bending and Axial Forces",
              "9": "Ultimate Limit State of Two and Three Dimensional Elements", "10": "Ultimate Limit State of Shear, Punching Shear and Torsion",
              "11": "Ultimate Limit State of Induced Deformation", "12": "Serviceability Limit State", "13": "Prestressing Systems",
              "14": "Durability", "15": "Detailing: General Requirements", "16": "Detailing Requirements of Structural Members",
              "17": "Ductile Detailing for Seismic Resistance", "18": "Materials, Quality Control and Workmanship"}

SP143_TOP = {"1": "Introduction", "2": "Scope", "3": "Salient Features of Steel Concrete Composite Box Girder Superstructure",
             "4": "Dimensioning Guidelines", "5": "Methods of Analysis", "6": "Longitudinal Bending", "7": "Shear",
             "8": "Members Subjected to Combined Forces", "9": "Torsion, Distortion and Warping",
             "10": "Shear Connectors", "11": "Diaphragms", "12": "Cross Frames", "13": "Design of Stiffeners",
             "14": "References"}


def _dump(key, code, src, nodes):
    data = {"code": code, "source": f"Steel Bridge Book Bank/{src}", "generated_by": "tools/knowledge/extract.py",
            "nodes": nodes}
    (OUT / f"{key}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    kinds = {}
    for n in nodes:
        kinds[n["kind"]] = kinds.get(n["kind"], 0) + 1
    print(key, len(nodes), kinds)


if __name__ == "__main__":
    main(*(sys.argv[1:] or [str(ROOT.parent / "Steel Bridge Book Bank")]))
