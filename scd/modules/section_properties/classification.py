"""Cross-section classification, IRC:24-2010 cl. 503.7 and Table 2."""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from scd.core.records import CalcRecord, Verdict
from scd.materials.is2062 import epsilon, flange_fy, fy as fy_of

from .geometry import IGirder

from scd.core.references import cite

TABLE2 = cite("classification", "class_steel")

# (plastic, compact, semi-compact) multipliers of epsilon
OUTSTAND_LIMITS = {"rolled": (9.4, 10.5, 15.7), "welded": (8.4, 9.4, 13.6)}
WEB_LIMITS = (84.0, 105.0, 126.0)  # neutral axis at mid-depth


class SectionClass(IntEnum):
    PLASTIC = 1
    COMPACT = 2
    SEMI_COMPACT = 3
    SLENDER = 4

    @property
    def label(self) -> str:
        return {1: "Plastic", 2: "Compact", 3: "Semi-Compact", 4: "Slender"}[self.value]


def _classify(ratio: float, limits: tuple[float, float, float]) -> SectionClass:
    for cls, lim in zip((SectionClass.PLASTIC, SectionClass.COMPACT, SectionClass.SEMI_COMPACT), limits):
        if ratio <= lim:
            return cls
    return SectionClass.SLENDER


def _record(key, title, formula, values, ratio, limits, cls) -> CalcRecord:
    semi = limits[2]
    return CalcRecord(
        key=key, title=title, clause=TABLE2, formula=formula, values=values,
        result=ratio, unit="", limit=semi,
        verdict=Verdict.OK if cls <= SectionClass.SEMI_COMPACT else Verdict.WARN,
        note=f"{cls.label} (limits {limits[0]:.2f} / {limits[1]:.2f} / {limits[2]:.2f})")


def classify_outstand(b: float, t: float, fy: float, flange_type: str,
                      key: str = "class_outstand", title: str = "Flange outstand") -> tuple[SectionClass, CalcRecord]:
    eps = epsilon(fy)
    k = OUTSTAND_LIMITS[flange_type]
    limits = tuple(x * eps for x in k)
    ratio = b / t
    cls = _classify(ratio, limits)
    rec = _record(key, title,
                  f"b/tf <= {k[0]}ε / {k[1]}ε / {k[2]}ε ({flange_type}), ε = √(250/fy)",
                  {"b": (b, "mm"), "tf": (t, "mm"), "fy": (fy, "MPa"), "e": (eps, "")},
                  ratio, limits, cls)
    return cls, rec


R1_MODES = ("axial", "bending")


def web_limits(r1: float = 0.0, r2: float = 0.0) -> tuple[float, float, float]:
    """IRC:22 / IRC:24 Table 2, web of an I-section "generally" (multipliers of e). r1 = r2 = 0 gives the
    neutral-axis-at-mid-depth limits 84 / 105 / 126."""
    if abs(r1) < 1e-12 and abs(r2) < 1e-12:
        return WEB_LIMITS
    c1 = 84.0 / (1 + r1)
    c2 = 105.0 / (1 + r1) if r1 < 0 else 105.0 / (1 + 1.5 * r1)
    c3 = 126.0 / (1 + 2 * r2) if 1 + 2 * r2 > 1e-9 else float("inf")
    if r1 > 0:
        c1, c2 = max(c1, 42.0), max(c2, 42.0)
    return c1, c2, max(c3, 42.0)


def web_r1(g: IGirder, mode: str = "axial") -> float:
    """Stress ratio r1 (= r2) of Table 2 note e / IRC:24 Note 5 for a girder in pure bending.

    "axial" (default, Viraj 2026-12-16): the literal reading, average AXIAL stress / design compressive stress of
    the web; with no axial force r1 = 0. "bending": the average elastic bending stress over the web of the gross
    steel section with the compression edge at fyw, r1 = (1 - ftw/fcw)/2 (ftw/fcw = web depth in tension / in
    compression); 0 with the neutral axis at mid-depth, positive when more of the web is in compression."""
    if mode != "bending":
        return 0.0
    from .stages import steel_props
    Dc = steel_props(g).ytop_girder - g.t_top
    if Dc <= 0:
        return -0.5
    return (1 - (g.web_d - Dc) / Dc) / 2


