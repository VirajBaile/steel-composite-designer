"""Module 6: serviceability stresses and deflection (IRC:22-2015 cl. 604.3)."""
from __future__ import annotations

import math

from scd.core.records import CalcRecord, Verdict
from scd.core.references import cite

from .common import chk, info, warn
from .context import Ctx

POINTS = (("deck_top", "Top of deck slab"), ("girder_top", "Top of steel girder"), ("girder_bot", "Bottom of steel girder"))
LEVELS = (("deck_top", "σ slab top"), ("deck_bot", "σ slab bottom"), ("girder_top", "σ girder top"), ("girder_bot", "σ girder bottom"))
# load case -> stage it acts on (IRC:22 cl. 604.3): steel section, long-term or short-term composite section
CASE_STAGE = {"steel": "steel", "wet": "steel", "sidl": "long", "wc": "long", "ll": "short"}
CASE_LABEL = {"steel": "Steel DL", "wet": "Wet concrete", "sidl": "SIDL", "wc": "Wearing coat", "ll": "Live load"}
STAGE_LABEL = {"steel": "Steel", "long": "Long term", "short": "Short term"}


def stage_stresses(ctx: Ctx, stage: str, M_kNm: float) -> dict:
    """σ = M y / I at the four levels on the section of the stage (compression +); slab ÷ m of the stage."""
    P = {"steel": ctx.steel, "long": ctx.long, "short": ctx.short}[stage]
    M = M_kNm * 1e6
    out = {"girder_top": M * P.ytop_girder / P.I, "girder_bot": -M * P.ybot / P.I, "deck_top": 0.0, "deck_bot": 0.0}
    if stage != "steel":
        m = ctx.m_long if stage == "long" else ctx.m_short
        out["deck_top"] = M * P.ytop_deck / P.I / m
        out["deck_bot"] = M * (P.ytop_deck - ctx.deck.t) / P.I / m
    return out


def case_stage(ctx: Ctx, k: str) -> str:
    st = CASE_STAGE[k]
    return "long" if (ctx.propped and st == "steel") else st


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
        "deck_bot": (F / L.A + F * e * (L.ytop_deck - ctx.deck.t) / L.I) / ctx.m_long - st,
    }


# ---- temperature difference, IRC:6 cl. 215.3 Fig. 16b (steel and composite section), via IRC:22 cl. 604.5
H1_FACTOR, H2 = 0.6, 400.0          # h1 = 0.6 h, h2 = 0.4 m
# Fig. 16b table: slab depth h (m) -> surfacing 50 mm / 100 mm -> T1 (°C), positive rise and reverse fall (magnitude)
T1_TABLE = {"heating": {200.0: (18.0, 13.0), 300.0: (20.5, 16.0)},
            "reverse": {200.0: (4.4, 3.5), 300.0: (6.8, 5.0)}}


def _lin(x: float, x0: float, x1: float, a: float, b: float) -> float:
    t = min(max((x - x0) / (x1 - x0), 0.0), 1.0)
    return a + (b - a) * t


def _t1(case: str, h: float, wc: float) -> float:
    """T1 for slab depth h and surfacing thickness wc (mm): interpolated on both, as Viraj's sheet; held at the table
    rows outside (0.2-0.3 m slab, 50-100 mm surfacing)."""
    t = T1_TABLE[case]
    at = {hh: _lin(wc, 50.0, 100.0, *v) for hh, v in t.items()}
    return _lin(h, 200.0, 300.0, at[200.0], at[300.0])


def t1_heating(h: float, wc: float = 50.0) -> float:
    return _t1("heating", h, wc)


def t1_reverse(h: float, wc: float = 50.0) -> float:
    return _t1("reverse", h, wc)


def profile_points(h: float, wc: float = 50.0) -> dict:
    """Corner points (z down from the slab top in mm, T in °C) of both profiles, as the table on Viraj's sheet."""
    h1 = H1_FACTOR * h
    return {"heating": [(0.0, t1_heating(h, wc)), (h1, 4.0), (h1 + H2, 0.0)],
            "reverse": [(0.0, -t1_reverse(h, wc)), (h1, 0.0), (h, 0.0), (h + H2, -8.0)]}


