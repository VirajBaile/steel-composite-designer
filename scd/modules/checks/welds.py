"""Module 10: web-to-flange fillet welds (IRC:24-2010 cl. 512.4.5)."""
from __future__ import annotations

import math

from scd.core.records import CalcRecord

from .common import chk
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
        recs.append(chk(f"weld_{side}", f"Fillet weld, web to {label} flange, {ct} ({r.name})", ("weld_shear_flow", "fillet_weld"),
                        "q = Σ V Ay / I per stage ≤ 2 × 0.7 s fwd; fwd = fu / (√3 γmw)",
                        {"V": (abs(r.Vz), "kN"), "s": (s, "mm"), "fu": (fu, "MPa"), "γmw": (ctx.gamma_mw, ""),
                         "fwd": (fwd, "MPa")}, q, "N/mm", cap,
                        note="Two-sided fillet weld; throat 0.7 s; fu is the smaller of weld and parent metal."))
        if s < 5 or s < (6 if max(ctx.g.web_t, ctx.g.t_top if side == "top" else ctx.g.t_bottom) > 20 else 5):
            recs[-1].note += " Check the minimum weld size for the plate thickness (IRC:24 Table 12)."
    return recs
