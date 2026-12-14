"""Module 6: serviceability stresses and deflection (IRC:22-2015 cl. 604.3)."""
from __future__ import annotations

import math

from scd.core.records import CalcRecord, Verdict

from .common import chk, info
from .context import Ctx

POINTS = (("deck_top", "Top of deck slab"), ("girder_top", "Top of steel girder"), ("girder_bot", "Bottom of steel girder"))


def shrinkage_stresses(ctx: Ctx) -> dict:
    """Differential shrinkage on the long-term composite section (compression +).

    The restrained slab force F = εsh Ec kc Ac is released as a compressive force at the slab centroid:
    σ = F/A ± F e / Z in the steel; the slab keeps σ/m − εsh Ec kc.
    """
    i, L = ctx.inp, ctx.long
    st = i.shrinkage_strain * ctx.Ecm * i.creep_factor
    Ac = ctx.deck.b_eff * ctx.deck.t
    F = st * Ac
    e = L.ytop_deck - ctx.deck.t / 2
    return {
        "st": st, "Ac": Ac, "F": F, "A": L.A, "e": e,
        "girder_top": F / L.A + F * e / L.Ztop_girder,
        "girder_bot": F / L.A - F * e / L.Zbot,
        "deck_top": (F / L.A + F * e / L.Ztop_deck) / ctx.m_long - st,
    }


def _extra(ctx: Ctx) -> dict:
    i = ctx.inp
    return {"deck_top": i.extra_deck_top, "girder_top": i.extra_girder_top, "girder_bot": i.extra_girder_bot}


def run_sls(ctx: Ctx, deflection: bool = False) -> list[CalcRecord]:
    i, recs = ctx.inp, []
    rows = ctx.rows("Rare")
    fy_lim = {"girder_top": ctx.fy_top / i.gamma_m_ser, "girder_bot": ctx.fy_bot / i.gamma_m_ser}
    sh = shrinkage_stresses(ctx)
    recs.append(info("sls_shrinkage", "Differential shrinkage", ("shrinkage", "sls_stages"),
                     "F = εsh Ec kc Ac; σ = F/A ± F e/Z (long-term section); slab: σ/m − εsh Ec kc",
                     {"εsh": (i.shrinkage_strain, ""), "Ec": (ctx.Ecm, "MPa"), "kc": (i.creep_factor, ""),
                      "Ac": (sh["Ac"], "mm2"), "e": (sh["e"], "mm"),
                      "σ deck top": (sh["deck_top"], "MPa"), "σ girder top": (sh["girder_top"], "MPa"),
                      "σ girder bottom": (sh["girder_bot"], "MPa")},
                     sh["F"] / 1e3, "kN", note="Compression positive. Shrinkage acts on the long-term composite section."))
    ex = _extra(ctx)
    if any(ex.values()):
        recs.append(info("sls_extra", "Added stresses entered by the user (temperature difference etc.)", ("temperature",),
                         "σ added at each level", {k: (v, "MPa") for k, v in ex.items()}, 0.0, "",
                         note="Taken as entered, compression positive."))
    if not rows:
        recs.append(CalcRecord(key="sls_none", title="No Rare (characteristic) combinations entered", clause="",
                               formula="", verdict=Verdict.WARN,
                               note="Enter the SLS rare combinations in Design Forces to check stresses."))
    else:
        worst = None
        for r in rows:
            s = ctx.stresses("Rare", r)
            tot = {k: s[k] + sh[k] + ex[k] for k in s}
            tau = abs(r.Vz) * 1e3 / (ctx.d_eff * ctx.g.web_t)
            score = max(abs(tot["girder_top"]) / fy_lim["girder_top"], abs(tot["girder_bot"]) / fy_lim["girder_bot"])
            if worst is None or score > worst[0]:
                worst = (score, r, s, tot, tau)
        _, r, s, tot, tau = worst
        sp = ctx.split("Rare", r)
        recs.append(info("sls_stage", f"Stresses by stage, Rare ({r.name})", ("sls_stages",),
                         "σ = Msteel/Zsteel + Mlong/Zlong + Mshort/Zshort; slab σ = M/(Z m)",
                         {"M steel stage": (sp["steel"], "kNm"), "M long term": (sp["long"], "kNm"),
                          "M short term": (sp["short"], "kNm"),
                          "σ deck top": (s["deck_top"], "MPa"), "σ girder top": (s["girder_top"], "MPa"),
                          "σ girder bottom": (s["girder_bot"], "MPa")},
                         max(abs(s["girder_top"]), abs(s["girder_bot"])), "MPa",
                         note="Compression positive. Shrinkage and added stresses are added below."))
        for k, label in POINTS[1:]:
            recs.append(chk(f"sls_{k}", f"Bending stress, {label.lower()}", ("sls_stress",),
                            "|fb| ≤ fy / γm,ser",
                            {"fb loads": (s[k], "MPa"), "fb shrinkage": (sh[k], "MPa"), "fb added": (ex[k], "MPa"),
                             "fy": (ctx.fy_top if k == "girder_top" else ctx.fy_bot, "MPa"), "γm,ser": (i.gamma_m_ser, "")},
                            abs(tot[k]), "MPa", fy_lim[k]))
        recs.append(chk("sls_shear", "Shear stress in the web", ("sls_stress",), "τb = V/(d tw) ≤ fy / (√3 γm,ser)",
                        {"V": (abs(r.Vz), "kN"), "d": (ctx.d_eff, "mm"), "tw": (ctx.g.web_t, "mm")},
                        tau, "MPa", ctx.fy_web / (math.sqrt(3) * i.gamma_m_ser)))
        fb = max(abs(tot["girder_top"]), abs(tot["girder_bot"]))
        recs.append(chk("sls_combined", "Combined bending and shear stress", ("sls_stress",),
                        "√(fb² + 3τb²) ≤ fy / γm,ser", {"fb": (fb, "MPa"), "τb": (tau, "MPa")},
                        math.sqrt(fb ** 2 + 3 * tau ** 2), "MPa", min(fy_lim.values()),
                        note="Largest flange stress taken with the web shear (conservative)."))
        recs.append(chk("sls_concrete", "Compressive stress in the deck slab", ("sls_stress",), "σc ≤ 0.48 fck",
                        {"σc loads": (s["deck_top"], "MPa"), "σc shrinkage": (sh["deck_top"], "MPa"),
                         "σc added": (ex["deck_top"], "MPa"), "fck": (ctx.fck, "MPa")},
                        max(tot["deck_top"], 0.0), "MPa", i.conc_stress_factor * ctx.fck))
    if deflection:
        recs += _deflection(ctx, rows)
    return recs