def temperature_profile(h: float, case: str, wc: float = 50.0):
    """T(z) in °C, z down from the top of the slab (mm). Rise: T1 at the top, 4 °C at h1 = 0.6 h, 0 at h1 + h2
    (h2 = 0.4 m below h1). Fall: −T1 at the top to 0 at h1, 0 to the slab soffit, −8 °C at h2 = 0.4 m below the
    soffit and −8 °C down to the girder bottom."""
    h1 = H1_FACTOR * h
    if case == "heating":
        T1 = t1_heating(h, wc)
        return lambda z: (T1 + (4.0 - T1) * z / h1) if z <= h1 else (4.0 * (h1 + H2 - z) / H2 if z <= h1 + H2 else 0.0)
    T1 = t1_reverse(h, wc)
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
    T = temperature_profile(d.t, case, ctx.wc_t)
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
    return {"case": case, "T1": t1_heating(d.t, ctx.wc_t) if case == "heating" else t1_reverse(d.t, ctx.wc_t),
            "h1": H1_FACTOR * d.t, "A": A, "I": I, "yna": yna,
            "F": F, "M": M, "F_check": Fc - F, "M_check": Mc - M, "deck_top": at(top, True),
            "deck_bot": at(top - d.t, True), "girder_top": at(ys, False), "girder_bot": at(0.0, False)}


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


def sls_stage_moments(ctx: Ctx) -> tuple[dict, str]:
    """Rare-combination moment by stage (kNm) for the SLS effective web: load cases x rare factors, or the governing
    rare row split by stage."""
    i = ctx.inp
    if i.sls_source == 1 and ctx.loc.has_cases:
        gam = {"steel": i.g_sls_dl, "wet": i.g_sls_dl, "sidl": i.g_sls_sidl, "wc": i.g_sls_wc, "ll": 1.0}
        out = {"steel": 0.0, "long": 0.0, "short": 0.0}
        for k, r in case_moments(ctx).items():
            out[case_stage(ctx, k)] += gam[k] * r.My
        return out, "load cases x rare factors"
    rows = ctx.rows("Rare")
    if not rows:
        return {"steel": 0.0, "long": 0.0, "short": 0.0}, "no rare rows"
    r = max(rows, key=lambda x: x.My)
    return ctx.split("Rare", r), f"rare row {r.name}"