def classify_web(d: float, tw: float, fy: float, r1: float = 0.0) -> tuple[SectionClass, CalcRecord]:
    eps = epsilon(fy)
    k = web_limits(r1, r1)
    limits = tuple(x * eps for x in k)
    ratio = d / tw
    cls = _classify(ratio, limits)
    if r1 == 0:
        rec = _record("class_web", "Web (neutral axis at mid-depth)",
                      "d/tw <= 84ε / 105ε / 126ε, ε = √(250/fy)",
                      {"d": (d, "mm"), "tw": (tw, "mm"), "fy": (fy, "MPa"), "e": (eps, "")},
                      ratio, limits, cls)
        rec.note += " r1 = r2 = 0 (no axial force; IRC:24 Table 2 Note 5)."
    else:
        rec = _record("class_web", "Web, generally (stress ratio r1 from bending)",
                      "d/tw <= 84ε/(1+r1) / 105ε/(1+r1) or 105ε/(1+1.5r1) / 126ε/(1+2r2), each ≥ 42ε when positive r1; r2 = r1",
                      {"d": (d, "mm"), "tw": (tw, "mm"), "fy": (fy, "MPa"), "e": (eps, ""), "r1": (r1, "")},
                      ratio, limits, cls)
        rec.note += (" r1 = r2 = average elastic bending stress over the web / fyw, from the gross steel section "
                     "(Design data option; the code's Note 5 speaks of axial stress).")
    return cls, rec


def classify_section(g: IGirder, composite: bool, r1_mode: str = "axial") -> tuple[SectionClass, list[CalcRecord]]:
    """Worst class of compression top flange and web; bottom flange (tension) shown for info."""
    tf_plate, bf_plate = g.top[0], g.bottom[0]
    fy_tf, fy_bf, fy_w = flange_fy(g.grade, g.top), flange_fy(g.grade, g.bottom), fy_of(g.grade, g.web_t)

    c_tf, r_tf = classify_outstand((tf_plate.b - g.web_t) / 2, g.t_top, fy_tf, g.flange_type,
                                   "class_top_flange", "Top flange outstand (compression)")
    if composite:
        c_tf = SectionClass.PLASTIC
        r_tf.clause = cite("class_composite_flange", "connector_spacing")
        r_tf.note = ("Plastic: compression flange restrained by the concrete deck through shear "
                     "connectors spaced per cl. 606.9. " + r_tf.note)
        r_tf.verdict = Verdict.OK
    elif c_tf is SectionClass.SLENDER:
        r_tf.clause = cite("classification", "class_steel", "slender_amd1")
        r_tf.note = (f"Slender. As per IRC:22 cl. 603.1.1 (Amendment 1, 2017) the outstand beyond "
                     f"{OUTSTAND_LIMITS[g.flange_type][2]}ε tf is deducted and the steel section is designed as "
                     "Semi-Compact (construction stage). " + r_tf.note)

    c_w, r_w = classify_web(g.web_d, g.web_t, fy_w, web_r1(g, r1_mode))
    if c_w is SectionClass.SLENDER:
        r_w.note = (f"Slender web. As per {cite('slender_web')} and {cite('web_revision')}, revise the section by "
                    "removing the non-effective area of the web (see Revised web width); the revised section is "
                    "then checked as Semi-Compact. " + r_w.note)

    _, r_bf = classify_outstand((bf_plate.b - g.web_t) / 2, g.t_bottom, fy_bf, g.flange_type,
                                "class_bottom_flange", "Bottom flange outstand (tension)")
    r_bf.verdict = Verdict.INFO
    r_bf.note = "Tension flange: classification not governing. " + r_bf.note

    return max(c_tf, c_w), [r_tf, r_w, r_bf]


