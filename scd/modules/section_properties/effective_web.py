"""Effective section of a slender web, IRC:22 Fig. 4b (method as IRC:SP:120-2018 p.95)."""
from __future__ import annotations

from dataclasses import dataclass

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


@dataclass
class WebRevision:
    """Working of the revised web width, IRC:SP:120-2018 Annexure 2 / IRC:22 Fig. 4b (all mm)."""
    eps: float
    tw: float
    d: float
    limit_ratio: float   # 126 e
    limit_depth: float   # 126 e tw
    excess: float        # ineffective length of web
    yt: float            # steel-only NA to top of steel (gross section)
    tf: float
    dc: float            # effective web in compression = yt - excess - tf
    start: float         # 0.4 dc below top of web
    end: float           # start + excess
    comp_web: float      # web depth in compression = yt - tf
    lower_eff: float     # 0.6 dc, effective web above the NA
    below_na: float      # web depth below the NA
    d_revised: float     # d - excess
    depth_steel: float


def web_revision(g: IGirder, ytop_steel: float) -> WebRevision | None:
    hole = effective_web_hole(g, ytop_steel)
    if hole is None:
        return None
    s, L = hole
    eps = epsilon(fy_of(g.grade, g.web_t))
    dc = ytop_steel - L - g.t_top
    comp = ytop_steel - g.t_top
    return WebRevision(eps=eps, tw=g.web_t, d=g.web_d, limit_ratio=126 * eps, limit_depth=126 * eps * g.web_t,
                       excess=L, yt=ytop_steel, tf=g.t_top, dc=dc, start=s, end=s + L, comp_web=comp,
                       lower_eff=0.6 * dc, below_na=g.web_d - comp, d_revised=g.web_d - L, depth_steel=g.depth)