def sls_web_ctx(ctx: Ctx) -> tuple[Ctx, CalcRecord | None]:
    """Option sls_web = 1 (Viraj 2026-12-21): the effective web for SLS from the actual rare stresses, IRC:22 Amd. 1
    Fig. 4b, iterated. Returns the SLS context (same as ctx when the option is off or the web is not slender)."""
    import dataclasses
    from scd.modules.section_properties.classification import SectionClass, classify_web, web_r1
    from scd.modules.section_properties.effective_web import actual_stress_hole
    from scd.modules.section_properties.stages import composite_props, steel_props
    g = ctx.g
    if not ctx.inp.sls_web or classify_web(g.web_d, g.web_t, ctx.fy_web, web_r1(g, ctx.web_r1))[0] is not SectionClass.SLENDER:
        return ctx, None
    Ms, src = sls_stage_moments(ctx)
    y_top, y_bot = g.t_bottom + g.web_d, g.t_bottom

    def props(hole):
        return (steel_props(g, hole), composite_props(g, ctx.deck, ctx.m_long, hole), composite_props(g, ctx.deck, ctx.m_short, hole))

    def edge(hole):
        P = dict(zip(("steel", "long", "short"), props(hole)))
        sig = lambda y: sum(Ms[k] * 1e6 * (y - P[k].yna) / P[k].I for k in P)
        return sig(y_top), -sig(y_bot)
    a = actual_stress_hole(g, edge, ctx.fy_web)
    hole = a["hole"]
    st, lg, sh = props(hole)
    c2 = dataclasses.replace(ctx, hole=hole, steel=st, long=lg, short=sh)
    uls = ctx.hole[1] if ctx.hole else 0.0
    vals = {"Ms": (Ms["steel"], "kNm"), "Ml": (Ms["long"], "kNm"), "Mx": (Ms["short"], "kNm"),
            "fcw": (a["fcw"], "MPa"), "ftw": (a["ftw"], "MPa"), "fyw": (ctx.fy_web, "MPa")}
    if a["dc_eff"]:
        vals.update({"ψ": (a["psi"], ""), "dc,eff": (a["dc_eff"], "mm")})
    L = hole[1] if hole else 0.0
    rec = info("sls_web_actual", "Effective web for SLS from the actual stresses", ("slender_web_amd1",),
               "dc(eff) = 120 ε tw / [(1 + (fcw − ftw)/fyw)(1 + ftw/fcw)]; strip = web in compression − dc(eff), "
               "0.4 dc(eff) below the top flange", vals, L, "mm",
               note=(f"Stage moments from the {src}, summed on the gross section, then iterated on the effective section "
                     f"({a['iterations']} rounds). Web left out for SLS: {L:.1f} mm (ULS, web at yield: {uls:.1f} mm)."
                     if hole else f"Web left out for SLS: none, the actual stresses keep the whole web effective "
                                  f"(ULS, web at yield: {uls:.1f} mm)."),
               basis="IRC:22-2015 cl. 603.1.3(4), Fig. 4b (Amendment No. 1, July 2017): fcw, ftw are the actual compressive and tensile "
                     "stresses at the web edges.\nInput 'Slender web for SLS' = actual (Viraj 2026-12-21); ULS keeps the web at yield.")
    rec.result_sym = "strip"
    return c2, rec


