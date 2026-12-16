"""IRC code side window: clause links in the app text, clause look-up, and the code PDFs on the user's PC.

The code PDFs are never bundled with the app (they are the user's licensed copies). The app reads them from a
"codes folder": by default the "Steel Bridge Book Bank" folder found next to the app, or the folder the user picks.
A new revision or amendment is taken up by dropping its PDF in that folder: the newest file whose name matches the
code wins. Page numbers come from the knowledge graph, so re-run tools/knowledge/extract.py after a new revision.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Iterable

from .graph import CODE_OF, DATA, PREFIX, _norm_code, get_graph

BOOK_BANK = "Steel Bridge Book Bank"

# File-name patterns for a code PDF, used when the exact file of the extraction is not there.
NAME_PATTERNS = {
    "IRC22": r"\bIRC[\s:._-]*22\b", "IRC24": r"\bIRC[\s:._-]*24\b", "IRC112": r"\bIRC[\s:._-]*112\b",
    "IRC6": r"\bIRC[\s:._-]*6\b", "SP120": r"\bSP[\s:._-]*120\b", "SP143": r"\bSP[\s:._-]*143\b",
    "IS800": r"\bIS[\s:._-]*800\b", "IS2062": r"\bIS[\s:._-]*2062\b",
}

_CODE = r"IRC\s?:\s?(?:SP\s?:\s?)?\d+(?:-\d{4})?|IS\s?:?\s?\d{3,4}(?::\d{4})?|EN\s?\d{4}(?:-\d+)*|BS\s?\d+|AASHTO"
_KIND = r"cl\.|clause|Annex(?:ure)?|Appendix|Table|Fig\.|section"
_NUM = r"(?:[A-Z]{0,3}\.?[\dIVX]+(?:\.\d+)*[a-z]?(?:\(\w{1,4}\))?|[A-Z](?![\w.]))"
_TOKEN = re.compile(rf"(?P<code>{_CODE})(?:\s+(?P<k1>{_KIND}))?\s*(?P<n1>{_NUM})?|(?P<k2>{_KIND})\s*(?P<n2>{_NUM})")


def _sources() -> dict[str, str]:
    """Id prefix -> file name of the PDF the knowledge graph was extracted from."""
    out = {}
    for f in (DATA / "extracted").glob("*.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if d.get("code") in PREFIX and d.get("source"):
            out[PREFIX[d["code"]]] = Path(d["source"]).name
    return out


def short(code: str) -> str:
    return re.sub(r"-\d{4}$", "", code)


def _cite(code: str, kind: str | None, num: str) -> str:
    kind = kind or ("" if re.match(r"^[A-Z]\.|^[IVX]+\.", num) and not code.startswith("IRC:22") else "cl.")
    if kind.lower() in ("clause", "section"):
        kind = "cl."
    return f"{code} {kind} {num}".replace("  ", " ")


def linkify(text_html: str, code: str | None = None) -> str:
    """Wrap each resolvable citation in escaped prose with <a class="cl" data-cite="...">. A bare 'cl. 606.9' takes
    the code named last before it. Citations that do not resolve stay plain text."""
    g = get_graph()
    out, pos, cur = [], 0, code
    for m in _TOKEN.finditer(text_html):
        if m.group("code"):
            c = _norm_code(re.sub(r"[-:]\d{4}$", "", re.sub(r"\s", "", m.group("code"))))
            if c not in PREFIX:
                cur = None
                continue
            cur = c
            if not m.group("n1"):
                continue
            cite = _cite(c, m.group("k1"), m.group("n1"))
            start = m.start()
        else:
            if cur is None:
                continue
            cite = _cite(cur, m.group("k2"), m.group("n2"))
            start = m.start()
        if not g.resolve(cite):
            continue
        out.append(text_html[pos:start])
        out.append(f'<a class="cl" data-cite="{html.escape(cite, quote=True)}">{text_html[start:m.end()]}</a>')
        pos = m.end()
    out.append(text_html[pos:])
    return "".join(out)


def chips(clause: str) -> list[dict]:
    """One clickable chip per provision of a record's clause line: {label, cite, id}."""
    g, out, seen = get_graph(), [], set()
    for label, nid in g.resolve_items(clause):
        if not nid or nid in seen:
            continue
        seen.add(nid)
        code, kind, num = _parts(g.nodes[nid], nid, label)
        out.append({"id": nid, "cite": f"{code} {kind}{num}", "label": f"{short(code)} {kind}{num}"})
    return out