def _deflection(ctx: Ctx, rows) -> list[CalcRecord]:
    i, L, E = ctx.inp, ctx.span, ctx.Es
    recs = []
    if rows:
        r = max(rows, key=lambda x: x.My)
        sp = ctx.split("Rare", r)
    else:
        sp = {"steel": ctx.loc.design_row(ctx.loc.perm_steel).My, "long": ctx.loc.design_row(ctx.loc.perm_long).My,
              "short": 0.0}

    def d(M, I):
        return 5 * M * 1e6 * L ** 2 / (48 * E * I)
    est = {"steel": d(sp["steel"], ctx.steel.I), "long": d(sp["long"], ctx.long.I), "short": d(sp["short"], ctx.short.I)}
    ll = i.defl_ll or est["short"]
    total = i.defl_total or sum(est.values())
    src = "from the analysis" if i.defl_ll else "estimated as δ = 5 M L² / (48 E I) per stage (simply supported, UDL shape)"
    recs.append(info("defl_stages", "Deflection by stage", ("deflection", "sls_stages"),
                     "δ = 5 M L² / (48 E I)",
                     {"L": (L, "mm"), "δ steel stage": (est["steel"], "mm"), "δ long term": (est["long"], "mm"),
                      "δ live (short term)": (est["short"], "mm")}, sum(est.values()), "mm",
                     note="Estimate from the moments at this location. Enter analysis deflections in Check Inputs to override."))
    recs.append(chk("defl_ll", "Deflection under live load and impact", ("deflection",), "δLL ≤ L/800",
                    {"δLL": (ll, "mm"), "L": (L, "mm")}, ll, "mm", L / 800, note=f"δLL {src}."))
    lim = L / 600
    if total > lim and i.precamber:
        recs.append(CalcRecord(key="defl_total", title="Total deflection", clause="IRC:22-2015 cl. 604.3.2",
                               formula="δ ≤ L/600, or offset the permanent-load deflection by camber",
                               values={"δ total": (total, "mm"), "L/600": (lim, "mm"),
                                       "Precamber (steel + long term)": (est["steel"] + est["long"], "mm")},
                               result=total, unit="mm", limit=lim, verdict=Verdict.WARN,
                               note="Total deflection exceeds L/600: provide precamber for the permanent loads; "
                                    "the live load check above then governs (IRC:22 cl. 604.3.2)."))
    else:
        recs.append(chk("defl_total", "Total deflection", ("deflection",), "δ ≤ L/600",
                        {"δ total": (total, "mm"), "L": (L, "mm")}, total, "mm", lim))
    return recs