def run_sls(ctx: Ctx, deflection: bool = False) -> list[CalcRecord]:
    ctx, web_rec = sls_web_ctx(ctx)
    i, recs = ctx.inp, ([web_rec] if web_rec else [])
    rows = ctx.rows("Rare")
    fy_lim = {"girder_top": ctx.fy_top / i.gamma_m_ser, "girder_bot": ctx.fy_bot / i.gamma_m_ser}
    sh = shrinkage_stresses(ctx)
    recs.append(info("sls_shrinkage", "Differential shrinkage", ("shrinkage", "sls_stages"),
                     "F = εsh Ec kc Ac; σ = F/A ± F e/Z (long-term section); slab: σ/m − εsh Ec kc",
                     {"εsh": (i.shrinkage_strain, ""), "Ec": (ctx.Ecm, "MPa"), "kc": (i.creep_factor, ""),
                      "Ac": (sh["Ac"], "mm2"), "e": (sh["e"], "mm"),
                      "σdt": (sh["deck_top"], "MPa"), "σdb": (sh["deck_bot"], "MPa"), "σgt": (sh["girder_top"], "MPa"),
                      "σgb": (sh["girder_bot"], "MPa")},
                     sh["F"] / 1e3, "kN", note="Compression positive. Shrinkage acts on the long-term composite section.",
                     basis="IRC:22 cl. 604.3: stresses stage by stage; kc = 0.5 creep factor.\n"
                           "IRC:SP:120 Appendix IV, section 5(B): F = εsh Ec kc Ac released at the slab centroid of the long-term section."))
    ex = _extra(ctx)
    temps = []                                   # calculated temperature difference cases (v0.17, Viraj)
    if i.temp_method == 1:
        for case, nm in (("heating", "positive (rise)"), ("reverse", "reverse (fall)")):
            t = temperature_stresses(ctx, case)
            temps.append(t)
            recs.append(info(f"sls_temp_{case}", f"Temperature difference: {nm}", ("temperature", "temp_gradient"),
                             "F = Σ σr dA with σr = E α T(z) (restrained); M = Σ σr dA (y − yNA); "
                             "σ = σr − F/A − M (y − yNA)/I (slab ÷ m short)",
                             {"h": (ctx.deck.t, "mm"), "T1": (t["T1"], "°C"), "h1": (t["h1"], "mm"), "h2": (H2, "mm"),
                              "α ×10⁶": (ctx.alpha * 1e6, "/°C"), "Ec": (ctx.Ecm, "MPa"), "Es": (ctx.Es, "MPa"),
                              "b": (ctx.b_restraint or ctx.deck.b_eff, "mm"),
                              "F": (t["F"] / 1e3, "kN"), "M": (t["M"] / 1e6, "kNm"),
                              "tsurf": (ctx.wc_t, "mm"),
                              "σdt": (t["deck_top"], "MPa"), "σdb": (t["deck_bot"], "MPa"),
                              "σgt": (t["girder_top"], "MPa"), "σgb": (t["girder_bot"], "MPa")},
                             t["F"] / 1e3, "kN",
                             note="Compression positive. " + ("Rise: T1 at the top, 4 °C at h1 = 0.6h, 0 at h2 = 0.4 m below h1." if case == "heating"
                                   else "Reverse: −T1 at the top to 0 at h1, 0 to the slab soffit, −8 °C at h2 = 0.4 m below the soffit and −8 °C down to the girder bottom."),
                             basis="IRC:22 cl. 604.5, IRC:6 cl. 215.3, Fig. 16b: T1 interpolated for slab depth and surfacing.\n"
                                   "IRC:SP:120 Appendix IV, section 5(A): restrain each fibre (σ = E α T), release F and M on "
                                   "the gross short-term section.\n"
                                   "IRC:6 Table B.4: rise and fall enter the rare combinations."))
            pts = profile_points(ctx.deck.t, ctx.wc_t)[case]
            D = ctx.deck.t + ctx.deck.haunch + ctx.g.t_top + ctx.g.web_d + ctx.g.t_bottom
            if case == "reverse":
                pts = pts + [(D, -8.0)]
            recs[-1].sketch = {"type": "temp", "case": case, "pts": [[z, T] for z, T in pts], "h": ctx.deck.t,
                               "D": D, "h1": H1_FACTOR * ctx.deck.t, "T1": t["T1"],
                               "caption": f"IRC:6 Fig. 16b, {'positive' if case == 'heating' else 'reverse'} temperature difference "
                                          f"(slab {ctx.deck.t:.0f} mm, surfacing {ctx.wc_t:.0f} mm)"}
            recs[-1].table = [["Depth from top z (mm)", "T (°C)"]] + [[f"{z:.0f}", f"{T:.3f}"] for z, T in pts]
    elif ctx.loc.has_temp_hand:                  # by hand, per location (v0.19, Viraj)
        for case, src, nm in (("heating", ctx.loc.temp_rise, "rise"), ("reverse", ctx.loc.temp_fall, "fall")):
            temps.append({"case": case, **{k: float(src.get(k, 0.0)) for k, _ in LEVELS}})
        recs.append(info("sls_temp_hand", "Temperature difference stresses entered by hand", ("temperature", "temp_gradient"),
                         "σ rise and σ fall at each level, as typed for this location",
                         {},
                         0.0, "", note="Compression positive. They enter the rare combinations like calculated ones.",
                         basis="IRC:22 cl. 604.5, IRC:6 cl. 215: temperature difference stresses from a separate calculation.\n"
                               "IRC:6 Table B.4: combined as rise or fall with the live load."))
    if any(ex.values()):
        recs.append(info("sls_extra", "Added stresses entered by the user (temperature difference etc.)", ("temperature",),
                         "σ added at each level", {k: (v, "MPa") for k, v in ex.items()}, 0.0, "",
                         note="Taken as entered, compression positive.",
                         basis="IRC:22 cl. 604.5 requires temperature effects to be considered; the stresses from the "
                               "temperature difference of IRC:6 cl. 215 are entered from a separate calculation and added."))
    if i.sls_source == 1 and ctx.loc.has_cases:
        recs += _rare_from_cases(ctx, sh, temps, ex, fy_lim)
    elif not rows:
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


