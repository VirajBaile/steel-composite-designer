# IRC code knowledge graph

A machine-readable map of the codes the app designs to, built into the `scd` package (`scd/knowledge/`).
It links every clause, table, figure and formula of IRC:22-2015, IRC:SP:120-2018, IRC:24-2010, IRC:SP:143-2024 and
IRC:112-2020 (plus the IRC:6, IS 2062 and IS 800 clauses the app cites) to each other and to the app module that
applies it, and records the published amendments (IRC:22 Amendment No. 1/2017, IRC:24 Amendment No. 1/2017) against
the clauses they change.

Open `irc-knowledge-graph.html` in any browser to explore it (no internet needed), or load
`irc-knowledge-graph.json` / use the Python API.

```python
from scd.knowledge import get_graph
g = get_graph()
g.for_module("uls_shear")                    # clauses behind Module 5, in code order
g.resolve("IRC:22-2015 cl. 603.1.3(4), Fig. 4b")  # -> ['IRC22:603.1.3', 'IRC22:Fig. 4b']
g.formulas("IRC24:509.4.2.2")                # Kv, τcr,e, λw, τb, Vcr, Vtf
g.trace("SP143:7")                           # -> ['SP143:7', 'IRC24:509.4']  (SP:143 delegates shear to IRC:24)
g.for_ref_key("plastic_moment")              # nodes behind a key of scd.core.references.REFS
g.search("shear area")
```

## Nodes

| kind | id example | what it holds |
|---|---|---|
| `code` | `code:IRC24` | title, role, whether it is in the book bank |
| `clause` / `annex` | `IRC24:509.4.1.1`, `IRC22:I.1.1`, `SP120:Annex 2` | number, title, page and PDF page, opening excerpt, `parent` |
| `table` / `figure` | `IRC24:Table 2`, `IRC22:Fig. 4b` | number, title, page |
| `formula` | `f:Vp` | `expr`, `symbols`, `conditions`, the `clause` that gives it |
| `symbol` | `sym:Av` | symbol and description (IRC notation) |
| `module` | `mod:uls_flexure` | app module key, number (1-15), Python package, `focus` (today's targets) |
| `amendment` | `amd:IRC22-1-2017` | source (Indian Highways issue); `amends` edges carry each change, and the changed node lists it under `amended` |

Curated clauses also carry `summary`, `values` (code constants such as γm0 = 1.10 or the Table 2 limits),
`rules` (if/then), `todo`, and, from the app itself, `ref_keys` (keys of `scd.core.references.REFS`),
`basis` (items of the Basis of design annex) and `help_keys` (inputs whose help text cites the clause).

Every node says how far it can be trusted in `verified`:

* `text` – checked against the code text (IRC:22-2015 and IRC:112-2020 from the book bank on Viraj's PC, the rest
  also in the project's shared copy; the IRC:22 amendment is a scan, read page by page);
* `via IRC:SP:120` – used only if the graph is rebuilt without the IRC:22 PDF: the clause is then known from the
  number and title IRC:SP:120 quotes;
* `unverified` – the code is not in the book bank (IRC:6, IS 800). `stub: true` marks a clause that is cited somewhere
  but has no content yet.

## Edges

`part_of`, `cites` (found in the clause text), `explains` (SP:120 → IRC:22), `delegates_to` ("Refer Clause 509.4 of
IRC:24"), `calls_up` (code → code), `uses`, `requires`, `same_as`, `steel_stage_equivalent`, `related`, `amends`, `gives`
(clause → formula), `uses_symbol` (formula → symbol), `used_by` (clause → app module; `via` says whether it came from
the curated layer or from a citation the app prints).

## Layers and how to update them

| file | made by | when to re-make |
|---|---|---|
| `scd/knowledge/data/extracted/*.json` | `python tools/knowledge/extract.py "<Steel Bridge Book Bank>" [more folders]` (needs poppler `pdftotext`; IRC:22 and IRC:112 are only on Viraj's PC) | a new edition of a code |
| `scd/knowledge/data/curated.json` | by hand | to add summaries, formulas, values, module links or amendments |
| `scd/knowledge/data/usage.json` | `python tools/knowledge/trace_usage.py` | after adding or changing checks |
| `docs/knowledge/irc-knowledge-graph.{json,html}` | `python tools/knowledge/build_viewer.py` | after any of the above |

`tests/knowledge/test_graph.py` checks that every clause the app cites resolves to a node, that every module has
clauses, and that the focus modules (Design Data, Section Properties, Forces, ULS Flexure, ULS Shear) are curated.
