"""Module 7: fatigue of the girder (IRC:22-2015 cl. 605)."""
from __future__ import annotations

import math

from scd.core.records import CalcRecord, Verdict

from . import formulas as F
from .common import chk, info
from .context import Ctx


def ranges(ctx: Ctx) -> dict | None:
    """Moment and shear ranges from the Fatigue rows: max − min, or the single row from zero."""
    rows = ctx.rows("Fatigue")
    if not rows:
        return None
    ms = [r.My for r in rows] + ([0.0] if len(rows) == 1 else [])
    vs = [r.Vz for r in rows] + ([0.0] if len(rows) == 1 else [])
    return {"dM": max(ms) - min(ms), "dV": max(vs) - min(vs), "n": len(rows)}


def run_fatigue(ctx: Ctx) -> list[CalcRecord]:
    i, recs = ctx.inp, []
    rg = ranges(ctx)
    if rg is None:
        return [CalcRecord(key="fat_none", title="No Fatigue combination entered", clause="", formula="",
                           verdict=Verdict.WARN, note="Enter the fatigue load (IRC:6 cl. 204.6) in Design Forces.")]
    S = ctx.short
    df = i.gamma_fft * rg["dM"] * 1e6 / S.Zbot
    dtau = i.gamma_fft * rg["dV"] * 1e3 / (ctx.d_eff * ctx.g.web_t)
    lim0 = 27 / i.gamma_mft
    nsc_lim = 5e6 * (lim0 / df) ** 3 if df > 0 else math.inf
    exempt = df <= lim0 or i.n_cycles <= nsc_lim
    recs.append(info("fat_range", "Fatigue stress range, bottom flange", ("fatigue_exempt",),
                     "f = γfft ΔM / Zbot (short-term composite section); τ = γfft ΔV / (d tw)",
                     {"ΔM": (rg["dM"], "kNm"), "Zbot": (S.Zbot, "mm3"), "ΔV": (rg["dV"], "kN"), "γfft": (i.gamma_fft, ""),
                      "τ": (dtau, "MPa")}, df, "MPa",
                     note="Range = max − min of the Fatigue rows." if rg["n"] > 1 else "One Fatigue row: range taken from zero."))
    recs.append(CalcRecord(key="fat_exempt", title="Low fatigue: is assessment required?", clause="IRC:22-2015 cl. 605.2",
                           formula="Not required if f < 27/γmft, or NSC < 5×10⁶ (27/γmft / f)³",
                           values={"f": (df, "MPa"), "27/γmft": (lim0, "MPa"), "NSC": (i.n_cycles, ""),
                                   "5×10⁶(27/γmft/f)³": (nsc_lim, "")},
                           result=df, unit="MPa", verdict=Verdict.INFO,
                           note="Exempt from fatigue assessment." if exempt else "Neither condition is met: fatigue assessment is required."))
    tp = max(p.t for p in ctx.g.bottom)     # thickest single plate at the detail
    mu = F.mu_r(tp)
    ff = F.fatigue_normal_strength(i.detail_flange, i.n_cycles)
    ffd = mu * ff / i.gamma_mft
    recs.append(chk("fat_normal", "Fatigue, normal stress range in the bottom flange", ("fatigue_strength", "fatigue_assess"),
                    "ff = ffn (5×10⁶/NSC)^(1/3); μr = (25/tp)^0.25 ≤ 1; ffd = μr ff / γmft; f ≤ ffd",
                    {"ffn": (i.detail_flange, "MPa"), "NSC": (i.n_cycles, ""), "ff": (ff, "MPa"), "tp": (tp, "mm"),
                     "μr": (mu, ""), "γmft": (i.gamma_mft, "")}, df, "MPa", ffd,
                    note="tp is the thickest single bottom flange plate." if len(ctx.g.bottom) > 1 else ""))
    tf = F.fatigue_shear_strength(i.detail_web_shear, i.n_cycles)
    tfd = tf / i.gamma_mft
    recs.append(chk("fat_shear", "Fatigue, shear stress range in the web", ("fatigue_strength", "fatigue_assess"),
                    "τf = τfn (5×10⁶/NSC)^(1/5); τfd = τf / γmft; τ ≤ τfd",
                    {"τfn": (i.detail_web_shear, "MPa"), "τf": (tf, "MPa"), "γmft": (i.gamma_mft, "")}, dtau, "MPa", tfd))
    recs.append(chk("fat_limit", "Stress range limit", ("fatigue_assess",), "f ≤ 1.5 fy",
                    {"fy": (ctx.fy_bot, "MPa")}, df, "MPa", 1.5 * ctx.fy_bot))
    return recs