def case_moments(ctx: Ctx) -> dict:
    """Unfactored load case forces of this location (My sign convention applied)."""
    return {k: ctx.loc.design_row(r) for k, r in ctx.loc.cases.items()}


def _rare_from_cases(ctx: Ctx, sh: dict, temps: list, ex: dict, fy_lim: dict) -> list[CalcRecord]:
    """Rare combination stresses from the unfactored load cases, as Excel sheet 7A (Viraj, 2026-12-17): σ = M/Z of each
    case on the section of its stage, then LL-leading and thermal-leading combinations (IRC:6 Table B.4)."""
    i, recs = ctx.inp, []
    cm = case_moments(ctx)
    gam = {"steel": i.g_sls_dl, "wet": i.g_sls_dl, "sidl": i.g_sls_sidl, "wc": i.g_sls_wc, "ll": 1.0}
    sig = {k: stage_stresses(ctx, case_stage(ctx, k), cm[k].My) for k in cm}
    rise = next((t for t in temps if t["case"] == "heating"), None)
    fall = next((t for t in temps if t["case"] == "reverse"), None)
    head = ["", *[CASE_LABEL[k] for k in cm]] + (["Temp. rise", "Temp. fall"] if temps else []) + ["Diff. shrinkage"]
    tbl = [head, ["Section", *[STAGE_LABEL[case_stage(ctx, k)] for k in cm]] + (["Short term", "Short term"] if temps else []) + ["Long term"],
           ["M (kNm)", *[f"{cm[k].My:,.0f}" for k in cm]] + (["-", "-"] if temps else []) + ["-"]]
    for lv, lab in LEVELS:
        tbl.append([lab + " (MPa)", *[f"{sig[k][lv]:.2f}" for k in cm]] + ([f"{rise[lv]:.2f}", f"{fall[lv]:.2f}"] if temps else []) + [f"{sh[lv]:.2f}"])
    G = {lv: sum(gam[k] * sig[k][lv] for k in cm if k != "ll") for lv, _ in LEVELS}
    Q = {lv: sig["ll"][lv] for lv, _ in LEVELS}
    exl = {lv: ex.get(lv, 0.0) for lv, _ in LEVELS}
    recs.append(info("sls_stage", "Stresses by load case (unfactored)", ("sls_stages",),
                     "σ = M y / I on the section of each stage; slab σ ÷ m",
                     {f"M{k}": (cm[k].My, "kNm") for k in cm}
                     | {"mshort": (ctx.m_short, ""), "mlong": (ctx.m_long, "")},
                     max(abs(v) for k in cm for v in sig[k].values()), "MPa",
                     note="Compression positive. Steel DL and wet concrete act on the steel section"
                          + (" (propped: on the long-term section)" if ctx.propped else "")
                          + ", SIDL and wearing coat on the long-term section (m long), live load on the short-term section (m short).",
                     basis="IRC:22 cl. 604.3, IRC:SP:120 C.4.3: each load on the section that exists when it is applied.\n"
                           "IRC:22 cl. 604.3.1: stresses of the stages are added."))
    recs[-1].table = tbl
    combos = [("Rare 0", "LL, no temperature", 1.0, None, 0.0)]
    for t, tn in ((rise, "rise"), (fall, "fall")):
        if t:
            combos.append(("Rare 1 (LL leading)", f"temp. {tn} x {i.psi_temp:g}", 1.0, t, i.psi_temp))
    for t, tn in ((rise, "rise"), (fall, "fall")):
        if t:
            combos.append(("Rare 2 (thermal leading)", f"LL x {i.psi_ll_temp:g}, temp. {tn}", i.psi_ll_temp, t, 1.0))
    res = []
    for name, what, fq, t, ft in combos:
        tot = {lv: G[lv] + fq * Q[lv] + (ft * t[lv] if t else 0.0) + sh[lv] + exl[lv] for lv, _ in LEVELS}
        res.append((name, what, tot))
    ctab = [["Combination", "Loads", *[lab for _, lab in LEVELS]]] + [[n_, w, *[f"{tot[lv]:.2f}" for lv, _ in LEVELS]] for n_, w, tot in res]
    vals = {"γDL": (i.g_sls_dl, ""), "γSIDL": (i.g_sls_sidl, ""), "γWC": (i.g_sls_wc, "")}
    if temps:
        vals |= {"ψT": (i.psi_temp, ""), "ψLL": (i.psi_ll_temp, "")}
    recs.append(info("sls_combos", "Rare combinations", ("sls_stress", "temp_gradient"),
                     "σ = γDL σDL + γSIDL σSIDL + γWC σWC + ψ σLL + ψ σT + σshrinkage", vals,
                     max(max(abs(r[2]["girder_top"]), abs(r[2]["girder_bot"])) for r in res), "MPa",
                     note="Compression positive (MPa). Each combination includes differential shrinkage"
                          + (" and the other added stresses" if any(exl.values()) else "") + ".",
                     basis="IRC:6 Table B.4, IRC:SP:120 SLS table: rare combination, LL leading (temperature 0.6) "
                           "and thermal leading (LL 0.75); surfacing 1.2.\nIRC:22 cl. 604.5: temperature difference included."))
    recs[-1].table = ctab

    def worst(lv, comp=False):
        if comp:
            return max(res, key=lambda r: r[2][lv])
        return max(res, key=lambda r: abs(r[2][lv]))
    for k, label in POINTS[1:]:
        n_, w, tot = worst(k)
        recs.append(chk(f"sls_{k}", f"Bending stress, {label.lower()}", ("sls_stress",), "|fb| ≤ fy / γm,ser",
                        {"fb": (tot[k], "MPa"), "fy": (ctx.fy_top if k == "girder_top" else ctx.fy_bot, "MPa"),
                         "γm,ser": (i.gamma_m_ser, "")},
                        abs(tot[k]), "MPa", fy_lim[k], note=f"Governing: {n_}, {w}.",
                        basis="IRC:22 cl. 604.3.1, IRC:SP:120 C.4.3.1: fb ≤ fy/γm,ser, γm,ser = 1.0.\n"
                              "IRC:6 Table B.4: worst rare combination at this level."))
    V = sum(gam[k] * abs(cm[k].Vz) for k in cm)
    tau = V * 1e3 / (ctx.d_shear * ctx.g.web_t)
    recs.append(chk("sls_shear", "Shear stress in the web", ("sls_stress",), "τb = V/(d tw) ≤ fy / (√3 γm,ser)",
                    {"V": (V, "kN"), "d": (ctx.d_shear, "mm"), "tw": (ctx.g.web_t, "mm")},
                    tau, "MPa", ctx.fy_web / (math.sqrt(3) * i.gamma_m_ser),
                    note="V = sum of the load case shears with the rare factors.",
                    basis="IRC:22 cl. 604.3.1: τb ≤ fy/(√3 γm,ser).\nIRC:24 cl. 509.4.1.1: Av = d tw."))
    fb = max(max(abs(r[2]["girder_top"]), abs(r[2]["girder_bot"])) for r in res)
    recs.append(chk("sls_combined", "Combined bending and shear stress", ("sls_stress",),
                    "√(fb² + 3τb²) ≤ fy / γm,ser", {"fb": (fb, "MPa"), "τb": (tau, "MPa")},
                    math.sqrt(fb ** 2 + 3 * tau ** 2), "MPa", min(fy_lim.values()),
                    note="Largest flange stress taken with the web shear (conservative).",
                    basis="IRC:22 cl. 604.3.1: √(fb² + 3τb²) ≤ fy/γm,ser."))
    best = max(((r, lv) for r in res for lv in ("deck_top", "deck_bot")), key=lambda x: x[0][2][x[1]])
    (n_, w, tot), lv = best
    recs.append(chk("sls_concrete", "Compressive stress in the deck slab", ("conc_stress",), "σc ≤ 0.48 fck",
                    {"σc": (tot[lv], "MPa"), "fck": (ctx.fck, "MPa")},
                    max(tot[lv], 0.0), "MPa", i.conc_stress_factor * ctx.fck,
                    note=f"Governing: {'top' if lv == 'deck_top' else 'bottom'} of slab, {n_}, {w}.",
                    basis="IRC:112 cl. 12.2.1(1): rare combination compression ≤ 0.48 fck."))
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