# ---- Table layout as in the design note (sheet 3A "Section Classification") ----

INTERNAL_BENDING = (29.3, 33.5, 42.0)  # IRC:24 Table 2, internal element of compression flange


@dataclass
class ClassRow:
    element: str          # "Top flange", "Bottom flange", "Web"
    part: str             # "Outstanding element", "Internal element", "Web"
    case: str
    ratio: str            # "b/tf" or "d/tw"
    limits: tuple[float, float, float] | None   # plastic, compact, semi-compact; None = not applicable
    applies: bool         # True when this row governs the I-girder


@dataclass
class SummaryRow:
    element: str
    t: float
    fy: float
    eps: float
    b: float
    ratio: float
    steel: str            # class in the steel (construction) stage, "-" when in tension
    composite: str        # class in the composite stage


@dataclass
class ClassTable:
    rows: list[ClassRow]
    summary: list[SummaryRow]
    overall: tuple[str, str]   # (steel stage, composite stage)


def _flange_rows(element: str, eps: float, flange_type: str) -> list[ClassRow]:
    out = [ClassRow(element, "Outstanding element", f"{k.capitalize()} section", "b/tf",
                    tuple(x * eps for x in OUTSTAND_LIMITS[k]), flange_type == k)
           for k in ("rolled", "welded")]
    out.append(ClassRow(element, "Internal element", "Internal element, bending", "b/tf",
                        tuple(x * eps for x in INTERNAL_BENDING), False))
    out.append(ClassRow(element, "Internal element", "Internal element, axial", "b/tf", None, False))
    return out


def classification_table(g: IGirder, r1_mode: str = "axial") -> ClassTable:
    """Limits of every compression element, plus the per-element summary (sagging: top flange in compression)."""
    fy_tf, fy_bf, fy_w = flange_fy(g.grade, g.top), flange_fy(g.grade, g.bottom), fy_of(g.grade, g.web_t)
    e_tf, e_bf, e_w = epsilon(fy_tf), epsilon(fy_bf), epsilon(fy_w)
    rows = _flange_rows("Top flange", e_tf, g.flange_type) + _flange_rows("Bottom flange", e_bf, g.flange_type)
    r1 = web_r1(g, r1_mode)
    wl = web_limits(r1, r1)
    rows.append(ClassRow("Web", "Web", "Neutral axis at mid-depth", "d/tw",
                         tuple(x * e_w for x in WEB_LIMITS), r1 == 0))
    if r1 != 0:
        rows.append(ClassRow("Web", "Web", f"Generally, r1 = r2 = {r1:.3f} (bending)", "d/tw",
                             tuple(x * e_w for x in wl), True))

    b_tf = (g.top[0].b - g.web_t) / 2
    b_bf = (g.bottom[0].b - g.web_t) / 2
    c_tf = _classify(b_tf / g.t_top, tuple(x * e_tf for x in OUTSTAND_LIMITS[g.flange_type]))
    c_w = _classify(g.web_d / g.web_t, tuple(x * e_w for x in wl))
    summary = [
        SummaryRow("Top flange", g.t_top, fy_tf, e_tf, b_tf, b_tf / g.t_top, c_tf.label, SectionClass.PLASTIC.label),
        SummaryRow("Web", g.web_t, fy_w, e_w, g.web_d, g.web_d / g.web_t, c_w.label, c_w.label),
        SummaryRow("Bottom flange", g.t_bottom, fy_bf, e_bf, b_bf, b_bf / g.t_bottom, "-", "-"),
    ]
    overall = (max(c_tf, c_w).label, max(SectionClass.PLASTIC, c_w).label)
    return ClassTable(rows, summary, overall)
