"""Module 6: serviceability stresses and deflection (IRC:22-2015 cl. 604.3)."""
from __future__ import annotations

import math

from scd.core.records import CalcRecord, Verdict
from scd.core.references import cite

from .common import chk, info, warn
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


# ---- temperature difference, IRC:6 cl. 215.3 Fig. 16b (steel and composite section), via IRC:22 cl. 604.5
H1_FACTOR, H2 = 0.6, 400.0          # h1 = 0.6 h, h2 = 0.4 m


def _interp(h: float, a: float, b: float) -> float:
    """T1 for slab depth h (mm) between the 0.2 m and 0.3 m rows; held at the end rows outside (Fig. 16b note)."""
    t = min(max((h - 200.0) / 100.0, 0.0), 1.0)
    return a + (b - a) * t


def t1_heating(h: float) -> float:
    return _interp(h, 18.0, 20.5)


def t1_reverse(h: float) -> float:
    return _interp(h, 4.4, 6.8)


def temperature_profile(h: float, case: str):
    """T(z) in °C, z down from the top of the slab (mm). Heating: T1 at the top, 4 °C at h1, 0 at h + h2.
    Reverse: −T1 at the top to 0 at h1, 0 to the slab soffit, then to −8 °C at h + h2 and −8 °C below."""
    h1 = H1_FACTOR * h
    if case == "heating":
        T1 = t1_heating(h)
        return lambda z: (T1 + (4.0 - T1) * z / h1) if z <= h1 else (4.0 * (h + H2 - z) / (h + H2 - h1) if z <= h + H2 else 0.0)
    T1 = t1_reverse(h)
    return lambda z: (-T1 * (1 - z / h1)) if z <= h1 else (0.0 if z <= h else (-8.0 * (z - h) / H2 if z <= h + H2 else -8.0))


def _strips(ctx: Ctx, n_per: int = 40) -> list[tuple[float, float, float, bool]]:
    """(y up from the steel bottom, width, height, is_concrete) strips of the gross composite section."""
    g, d = ctx.g, ctx.deck
    out, y = [], 0.0
    def add(b, t, conc=False):
        nonlocal y
        k = max(2, int(n_per * t / max(t, 50.0)) if t < 50 else n_per)
        for j in range(k):
            out.append((y + (j + 0.5) * t / k, b, t / k, conc))
        y += t
    for p in reversed(g.bottom):
        add(p.b, p.t)
    add(g.web_t, g.web_d)
    for p in g.top:
        add(p.b, p.t)
    y += d.haunch
    add(ctx.b_restraint or d.b_eff, d.t, True)
    return out


def temperature_stresses(ctx: Ctx, case: str) -> dict:
    """Primary stresses from the temperature difference (compression +), IRC:SP:120 Appendix sec. 5(A): restrain each
    fibre (σ = E α T), then release the force and moment on the short-term composite section."""
    d = ctx.deck
    top = ctx.g.t_top + ctx.g.web_d + ctx.g.t_bottom + d.haunch + d.t
    T = temperature_profile(d.t, case)
    strips = _strips(ctx)
    # gross short-term composite section in steel units (slab b_eff / m short), as IRC:SP:120 sec. 5(A)
    tr = [(y, (d.b_eff / ctx.m_short) if conc else b, hh) for y, b, hh, conc in strips]
    A = sum(b * hh for _, b, hh in tr)
    yna = sum(y * b * hh for y, b, hh in tr) / A
    I = sum(b * hh ** 3 / 12 + b * hh * (y - yna) ** 2 for y, b, hh in tr)
    F = M = 0.0
    for y, b, hh, conc in strips:          # restraint over the slab width the girder carries (b_restraint)
        sr = (ctx.Ecm if conc else ctx.Es) * ctx.alpha * T(top - y)
        F += sr * b * hh
        M += sr * b * hh * (y - yna)
    def at(y, conc):                                   # final stress at level y: restrained − released
        sr = (ctx.Ecm if conc else ctx.Es) * ctx.alpha * T(top - y)
        rel = F / A + M * (y - yna) / I                # steel units
        return sr - (rel / ctx.m_short if conc else rel)
    Fc = sum((F / A + M * (y - yna) / I) * b * hh for y, b, hh in tr)
    Mc = sum((F / A + M * (y - yna) / I) * b * hh * (y - yna) for y, b, hh in tr)
    ys = ctx.g.t_top + ctx.g.web_d + ctx.g.t_bottom
    return {"case": case, "T1": t1_heating(d.t) if case == "heating" else t1_reverse(d.t), "h1": H1_FACTOR * d.t,
            "F": F, "M": M, "F_check": Fc - F, "M_check": Mc - M,
            "deck_top": at(top, True), "girder_top": at(ys, False), "girder_bot": at(0.0, False)}


