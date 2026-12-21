"""Effective section of a slender web.

Default: IRC:22-2015 Amendment No. 1 (2017), cl. 603.1.3(4) and Fig. 4b (Viraj, 2026-12-16):
    dc(eff) = 120 e t / [(1 + (fcw - ftw)/fyw)(1 + ftw/fcw)]
with fcw, ftw the compressive and tensile stresses at the web edges of the gross (full web) steel section. The
stresses are taken with the compression edge at yield (fcw = fyw), so ftw/fcw is the ratio of the web depths in
tension and in compression. 0.4 dc(eff) is kept next to the compression flange and 0.6 dc(eff) next to the neutral
axis (taken at the gross section, as IRC:SP:120 Annexure 2 does); the rest of the compression web is removed.
Option "sp120": the IRC:SP:120-2018 Annexure 2 working (excess = d - 126 e tw), as the Excel design note.
"""
from __future__ import annotations

from dataclasses import dataclass

from scd.materials.is2062 import epsilon, fy as fy_of

from .geometry import IGirder

METHODS = ("amd1", "sp120")


def _amd1(d: float, tw: float, fy: float, ytop_steel: float, t_top: float, fcw_ratio: float = 1.0) -> dict:
    """fcw_ratio = fcw / fyw: 1.0 = compression edge at yield (ULS default, Viraj 2026-12-21); below 1 for actual stresses."""
    e = epsilon(fy)
    Dc = ytop_steel - t_top                       # web depth in compression (gross section)
    Dt = d - Dc                                   # web depth in tension
    if Dc <= 0:
        raise ValueError("Compression depth of web is not positive; check the section.")
    psi = max(Dt, 0.0) / Dc                       # ftw / fcw
    k1 = 1 + fcw_ratio * (1 - psi)                # 1 + (fcw - ftw)/fyw = 1 + (fcw/fyw)(1 - ftw/fcw)
    k2 = 1 + psi                                  # 1 + ftw/fcw
    dce = 120 * e * tw / (k1 * k2)
    return {"eps": e, "Dc": Dc, "psi": psi, "k1": k1, "k2": k2, "dc_eff": dce, "excess": Dc - dce, "fcw_ratio": fcw_ratio}


def ineffective_strip(d: float, tw: float, fy: float, ytop_steel: float,
                      t_top: float, method: str = "amd1", r1: float = 0.0, fcw_ratio: float = 1.0) -> tuple[float, float] | None:
    """(start below top of web, length) of the ineffective strip, or None if not slender."""
    from .classification import SectionClass, classify_web
    if classify_web(d, tw, fy, r1)[0] is not SectionClass.SLENDER:
        return None
    if method == "sp120":
        from .classification import web_limits
        excess = d - web_limits(r1, r1)[2] * epsilon(fy) * tw
        dc = ytop_steel - excess - t_top
        if dc <= 0:
            raise ValueError("Compression depth of web is not positive; check the section.")
        return 0.4 * dc, excess
    a = _amd1(d, tw, fy, ytop_steel, t_top, fcw_ratio)
    if a["excess"] <= 0:
        return None
    return 0.4 * a["dc_eff"], a["excess"]


def effective_web_hole(g: IGirder, ytop_steel: float, method: str = "amd1",
                       r1_mode: str = "axial", fcw_ratio: float = 1.0) -> tuple[float, float] | None:
    """ytop_steel: steel-only distance from the neutral axis to top of steel (gross section).

    Amendment 1: dc(eff) from the gross-section stresses; 0.4 dc(eff) below the compression flange and 0.6 dc(eff)
    above the neutral axis of the EFFECTIVE section (Fig. 4b), found by iteration as the hole moves the axis down.
    """
    from .classification import web_r1
    first = ineffective_strip(g.web_d, g.web_t, fy_of(g.grade, g.web_t), ytop_steel, g.t_top, method, web_r1(g, r1_mode),
                              fcw_ratio)
    if first is None or method == "sp120":
        return first
    from .stages import steel_props
    s, L = first
    dce = s / 0.4
    for _ in range(100):
        yt_eff = steel_props(g, (s, L)).ytop_girder
        L_new = (yt_eff - g.t_top) - dce               # compression web of the effective section less dc(eff)
        if L_new <= 0 or s + L_new > g.web_d:
            break
        if abs(L_new - L) < 1e-6:
            L = L_new
            break
        L = L_new
    return s, L