def _parts(n: dict, nid: str, label: str = "") -> tuple[str, str, str]:
    code, num = n.get("code") or label.split(" ")[0], n.get("number") or nid.split(":", 1)[1]
    kind = "" if num.startswith(("Table", "Fig.", "Annex")) or n.get("kind") in ("table", "figure", "annex") else "cl. "
    if (n.get("kind") == "annex" or re.match(r"^[IVX]+\.\d", num)) and not num.startswith("Annex"):
        kind = "Annex "
    return code, kind, num


def clause_info(citation: str) -> dict:
    """What the side window shows for a citation: one entry per provision, with its PDF page."""
    g, items = get_graph(), []
    for nid in g.resolve(citation):
        n = g.nodes[nid]
        pre = nid.split(":", 1)[0]
        amended = n.get("amended") or []
        explained = [g.nodes[e["source"]] for e in g.in_edges(nid, "explains") if e["source"] in g.nodes]
        code, kind, num = _parts(n, nid)
        items.append({
            "label": f"{code} {kind}{num}", "id": nid, "prefix": pre, "code": n.get("code") or CODE_OF.get(pre, pre), "number": n.get("number", ""),
            "title": n.get("title", ""), "kind": n.get("kind", ""), "summary": n.get("summary", ""),
            "excerpt": n.get("excerpt", ""), "pdf_page": _int(n.get("pdf_page")), "page": str(n.get("page") or ""),
            "verified": n.get("verified", ""), "amended": amended if isinstance(amended, list) else [],
            "commentary": [{"id": x["id"], "cite": f"{x.get('code', '')} {x.get('number', '')}", "title": x.get("title", "")}
                           for x in explained[:3]],
        })
    return {"citation": citation, "items": items}


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def default_dir(starts: Iterable[Path]) -> Path | None:
    """The first 'Steel Bridge Book Bank' folder next to any parent of the given paths."""
    for s in starts:
        for p in [Path(s)] + list(Path(s).parents):
            cand = p / BOOK_BANK
            if cand.is_dir():
                return cand
    return None


def _year(name: str) -> int:
    ys = [int(y) for y in re.findall(r"(?<!\d)(19\d\d|20\d\d)(?!\d)", name)]
    return max(ys) if ys else 0


def find_pdf(prefix: str, folder: Path | None) -> Path | None:
    """The PDF of a code in the codes folder: the newest file whose name matches the code (the year in the name
    decides); the file the graph was extracted from wins a tie."""
    if not folder or not Path(folder).is_dir():
        return None
    folder = Path(folder)
    pdfs = [p for p in list(folder.glob("*.pdf")) + list(folder.glob("*/*.pdf")) if p.is_file()]
    exact = _sources().get(prefix)
    pat = NAME_PATTERNS.get(prefix)
    hits = [p for p in pdfs if (exact and p.name == exact) or (pat and re.search(pat, p.stem, re.I)
                                                              and not re.search(r"amm?end|errat|corrig", p.stem, re.I))]
    if prefix.startswith("IRC") and pat:   # 'IRC SP 120' must not count as IRC:120-style matches of IRC codes
        hits = [p for p in hits if not re.search(r"\bSP[\s:._-]*\d", p.stem, re.I) or p.name == exact]
    if not hits:
        return None
    return max(hits, key=lambda p: (_year(p.name), p.name == exact))