def _with_temperature(s: dict, sh: dict, ex: dict, temps: list, s_ll: dict | None = None, psi_t: float = 1.0,
                      psi_ll: float = 1.0) -> dict:
    """Typed stresses plus the temperature difference, as an equivalent added stress at each level.

    Rare combinations (IRC:6 Table B.4, as IRC:SP:120; Viraj chose the factors as inputs): no temperature, live load
    leading (full loads + psi_t x temperature) and temperature leading (live-load share x psi_ll, from s_ll, + full
    temperature). Each level takes the worst total over these and both temperature profiles: the larger magnitude in
    the steel, the larger compression at the deck top. The returned value is total − s − sh; "_case" names the
    governing combination at each level (traceability, device QA v0.17.4)."""
    if not temps:
        return ex
    s_ll = s_ll or s
    out, case = {}, {}
    for k in [x for x in ex if x != "_case"]:
        cands = [(s[k] + sh[k] + ex[k], "no temperature")]
        for t in temps:
            nm = "heating" if t["case"] == "heating" else "reverse"
            cands.append((s[k] + sh[k] + ex[k] + psi_t * t[k], f"live load + {psi_t:g} x {nm} ({t[k]:.3f} MPa)"))
            cands.append((s_ll[k] + sh[k] + ex[k] + t[k], f"{nm} ({t[k]:.3f} MPa) + {psi_ll:g} x live load"))
        tot, lab = max(cands, key=lambda c: c[0]) if k == "deck_top" else max(cands, key=lambda c: abs(c[0]))
        d = tot - s[k] - sh[k]
        out[k] = 0.0 if abs(d) < 1e-9 else d
        case[k] = lab
    out["_case"] = case
    return out