def _deflection_table(ctx: Ctx) -> list[CalcRecord] | None:
    """Deflections per load case from the analysis (Forces page), as Excel sheet 7A: the location with the largest
    total is checked (L/800 live load, L/600 total, precamber for the permanent loads)."""
    from scd.modules.forces.model import LOAD_CASES
    i, L = ctx.inp, ctx.span
    locs = [l for l in ctx.forces.locations if l.has_defl]
    if not locs:
        return None
    loc = max(locs, key=lambda l: sum(l.defl.values()))
    d = loc.defl
    perm = d["steel"] + d["wet"] + d["sidl"] + d["wc"]
    total = perm + d["ll"]
    ll, tot = i.defl_ll or d["ll"], i.defl_total or total
    recs = [info("defl_stages", f"Deflections from the analysis ({loc.name})", ("deflection", "sls_stages"),
                 "δ total = δ steel + δ wet concrete + δ SIDL + δ wearing coat + δ live load",
                 {f"δ{k}": (d[k], "mm") for k, n in LOAD_CASES} | {"δtotal": (total, "mm")},
                 total, "mm",
                 note=f"Taken from the Forces page; {loc.name} has the largest total."
                      + (" The all-location values on Check inputs override them." if i.defl_ll or i.defl_total else ""),
                 basis="IRC:22 cl. 604.3.2, IRC:SP:120 C.4.3.2: deflections by stage from the analysis, added.")]
    recs[-1].table = [["Load case", *[loc.name for loc in locs]]] + [[n, *[f"{l.defl[k]:.0f}" for l in locs]] for k, n in LOAD_CASES] \
        + [["Total", *[f"{sum(l.defl.values()):.0f}" for l in locs]]]
    recs.append(chk("defl_ll", "Deflection under live load and impact", ("deflection",), "δLL ≤ L/800",
                    {"δLL": (ll, "mm"), "L": (L, "mm")}, ll, "mm", L / 800,
                    basis="IRC:22 cl. 604.3.2: deflection under live load and impact ≤ span/800."))
    lim = L / 600
    if tot > lim and i.precamber:
        recs.append(CalcRecord(key="defl_total", title="Total deflection and precamber", clause=cite("deflection"),
                               result_sym="δtotal", limit_sym="L/600",
                               formula="δtotal ≤ L/600; else precamber δpc = δsteel + δwet + δsidl + δwc; residual δres = δtotal − δpc",
                               values={"δtotal": (tot, "mm"), "L/600": (lim, "mm"), "δpc": (perm, "mm"),
                                       "δres": (tot - perm, "mm")},
                               result=tot, unit="mm", limit=lim, verdict=Verdict.WARN,
                               note=f"Provide a precamber of {perm:.0f} mm at {loc.name}; the residual {tot - perm:.0f} mm "
                                    "is the live load deflection checked above.",
                               basis="IRC:22 cl. 604.3.2: total ≤ span/600, or camber offsets the permanent-load deflection."))
    else:
        recs.append(chk("defl_total", "Total deflection", ("deflection",), "δ ≤ L/600",
                        {"δ total": (tot, "mm"), "L": (L, "mm")}, tot, "mm", lim,
                        basis="IRC:22 cl. 604.3.2: total deflection ≤ span/600."))
    return recs


def _deflection(ctx: Ctx, rows) -> list[CalcRecord]:
    i, L, E = ctx.inp, ctx.span, ctx.Es
    tab = _deflection_table(ctx)
    if tab is not None:
        return tab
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
