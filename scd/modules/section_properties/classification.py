"""Cross-section classification, IRC:24-2010 cl. 503.7 and Table 2."""
from __future__ import annotations

from enum import IntEnum

from scd.core.records import CalcRecord, Verdict
from scd.materials.is2062 import epsilon, fy as fy_of

from .geometry import IGirder

TABLE2 = "IRC:24-2010 cl. 503.7, Table 2"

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
        verdict=Verdict.OK if cls <= SectionClass.SEMI_COMPACT else Verdict.NOT_OK,
        note=f"{cls.label} (limits {limits[0]:.2f} / {limits[1]:.2f} / {limits[2]:.2f})")


def classify_outstand(b: float, t: float, fy: float, flange_type: str,
                      key: str = "class_outstand", title: str = "Flange outstand") -> tuple[SectionClass, CalcRecord]:
    eps = epsilon(fy)
    k = OUTSTAND_LIMITS[flange_type]
    limits = tuple(x * eps for x in k)
    ratio = b / t
    cls = _classify(ratio, limits)
    rec = _record(key, title,
                  f"b/tf <= {k[0]}e / {k[1]}e / {k[2]}e ({flange_type}), e = (250/fy)^0.5",
                  {"b": (b, "mm"), "tf": (t, "mm"), "fy": (fy, "MPa"), "e": (eps, "")},
                  ratio, limits, cls)
    return cls, rec


def classify_web(d: float, tw: float, fy: float) -> tuple[SectionClass, CalcRecord]:
    eps = epsilon(fy)
    limits = tuple(x * eps for x in WEB_LIMITS)
    ratio = d / tw
    cls = _classify(ratio, limits)
    rec = _record("class_web", "Web (neutral axis at mid-depth)",
                  "d/tw <= 84e / 105e / 126e, e = (250/fy)^0.5",
                  {"d": (d, "mm"), "tw": (tw, "mm"), "fy": (fy, "MPa"), "e": (eps, "")},
                  ratio, limits, cls)
    return cls, rec


def classify_section(g: IGirder, composite: bool) -> tuple[SectionClass, list[CalcRecord]]:
    """Worst class of compression top flange and web; bottom flange (tension) shown for info."""
    tf_plate, bf_plate = g.top[0], g.bottom[0]
    fy_tf, fy_bf, fy_w = fy_of(g.grade, g.t_top), fy_of(g.grade, g.t_bottom), fy_of(g.grade, g.web_t)

    c_tf, r_tf = classify_outstand((tf_plate.b - g.web_t) / 2, g.t_top, fy_tf, g.flange_type,
                                   "class_top_flange", "Top flange outstand (compression)")
    if composite:
        c_tf = SectionClass.PLASTIC
        r_tf.clause = "IRC:22-2015 cl. 603.1.3(1); connector spacing per cl. 606.9"
        r_tf.note = ("Plastic: compression flange restrained by the concrete deck through shear "
                     "connectors spaced per cl. 606.9. " + r_tf.note)
        r_tf.verdict = Verdict.OK

    c_w, r_w = classify_web(g.web_d, g.web_t, fy_w)

    _, r_bf = classify_outstand((bf_plate.b - g.web_t) / 2, g.t_bottom, fy_bf, g.flange_type,
                                "class_bottom_flange", "Bottom flange outstand (tension)")
    r_bf.verdict = Verdict.INFO
    r_bf.note = "Tension flange: classification not governing. " + r_bf.note

    return max(c_tf, c_w), [r_tf, r_w, r_bf]