def _case_note(ex: dict, k: str) -> str:
    c = (ex.get("_case") or {}).get(k)
    return (f"Governing rare combination at this level: {c}. 'added' = typed stresses + temperature term"
            + (" + the live-load reduction of that combination." if "x live load" in c else ".")) if c else ""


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
                     sh["F"] / 1e3, "kN", note="Compression positive. Shrinkage acts on the long-term composite section.",
                     basis="IRC:22 cl. 604.3 asks for stresses stage by stage; the primary effect of differential shrinkage "
                           "is worked out as in IRC:SP:120 Appendix IV section 5(B): the restrained slab force "
                           "F = εsh Ec kc Ac is applied at the slab centroid of the long-term section (kc = creep factor "
                           "0.5, cl. 604.3). Shrinkage is a serviceability effect only."))
    ex = _extra(ctx)
    temps = []                                   # calculated temperature difference cases (v0.17, Viraj)
    if i.temp_method == 1:
        for case, nm in (("heating", "positive, heating"), ("reverse", "reverse, cooling")):
            t = temperature_stresses(ctx, case)
            temps.append(t)
            recs.append(info(f"sls_temp_{case}", f"Temperature difference: {nm}", ("temperature", "temp_gradient"),
                             "F = Σ σr dA with σr = E α T(z) (restrained); M = Σ σr dA (y − yNA); "
                             "σ = σr − F/A − M (y − yNA)/I (slab ÷ m short)",
                             {"h": (ctx.deck.t, "mm"), "T1": (t["T1"], "°C"), "h1": (t["h1"], "mm"), "h2": (H2, "mm"),
                              "α ×10⁶": (ctx.alpha * 1e6, "/°C"), "Ec": (ctx.Ecm, "MPa"), "Es": (ctx.Es, "MPa"),
                              "b": (ctx.b_restraint or ctx.deck.b_eff, "mm"),
                              "F": (t["F"] / 1e3, "kN"), "M": (t["M"] / 1e6, "kNm"),
                              "σ deck top": (t["deck_top"], "MPa"), "σ girder top": (t["girder_top"], "MPa"),
                              "σ girder bottom": (t["girder_bot"], "MPa")},
                             t["F"] / 1e3, "kN",
                             note="Compression positive. " + ("Heating: T1 at the top, 4 °C at h1 = 0.6h, 0 at h + h2." if case == "heating"
                                   else "Reverse: −T1 at the top to 0 at h1, 0 to the slab soffit, −8 °C at h2 = 0.4 m below the soffit and −8 °C down to the girder bottom."),
                             basis="IRC:22 cl. 604.5 refers to IRC:6 cl. 215; the temperature differences of IRC:6 Fig. 16b "
                                   "(steel and composite sections, T1 interpolated for the slab depth) are applied as in "
                                   "IRC:SP:120 Appendix section 5(A): each fibre is restrained (σ = E α T, Ec short term), "
                                   "the restraining force and moment over the slab width carried by the girder are released "
                                   "on the gross short-term composite section. The worse of heating and reverse is added at "
                                   "each level, together with any stresses typed by hand."))
    if any(ex.values()):
        recs.append(info("sls_extra", "Added stresses entered by the user (temperature difference etc.)", ("temperature",),
                         "σ added at each level", {k: (v, "MPa") for k, v in ex.items()}, 0.0, "",
                         note="Taken as entered, compression positive.",
                         basis="IRC:22 cl. 604.5 requires temperature effects to be considered; the stresses from the "
                               "temperature difference of IRC:6 cl. 215 are entered from a separate calculation and added."))
    if not rows:
        recs.append(CalcRecord(key="sls_none", title="No Rare (characteristic) combinations entered", clause=cite("sls_stress"),
                               formula="", verdict=Verdict.WARN,
                               note="Enter the SLS rare combinations in Design Forces to check stresses.",
                               basis="IRC:22 cl. 604.3.1 stress checks need the Rare (characteristic) combination."))
    else:
        worst = None
        for r in rows:
            s = ctx.stresses("Rare", r)
            exr = _with_temperature(s, sh, ex, temps, ctx.stresses("Rare", r, i.psi_ll_temp), i.psi_temp, i.psi_ll_temp)
            tot = {k: s[k] + sh[k] + exr[k] for k in s}
            tau = abs(r.Vz) * 1e3 / (ctx.d_shear * ctx.g.web_t)
            score = max(abs(tot["girder_top"]) / fy_lim["girder_top"], abs(tot["girder_bot"]) / fy_lim["girder_bot"])
            if worst is None or score > worst[0]:
                worst = (score, r, s, tot, tau, exr)
        _, r, s, tot, tau, ex = worst
        sp = ctx.split("Rare", r)
        recs.append(info("sls_stage", f"Stresses by stage, Rare ({r.name})", ("sls_stages",),
                         "σ = Msteel/Zsteel + Mlong/Zlong + Mshort/Zshort; slab σ = M/(Z m)",
                         {"M steel stage": (sp["steel"], "kNm"), "M long term": (sp["long"], "kNm"),
                          "M short term": (sp["short"], "kNm"),
                          "σ deck top": (s["deck_top"], "MPa"), "σ girder top": (s["girder_top"], "MPa"),
                          "σ girder bottom": (s["girder_bot"], "MPa")},
                         max(abs(s["girder_top"]), abs(s["girder_bot"])), "MPa",
                         note="Compression positive. Shrinkage and added stresses are added below.",
                         basis="IRC:22 cl. 604.3 (IRC:SP:120 C.4.3): each load acts on the section that exists when it is "
                               "applied: self-weight and wet concrete on the steel girder, SIDL on the long-term composite "
                               "section (m long), live load on the short-term section (m short). Stresses are summed. "
                               "The Rare (characteristic) combination of IRC:6 Table B.4 is used."))
        for k, label in POINTS[1:]:
            recs.append(chk(f"sls_{k}", f"Bending stress, {label.lower()}", ("sls_stress",),
                            "|fb| ≤ fy / γm,ser",
                            {"fb loads": (s[k], "MPa"), "fb shrinkage": (sh[k], "MPa"), "fb added": (ex[k], "MPa"),
                             "fy": (ctx.fy_top if k == "girder_top" else ctx.fy_bot, "MPa"), "γm,ser": (i.gamma_m_ser, "")},
                            abs(tot[k]), "MPa", fy_lim[k], note=_case_note(ex, k),
                            basis="IRC:22 cl. 604.3.1 (IRC:SP:120 C.4.3.1): fb ≤ fy/γm,ser with γm,ser = 1.0; plate "
                                  "buckling may be ignored at SLS. Stresses include shrinkage and entered temperature effects."))
        recs.append(chk("sls_shear", "Shear stress in the web", ("sls_stress",), "τb = V/(d tw) ≤ fy / (√3 γm,ser)",
                        {"V": (abs(r.Vz), "kN"), "d": (ctx.d_shear, "mm"), "tw": (ctx.g.web_t, "mm")},
                        tau, "MPa", ctx.fy_web / (math.sqrt(3) * i.gamma_m_ser),
                        basis="IRC:22 cl. 604.3.1: τb ≤ fy/(√3 γm,ser). Average web shear stress on Av = d tw (IRC:24 "
                              "cl. 509.4.1.1), d as set for shear in Check Inputs (full web by default)."))
        fb = max(abs(tot["girder_top"]), abs(tot["girder_bot"]))
        recs.append(chk("sls_combined", "Combined bending and shear stress", ("sls_stress",),
                        "√(fb² + 3τb²) ≤ fy / γm,ser", {"fb": (fb, "MPa"), "τb": (tau, "MPa")},
                        math.sqrt(fb ** 2 + 3 * tau ** 2), "MPa", min(fy_lim.values()),
                        note="Largest flange stress taken with the web shear (conservative).",
                        basis="IRC:22 cl. 604.3.1: √(fb² + 3τb²) ≤ fy/γm,ser. The largest flange stress is combined with "
                              "the average web shear, which is conservative."))
        recs.append(chk("sls_concrete", "Compressive stress in the deck slab", ("conc_stress",), "σc ≤ 0.48 fck",
                        {"σc loads": (s["deck_top"], "MPa"), "σc shrinkage": (sh["deck_top"], "MPa"),
                         "σc added": (ex["deck_top"], "MPa"), "fck": (ctx.fck, "MPa")},
                        max(tot["deck_top"], 0.0), "MPa", i.conc_stress_factor * ctx.fck, note=_case_note(ex, "deck_top"),
                        basis="IRC:22 refers the deck slab to IRC:112. IRC:112 cl. 12.2.1(1) limits concrete compression "
                              "under the rare combination to 0.48 fck. The slab stress is the transformed steel-unit "
                              "stress divided by m of each stage."))
    recs += _frequent_range(ctx)
    recs += _quasi_permanent(ctx, sh, ex)
    if deflection:
        recs += _deflection(ctx, rows)
    return recs