@dataclass
class WebRevision:
    """Working of the revised web width (all mm)."""
    eps: float
    tw: float
    d: float
    limit_ratio: float   # 126 e
    limit_depth: float   # 126 e tw
    excess: float        # ineffective length of web
    yt: float            # steel-only NA to top of steel (gross section)
    tf: float
    dc: float            # effective web in compression (dc(eff) for Amendment 1)
    start: float         # 0.4 dc below top of web
    end: float           # start + excess
    comp_web: float      # web depth in compression = yt - tf (effective section for Amendment 1)
    lower_eff: float     # 0.6 dc, effective web above the NA
    below_na: float      # web depth below the NA
    d_revised: float     # d - excess
    depth_steel: float
    method: str = "amd1"
    psi: float = 0.0     # ftw / fcw (Amendment 1)
    k1: float = 0.0      # 1 + (fcw - ftw)/fyw
    k2: float = 0.0      # 1 + ftw/fcw
    dc_gross: float = 0.0  # web depth in compression, gross section (for the stress ratio)
    yt_eff: float = 0.0    # NA to top of steel, effective section


def web_revision(g: IGirder, ytop_steel: float, method: str = "amd1", r1_mode: str = "axial",
                 fcw_ratio: float = 1.0) -> WebRevision | None:
    hole = effective_web_hole(g, ytop_steel, method, r1_mode, fcw_ratio)
    if hole is None:
        return None
    s, L = hole
    eps = epsilon(fy_of(g.grade, g.web_t))
    comp = ytop_steel - g.t_top
    extra = {}
    if method == "sp120":
        dc = ytop_steel - L - g.t_top
    else:
        a = _amd1(g.web_d, g.web_t, fy_of(g.grade, g.web_t), ytop_steel, g.t_top, fcw_ratio)
        dc = a["dc_eff"]
        from .stages import steel_props
        yt_eff = steel_props(g, hole).ytop_girder
        extra = {"psi": a["psi"], "k1": a["k1"], "k2": a["k2"], "dc_gross": a["Dc"], "yt_eff": yt_eff}
        comp = yt_eff - g.t_top                       # compression web of the effective section
    from .classification import web_limits, web_r1
    k3 = web_limits(web_r1(g, r1_mode), web_r1(g, r1_mode))[2]
    return WebRevision(eps=eps, tw=g.web_t, d=g.web_d, limit_ratio=k3 * eps, limit_depth=k3 * eps * g.web_t,
                       excess=L, yt=ytop_steel, tf=g.t_top, dc=dc, start=s, end=s + L, comp_web=comp,
                       lower_eff=0.6 * dc, below_na=g.web_d - comp, d_revised=g.web_d - L, depth_steel=g.depth,
                       method=method, **extra)


def actual_stress_hole(g: IGirder, edge_stresses, fyw: float, max_iter: int = 20) -> dict:
    """IRC:22 Amendment 1 Fig. 4b with the ACTUAL web edge stresses (option, Viraj 2026-12-21: SLS from real stresses).

    edge_stresses(hole) -> (fcw, ftw): compression at the top of the web (+) and tension at its bottom (+), N/mm2, on
    the section with that hole (None = gross). dc(eff) is fixed from the gross-section stresses, as the ULS method;
    the compression web is then re-found on the effective section until the strip stops changing."""
    fcw, ftw = edge_stresses(None)
    out = {"fcw": fcw, "ftw": ftw, "hole": None, "dc_eff": None, "psi": None, "k1": None, "k2": None, "iterations": 0}
    if fcw <= 0:
        return out                                            # web wholly in tension: nothing to remove
    e = epsilon(fyw)
    psi = ftw / fcw
    k1, k2 = 1 + (fcw - ftw) / fyw, 1 + psi
    if k2 <= 0:
        k2 = 1e-6
    dce = 120 * e * g.web_t / (k1 * k2)
    out.update({"dc_eff": dce, "psi": psi, "k1": k1, "k2": k2, "eps": e})
    hole = None
    for it in range(max_iter):
        fc, ft = edge_stresses(hole)
        if fc <= 0:
            break
        Dc = g.web_d * fc / (fc + max(ft, 0.0)) if ft > -fc else g.web_d
        L = Dc - dce
        if L <= 0:
            hole = None
            break
        new = (0.4 * dce, min(L, g.web_d - 0.4 * dce - 1e-6))
        out["iterations"] = it + 1
        if hole is not None and abs(new[1] - hole[1]) < 0.01:
            hole = new
            break
        hole = new
    out["hole"] = hole
    return out
