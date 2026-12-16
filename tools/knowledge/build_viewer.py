"""Write the knowledge graph as JSON and as a self-contained HTML viewer (no internet needed).

    python tools/knowledge/build_viewer.py            -> docs/knowledge/irc-knowledge-graph.{json,html}
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scd.knowledge.graph import build  # noqa: E402


def main(out_dir: str | None = None) -> Path:
    out = Path(out_dir) if out_dir else ROOT / "docs" / "knowledge"
    out.mkdir(parents=True, exist_ok=True)
    g = build()
    errs = g.validate()
    if errs:
        raise SystemExit("graph has errors:\n" + "\n".join(errs))
    data = g.to_dict()
    (out / "irc-knowledge-graph.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    html = (ROOT / "scd" / "knowledge" / "viewer.html").read_text(encoding="utf-8")
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    (out / "irc-knowledge-graph.html").write_text(html.replace("/*__GRAPH__*/null", blob), encoding="utf-8")
    print(g.stats())
    return out


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
