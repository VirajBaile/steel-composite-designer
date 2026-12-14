"""Runs Module 1 for one design section."""
from __future__ import annotations

from dataclasses import dataclass, field

from scd.core.records import CalcRecord, Verdict
from scd.materials.is2062 import epsilon, fy as fy_of

from .classification import SectionClass, classify_section
from .effective_web import effective_web_hole
from .geometry import Deck, IGirder
from .properties import SectionProps
from .stages import composite_props, steel_props


@dataclass
class StageProps:
    name: str
    props: SectionProps


@dataclass
class SectionReport:
    label: str
    girder: IGirder
    deck: Deck
    cls_original: SectionClass
    cls: SectionClass
    hole: tuple[float, float] | None
    original: list[StageProps]
    revised: list[StageProps]
    records: list[CalcRecord] = field(default_factory=list)


def _stages(g: IGirder, deck: Deck, m_short: float, m_long: float, hole) -> list[StageProps]:
    return [
        StageProps("Steel only", steel_props(g, hole)),
        StageProps(f"Composite m={m_short:g}", composite_props(g, deck, m_short, hole)),
        StageProps(f"Composite m={m_long:g}", composite_props(g, deck, m_long, hole)),
    ]


def run_section_calcs(label: str, g: IGirder, deck: Deck, m_short: float, m_long: float) -> SectionReport:
    original = _stages(g, deck, m_short, m_long, None)
    cls0, records = classify_section(g, composite=False)
    _, comp_recs = classify_section(g, composite=True)
    tf_comp = comp_recs[0]
    tf_comp.key = "class_top_flange_composite"
    tf_comp.title = "Top flange outstand, composite stage"
    records.append(tf_comp)

    ytop = original[0].props.ytop_girder
    hole = effective_web_hole(g, ytop)
    cls = cls0
    if hole is not None:
        s, L = hole
        fy_w = fy_of(g.grade, g.web_t)
        eps = epsilon(fy_w)
        limit = 126 * eps * g.web_t
        dc = ytop - L - g.t_top
        records.append(CalcRecord(
            key="effective_web", title="Effective web of slender section",
            clause="IRC:22-2015 Fig. 4b; method per IRC:SP:120-2018",
            formula="excess = d - 126e tw; dc = yt - excess - tf; strip from 0.4 dc below top of web",
            values={"d": (g.web_d, "mm"), "126e tw": (limit, "mm"), "yt": (ytop, "mm"),
                    "tf": (g.t_top, "mm"), "dc": (dc, "mm"), "0.4 dc": (s, "mm")},
            result=L, unit="mm", verdict=Verdict.INFO,
            note=f"Ineffective web {L:.1f} mm long, from {s:.1f} to {s + L:.1f} mm below top of web."))
        records.append(CalcRecord(
            key="class_web_revised", title="Web with effective depth",
            clause="IRC:24-2010 Table 2", formula="d_eff/tw = 126e",
            values={"d_eff": (limit, "mm"), "tw": (g.web_t, "mm")},
            result=limit / g.web_t, unit="", limit=126 * eps, verdict=Verdict.OK,
            note="Semi-Compact with the ineffective strip removed."))
        cls_tf = next(r for r in records if r.key == "class_top_flange")
        tf_class = SectionClass.SLENDER if cls_tf.verdict is Verdict.NOT_OK else None
        cls = max(SectionClass.SEMI_COMPACT, tf_class or SectionClass.SEMI_COMPACT)
    revised = _stages(g, deck, m_short, m_long, hole) if hole else original
    return SectionReport(label=label, girder=g, deck=deck, cls_original=cls0, cls=cls,
                         hole=hole, original=original, revised=revised, records=records)