def _frequent_range(ctx: Ctx) -> list[CalcRecord]:
    """Nominal stress range of the frequent combination ≤ 1.5 fy/γm,ser (IRC:22 cl. 604.3.1)."""
    i, rows = ctx.inp, ctx.rows("Frequent")
    if not rows:
        return []
    out = []
    for k, label, fy in (("girder_top", "top of steel girder", ctx.fy_top), ("girder_bot", "bottom of steel girder", ctx.fy_bot)):
        live = [ctx.stresses("Frequent", r)[k] - _perm(ctx, "Frequent", r)[k] for r in rows]
        rng = max(live + [0.0]) - min(live + [0.0])
        out.append(chk(f"sls_freq_{k}", f"Stress range, frequent combination, {label}", ("sls_stress",),
                       "Δσ = max − min of the live-load stress (unloaded state included) ≤ 1.5 fy/γm,ser",
                       {"rows": (len(rows), ""), "fy": (fy, "MPa"), "γm,ser": (i.gamma_m_ser, "")},
                       rng, "MPa", 1.5 * fy / i.gamma_m_ser,
                       basis="IRC:22 cl. 604.3.1 (IRC:SP:120 C.4.3.1): the nominal stress range due to the frequent "
                             "combination is limited to 1.5 fy/γm,ser. The range is that of the variable (short-term) part "
                             "of the frequent rows, measured from the unloaded state."))
    return out


