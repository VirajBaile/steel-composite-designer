"""Trace which clause-register keys (scd.core.references.REFS) each app module cites.

Runs the PP83-PP84 example through Modules 2 and 4-15 and reads the clause of every calculation record; adds the keys
that Modules 1 and 3 and the module headers cite in their source. Writes scd/knowledge/data/usage.json, which the
knowledge graph uses for its module -> clause links. Re-run after adding or changing checks:

    python tools/knowledge/trace_usage.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scd.core.references import REFS, SEP  # noqa: E402
from scd.modules.checks import MODULES  # noqa: E402
from scd.modules.checks.runner import run_checks  # noqa: E402
from scd.modules.section_properties.runner import run_section_calcs  # noqa: E402
from scd.project.io import load  # noqa: E402

TEXT2KEY = {r.text.strip(): k for k, r in REFS.items()}
STATIC = {"design_data": "scd/modules/design_data", "forces": "scd/modules/forces",
          "section_properties": "scd/modules/section_properties"}


def keys_of(clause: str) -> set[str]:
    return {TEXT2KEY[p.strip()] for p in (clause or "").split(SEP) if p.strip() in TEXT2KEY}


def records(obj) -> list:
    out = []
    for a in dir(obj):
        if a.startswith("_"):
            continue
        v = getattr(obj, a, None)
        if isinstance(v, list):
            out += [x for x in v if hasattr(x, "clause") and hasattr(x, "key")]
    return out


def main() -> None:
    p = load(ROOT / "scd" / "examples" / "pp83_84a.sbd")
    use: dict[str, dict] = {}

    def add(mod, rec_key, title, keys):
        m = use.setdefault(mod, {"ref_keys": set(), "records": {}})
        m["ref_keys"] |= keys
        if rec_key and keys:
            r = m["records"].setdefault(rec_key, {"title": title, "ref_keys": set()})
            r["ref_keys"] |= keys

    for k, g in p.sections.items():
        rep = run_section_calcs(k, g, p.deck, p.m_short, p.m_long)
        for x in records(rep):
            add("section_properties", x.key, x.title, keys_of(x.clause))
    res = run_checks(p)
    for mk, by in res.results.items():
        for recs in by.values():
            for x in recs:
                add(mk, x.key, x.title, keys_of(x.clause))
    for m in MODULES:  # module headers
        add(m.key, None, None, set().union(*(keys_of(c) for c in m.codes)))
    for mod, folder in STATIC.items():  # keys cited in source (Modules 1 to 3)
        for f in (ROOT / folder).glob("*.py"):
            keys = set(re.findall(r"cite\(\s*\"([a-z_0-9]+)\"", f.read_text(encoding="utf-8")))
            keys |= {k for k in re.findall(r"\"([a-z_0-9]+)\"", f.read_text(encoding="utf-8")) if k in REFS and
                     re.search(rf"cite\([^)]*\"{k}\"", f.read_text(encoding="utf-8"))}
            add(mod, None, None, keys & set(REFS))
    out = {"generated_by": "tools/knowledge/trace_usage.py", "example": "scd/examples/pp83_84a.sbd",
           "modules": {m: {"ref_keys": sorted(v["ref_keys"]),
                           "records": {k: {"title": r["title"], "ref_keys": sorted(r["ref_keys"])}
                                       for k, r in sorted(v["records"].items())}}
                       for m, v in use.items()}}
    dest = ROOT / "scd" / "knowledge" / "data" / "usage.json"
    dest.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    for m, v in out["modules"].items():
        print(f"{m:20s} {len(v['ref_keys']):3d} keys {len(v['records']):4d} records")


if __name__ == "__main__":
    main()
