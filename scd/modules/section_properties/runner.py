"""Runs Module 2 for one design section."""
from __future__ import annotations

from dataclasses import dataclass, field

from scd.core.records import CalcRecord, Verdict
from scd.core.references import cite
from scd.materials.is2062 import epsilon, fy as fy_of

from .classification import ClassTable, SectionClass, classification_table, classify_section
from .effective_web import WebRevision, effective_web_hole, web_revision
from .geometry import Deck, IGirder
from .properties import ComponentRow, SectionProps, component_rows
from .stages import composite_props, composite_rects, steel_props, steel_rects


@dataclass
class StageProps:
    name: str
    props: SectionProps
    components: list[ComponentRow] = field(default_factory=list)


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
    web_rev: WebRevision | None = None
    class_table: ClassTable | None = None


def _stages(g: IGirder, deck: Deck, m_short: float, m_long: float, hole) -> list[StageProps]:
    def stage(name, props, rects):
        return StageProps(name, props, component_rows(rects, props.yna))
    return [
        stage("Steel only", steel_props(g, hole), steel_rects(g, hole)),
        stage(f"Composite m={m_short:g}", composite_props(g, deck, m_short, hole), composite_rects(g, deck, m_short, hole)),
        stage(f"Composite m={m_long:g}", composite_props(g, deck, m_long, hole), composite_rects(g, deck, m_long, hole)),
    ]


def run_section_calcs(label: str, g: IGirder, deck: Deck, m_short: float, m_long: float,
                      method: str = "amd1", r1_mode: str = "axial", fcw_ratio: float = 1.0) -> SectionReport:
    """fcw_ratio: fcw/fyw of the Amendment 1 web (1.0 at yield, the default; below 1 with the "actual stresses" switch,
    taken from the governing location of the section so Results and the PDF match the checks)."""
    original = _stages(g, deck, m_short, m_long, None)
    cls0, records = classify_section(g, composite=False, r1_mode=r1_mode)
    _, comp_recs = classify_section(g, composite=True, r1_mode=r1_mode)
    tf_comp = comp_recs[0]
    tf_comp.key = "class_top_flange_composite"
    tf_comp.title = "Top flange outstand, composite stage"
    records.append(tf_comp)

    ytop = original[0].props.ytop_girder
    hole = effective_web_hole(g, ytop, method, r1_mode, fcw_ratio)
    cls = cls0
    if hole is not None:
        s, L = hole
        fy_w = fy_of(g.grade, g.web_t)
        eps = epsilon(fy_w)
        limit = 126 * eps * g.web_t
        w = web_revision(g, ytop, method, r1_mode, fcw_ratio)
        if method == "sp120":
            dc = ytop - L - g.t_top
            records.append(CalcRecord(
                key="effective_web", title="Effective web of slender section (IRC:SP:120 Annexure 2)",
                clause=cite("slender_web", "web_revision"),
                formula="excess = d - 126e tw; dc = yt - excess - tf; strip from 0.4 dc below top of web",
                values={"d": (g.web_d, "mm"), "126e tw": (limit, "mm"), "yt": (ytop, "mm"),
                        "tf": (g.t_top, "mm"), "dc": (dc, "mm"), "0.4 dc": (s, "mm")},
                result=L, unit="mm", verdict=Verdict.INFO,
                note=f"Ineffective web {L:.1f} mm long, from {s:.1f} to {s + L:.1f} mm below top of web."))
        else:
            records.append(CalcRecord(
                key="effective_web", title="Effective web of slender section (IRC:22 Amendment 1, Fig. 4b)",
                clause=cite("slender_web_amd1"),
                formula="dc(eff) = 120 e tw / [(1 + (fcw - ftw)/fyw)(1 + ftw/fcw)]; removed = dc - dc(eff); strip from 0.4 dc(eff) below top of web",
                values={"d": (g.web_d, "mm"), "tw": (g.web_t, "mm"), "e": (eps, ""), "yt": (ytop, "mm"), "tf": (g.t_top, "mm"),
                        "dc": (w.comp_web, "mm"), "ftw/fcw": (w.psi, ""), "dc(eff)": (w.dc, "mm"), "0.4 dc(eff)": (s, "mm")},
                result=L, unit="mm", verdict=Verdict.INFO,
                note=(f"Ineffective web {L:.1f} mm long, from {s:.1f} to {s + L:.1f} mm below top of web. fcw = fyw at the "
                      f"compression edge of the gross section, so ftw/fcw = {w.psi:.3f} is the ratio of the web depths in tension "
                      "and compression.")))
        records.append(CalcRecord(
            key="class_web_revised", title="Web with effective depth",
            clause=cite("slender_web", "classification"), formula="d_eff/tw ≤ 126e",
            values={"d_eff": (g.web_d - L, "mm"), "tw": (g.web_t, "mm")},
            result=(g.web_d - L) / g.web_t, unit="", limit=126 * eps, verdict=Verdict.OK,
            note="Semi-Compact with the ineffective strip removed."))
        cls_tf = next(r for r in records if r.key == "class_top_flange")
        tf_class = SectionClass.SLENDER if cls_tf.verdict is Verdict.WARN else None
        cls = max(SectionClass.SEMI_COMPACT, tf_class or SectionClass.SEMI_COMPACT)
    revised = _stages(g, deck, m_short, m_long, hole) if hole else original
    return SectionReport(label=label, girder=g, deck=deck, cls_original=cls0, cls=cls,
                         hole=hole, original=original, revised=revised, records=records,
                         web_rev=web_revision(g, ytop, method, r1_mode, fcw_ratio), class_table=classification_table(g, r1_mode))
