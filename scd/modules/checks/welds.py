"""Module 10: web-to-flange fillet welds (IRC:24-2010 cl. 512.4.5)."""
from __future__ import annotations

import math

from scd.core.records import CalcRecord

from .common import chk, info
from .connectors import split_v
from .context import Ctx


def _first_moments(ctx: Ctx) -> dict:
    """First moment of area beyond each web-flange junction, per stage (mm3)."""
    g, dk = ctx.g, ctx.deck
    a_top = sum(p.b * p.t for p in g.top)
    out = {}
    for name, P, m in (("steel", ctx.steel, None), ("long", ctx.long, ctx.m_long), ("short", ctx.short, ctx.m_short)):
        q_top = a_top * (P.ytop_girder - g.t_top / 2)
        if m:
            q_top += dk.b_eff * dk.t / m * (P.ytop_deck - dk.t / 2)
        y, q_bot = 0.0, 0.0
        for p in g.bottom:
            q_bot += p.b * p.t * (P.ybot - (y + p.t / 2))
            y += p.t
        out[name] = {"top": q_top, "bot": q_bot, "I": P.I}
    return out


def run_welds(ctx: Ctx) -> list[CalcRecord]:
    i, recs = ctx.inp, []
    rows = [("ULS", r) for r in ctx.rows("ULS")] + [("Seismic", r) for r in ctx.rows("Seismic")]
    if not rows:
        return recs
    ct, r = max(rows, key=lambda t: abs(t[1].Vz))
    sv = split_v(ctx, ct, r)
    qs = _first_moments(ctx)
    fu = min(ctx.weld_fu, ctx.fu)
    fwd = fu / (math.sqrt(3) * ctx.gamma_mw)
    for side, s in (("top", i.weld_top), ("bot", i.weld_bot)):
        q = sum(abs(sv[k]) * 1e3 * qs[k][side] / qs[k]["I"] for k in ("steel", "long", "short"))
        cap = 2 * 0.7 * s * fwd
        label = "top" if side == "top" else "bottom"
        recs.append(chk(f"weld_{side}", f"Fillet weld, web to {label} flange, {ct} ({r.name})", ("weld_shear_flow", "fillet_weld", "weld_strength"),
                        "q = Σ V Ay / I per stage ≤ 2 × 0.7 s fwd; fwd = fu / (√3 γmw)",
                        {"V": (abs(r.Vz), "kN"), "s": (s, "mm"), "fu": (fu, "MPa"), "γmw": (ctx.gamma_mw, ""),
                         "fwd": (fwd, "MPa")}, q, "N/mm", cap,
                        note="Two-sided fillet weld; throat 0.7 s; fu is the smaller of weld and parent metal.",
                        basis="Horizontal shear flow at the web-flange junction q = V A ȳ/I, summed stage by stage with "
                              "the section that carries each stage (IRC:22 cl. 604.3 load history). Fillet strength "
                              "fwd = fu/(√3 γmw) on the effective throat 0.7 s (IRC:24 cl. 512.4.3.2, 512.4.5.1.1); γmw "
                              "from IRC:22 Table 1 (shop weld)."))
        t_thick = max(ctx.g.web_t, ctx.g.t_top if side == "top" else (ctx.g.bottom[0].t))
        smin = min_fillet(t_thick)
        recs.append(chk(f"weld_{side}_min", f"Minimum fillet size, web to {label} flange", ("weld_size",),
                        "s ≥ smin (thicker part joined)", {"s": (s, "mm"), "thicker part": (t_thick, "mm")},
                        smin, "mm", s,
                        basis="IRC:24 cl. 512.4.4.1 sets the minimum leg length by IS 9595: 3, 5, 6 and 10 mm for a "
                              "thicker part up to 10, 20, 32 and 50 mm (same values as IS 800:2007 Table 21)."))
    return recs


def min_fillet(t: float) -> float:
    """Minimum fillet leg (mm) for the thicker part joined, IS 9595 (IS 800:2007 Table 21)."""
    return 3.0 if t <= 10 else 5.0 if t <= 20 else 6.0 if t <= 32 else 10.0