def _perm(ctx: Ctx, ctype: str, row) -> dict:
    """Stresses from the permanent (steel and long-term) stages of a row."""
    sp = ctx.split(ctype, row)
    Ms, Ml = sp["steel"] * 1e6, sp["long"] * 1e6
    return {"girder_top": Ms / ctx.steel.Ztop_girder + Ml / ctx.long.Ztop_girder,
            "girder_bot": -(Ms / ctx.steel.Zbot + Ml / ctx.long.Zbot),
            "deck_top": Ml / (ctx.long.Ztop_deck * ctx.m_long)}


def _quasi_permanent(ctx: Ctx, sh: dict, ex: dict) -> list[CalcRecord]:
    """Concrete under the quasi-permanent combination: 0.36 fck (code: 0.36 fcm(t0), safe side) for linear creep (IRC:112 cl. 12.2.1(2))."""
    rows = ctx.rows("Quasi")
    if not rows:
        return []
    r = max(rows, key=lambda x: ctx.stresses("Quasi", x)["deck_top"])
    sc = max(ctx.stresses("Quasi", r)["deck_top"] + sh["deck_top"] + ex["deck_top"], 0.0)
    lim = 0.36 * ctx.fck
    vals = {"σc": (sc, "MPa"), "fck": (ctx.fck, "MPa")}
    basis = ("IRC:112 cl. 12.2.1(2): if the quasi-permanent compression is within 0.36 fcm(t0), linear creep may be "
             "assumed (the app uses 0.36 fck, which is lower than 0.36 fcm and so on the safe side); this is "
             "the basis of the long-term modular ratio of IRC:22 cl. 604.3. Above it non-linear "
             "creep is to be considered: a WARNING asks for that, it is not a strength failure.")
    if sc <= lim:
        return [chk("sls_quasi", f"Deck compression, quasi-permanent ({r.name})", ("conc_stress",), "σc ≤ 0.36 fck",
                    vals, sc, "MPa", lim, basis=basis)]
    return [warn("sls_quasi", f"Deck compression, quasi-permanent ({r.name})", ("conc_stress",), "σc ≤ 0.36 fck",
                 vals, sc, "MPa", lim, note="Above 0.36 fck: consider non-linear creep (IRC:112 cl. 12.2.1(2)).",
                 basis=basis)]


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
                     note="Estimate from the moments at this location. Enter analysis deflections in Check Inputs to override.",
                     basis="IRC:22 cl. 604.3 (IRC:SP:120 C.4.3): deflections are worked out stage by stage with the "
                           "relevant section and added. 5ML²/48EI is the exact mid-span deflection of a simply supported "
                           "beam under UDL expressed through its mid-span moment; analysis values override it."))
    recs.append(chk("defl_ll", "Deflection under live load and impact", ("deflection",), "δLL ≤ L/800",
                    {"δLL": (ll, "mm"), "L": (L, "mm")}, ll, "mm", L / 800, note=f"δLL {src}.",
                    basis="IRC:22 cl. 604.3.2 (IRC:SP:120 C.4.3.2): deflection under live load and impact ≤ span/800."))
    lim = L / 600
    if total > lim and i.precamber:
        recs.append(CalcRecord(key="defl_total", title="Total deflection", clause=cite("deflection"),
                               formula="δ ≤ L/600, or offset the permanent-load deflection by camber",
                               values={"δ total": (total, "mm"), "L/600": (lim, "mm"),
                                       "Precamber (steel + long term)": (est["steel"] + est["long"], "mm")},
                               result=total, unit="mm", limit=lim, verdict=Verdict.WARN,
                               note="Total deflection exceeds L/600: provide precamber for the permanent loads; "
                                    "the live load check above then governs (IRC:22 cl. 604.3.2).",
                               basis="IRC:22 cl. 604.3.2: total deflection ≤ span/600, but camber may offset the "
                                     "permanent-load deflection, after which only the live load limit applies."))
    else:
        recs.append(chk("defl_total", "Total deflection", ("deflection",), "δ ≤ L/600",
                        {"δ total": (total, "mm"), "L": (L, "mm")}, total, "mm", lim,
                        basis="IRC:22 cl. 604.3.2: total deflection under DL + SIDL + LL + impact ≤ span/600."))
    return recs
