"""Effective section of a slender web, IRC:22 Fig. 4b (method as IRC:SP:120-2018 p.95)."""
from __future__ import annotations

from scd.materials.is2062 import epsilon, fy as fy_of

from .geometry import IGirder


def ineffective_strip(d: float, tw: float, fy: float, ytop_steel: float,
                      t_top: float) -> tuple[float, float] | None:
    """(start below top of web, length) of the ineffective strip, or None if not slender.

    excess = d - 126 e tw; dc = ytop_steel - excess - t_top; strip starts at 0.4 dc.
    """
    from .classification import SectionClass, classify_web
    if classify_web(d, tw, fy)[0] is not SectionClass.SLENDER:
        return None
    limit = 126.0 * epsilon(fy) * tw
    excess = d - limit
    dc = ytop_steel - excess - t_top
    if dc <= 0:
        raise ValueError("Compression depth of web is not positive; check the section.")
    return 0.4 * dc, excess


def effective_web_hole(g: IGirder, ytop_steel: float) -> tuple[float, float] | None:
    """ytop_steel: steel-only distance from the neutral axis to top of steel."""
    return ineffective_strip(g.web_d, g.web_t, fy_of(g.grade, g.web_t), ytop_steel, g.t_top)
