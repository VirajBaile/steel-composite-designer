"""Closed-form strength formulas of IRC:22-2015 / IRC:24-2010 (N, mm). Pure functions, no records."""
from __future__ import annotations

import math

SQ3 = math.sqrt(3.0)


# ---------------------------------------------------------------- shear (IRC:22 cl. 603.3.3.2, IRC:24 cl. 509.4)
def shear_plastic(d: float, tw: float, fyw: float) -> float:
    """Vp = Av fyw / sqrt(3), Av = d tw."""
    return d * tw * fyw / SQ3


def kv(c: float, d: float) -> float:
    if c <= 0:
        return 5.35
    r = c / d
    return 4 + 5.35 / r ** 2 if r < 1 else 5.35 + 4 / r ** 2


def shear_post_critical(d: float, tw: float, fyw: float, c: float, E: float, nu: float) -> dict:
    k = kv(c, d)
    tau_cre = k * math.pi ** 2 * E / (12 * (1 - nu ** 2) * (d / tw) ** 2)
    lam = math.sqrt(fyw / (SQ3 * tau_cre))
    if lam <= 0.8:
        tau_b = fyw / SQ3
    elif lam < 1.2:
        tau_b = (1 - 0.8 * (lam - 0.8)) * fyw / SQ3
    else:
        tau_b = fyw / (SQ3 * lam ** 2)
    return {"Kv": k, "tau_cre": tau_cre, "lam_w": lam, "tau_b": tau_b, "Vcr": d * tw * tau_b}


def flange_mfr(bf: float, tf: float, fyf: float, Nf: float, gamma_m0: float) -> float:
    """Reduced plastic moment of a flange plate, IRC:24 cl. 509.4.2.2(b)."""
    v = 0.25 * bf * tf ** 2 * fyf * (1 - (Nf / (bf * tf * fyf / gamma_m0)) ** 2)
    return max(v, 0.0)


def tension_field(d: float, tw: float, fyw: float, c: float, tau_b: float,
                  mfr_c: float, mfr_t: float) -> dict:
    phi = math.atan((d / c) / 1.5)
    psi = 1.5 * tau_b * math.sin(2 * phi)
    fv = math.sqrt(fyw ** 2 - 3 * tau_b ** 2 + psi ** 2) - psi
    sc = min(2 / math.sin(phi) * math.sqrt(mfr_c / (fyw * tw)), c)
    st = min(2 / math.sin(phi) * math.sqrt(mfr_t / (fyw * tw)), c)
    wtf = d * math.cos(phi) - (c - sc - st) * math.sin(phi)
    vtf = d * tw * tau_b + 0.9 * wtf * tw * fv * math.sin(phi)
    return {"phi_deg": math.degrees(phi), "psi": psi, "fv": fv, "sc": sc, "st": st, "wtf": wtf,
            "Vtf": min(vtf, shear_plastic(d, tw, fyw))}


# ---------------------------------------------------------------- lateral torsional buckling (IRC:24 cl. 509.2.2, Annex C)
def mcr_general(E: float, G: float, Iy: float, Iw: float, It: float, L: float,
                K: float, Kw: float, c1: float, c2: float, c3: float, yg: float, yj: float) -> float:
    a = math.pi ** 2 * E * Iy / (K * L) ** 2
    t = c2 * yg - c3 * yj
    return c1 * a * (math.sqrt((K / Kw) ** 2 * Iw / Iy + G * It * (K * L) ** 2 / (math.pi ** 2 * E * Iy) + t ** 2) - t)


def i_girder_ltb_props(b1, t1, b2, t2, d_web, tw, yt):
    """Iy, Iw, It, yg, yj for a mono-symmetric I (IRC:24 Annex C.1.2; yg, yj as IRC:SP:120 worked example)."""
    dprime = d_web + t1 / 2 + t2 / 2
    alpha = 1 / (1 + (b1 / b2) ** 3 * (t1 / t2))
    yg = yt - t1 / 2 - alpha * dprime
    ifc, ift = t1 * b1 ** 3 / 12, t2 * b2 ** 3 / 12
    bf = ifc / (ifc + ift)
    yj = (0.8 if bf > 0.5 else 1.0) * (2 * bf - 1) * dprime / 2
    It = (b1 * t1 ** 3 + d_web * tw ** 3 + b2 * t2 ** 3) / 3
    Iy = ifc + ift + d_web * tw ** 3 / 12
    Iw = (1 - bf) * bf * Iy * dprime ** 2
    return {"dprime": dprime, "alpha": alpha, "yg": yg, "beta_f": bf, "yj": yj, "It": It, "Iy": Iy, "Iw": Iw}


def ltb_strength(beta_b: float, Zp: float, fy: float, Mcr: float, welded: bool, gamma_m0: float) -> dict:
    lam = math.sqrt(beta_b * Zp * fy / Mcr)
    a = 0.49 if welded else 0.21
    phi = 0.5 * (1 + a * (lam - 0.2) + lam ** 2)
    # IRC:24 cl. 509.2.2(c): LTB need not be checked when λLT < 0.4
    chi = 1.0 if lam < 0.4 else min(1 / (phi + math.sqrt(phi ** 2 - lam ** 2)), 1.0)
    fbd = chi * fy / gamma_m0
    return {"lam_LT": lam, "alpha_LT": a, "phi_LT": phi, "chi_LT": chi, "fbd": fbd, "Md": beta_b * Zp * fbd}


# ---------------------------------------------------------------- composite plastic moment (IRC:22 Annex I, Table I.1)
def composite_mp(As: float, Af: float, beff: float, ds: float, bf: float, tf: float, tw: float,
                 dc: float, fy: float, fck: float, gamma_m: float, gamma_c: float, alpha_cc: float) -> dict:
    eta = 1.0 if fck < 60 else 1 - (fck - 60) / 250
    lam = 0.8 if fck < 60 else 0.8 - (fck - 60) / 500
    a = (fy / gamma_m) / (alpha_cc / gamma_c * eta * lam * fck)
    if beff * ds > a * As:
        case = 1
        xu = a * As / beff
        Mp = As * fy * (dc + 0.5 * ds - lam * xu / 2) / gamma_m
    elif a * As < beff * ds + 2 * a * Af:
        case = 2
        xu = ds + (a * As - beff * ds) / (2 * bf * a)
        Mp = fy / gamma_m * (As * (dc + 0.5 * ds * (1 - lam)) - bf * (xu - ds) * (xu + (1 - lam) * ds))
    else:
        case = 3
        xu = ds + tf + (a * (As - 2 * Af) - beff * ds) / (2 * a * tw)
        Mp = fy / gamma_m * (As * (dc + 0.5 * ds * (1 - lam)) - 2 * Af * (0.5 * tf + (1 - lam / 2) * ds)
                             - tw * (xu - ds - tf) * (xu + (1 - lam) * ds + tf))
    return {"case": case, "a": a, "eta": eta, "lam": lam, "xu": xu, "Mp": Mp}


def plastic_modulus(rects) -> float:
    """Zp of a steel section made of rectangles (b, h, yc): first moment about the equal-area axis."""
    A = sum(r.b * r.h for r in rects)
    lo, hi = min(r.yc - r.h / 2 for r in rects), max(r.yc + r.h / 2 for r in rects)
    for _ in range(100):
        y = (lo + hi) / 2
        below = sum(r.b * max(0.0, min(r.h, y - (r.yc - r.h / 2))) for r in rects)
        lo, hi = (y, hi) if below < A / 2 else (lo, y)
    y = (lo + hi) / 2
    zp = 0.0
    for r in rects:
        y0, y1 = r.yc - r.h / 2, r.yc + r.h / 2
        if y1 <= y:
            zp += r.b * r.h * (y - r.yc)
        elif y0 >= y:
            zp += r.b * r.h * (r.yc - y)
        else:
            zp += r.b * ((y - y0) ** 2 + (y1 - y) ** 2) / 2
    return zp


# ---------------------------------------------------------------- columns (IRC:24 cl. 505)
def fcd(fy: float, KL_r: float, E: float, alpha: float, gamma_m0: float) -> float:
    lam = math.sqrt(fy * KL_r ** 2 / (math.pi ** 2 * E))
    phi = 0.5 * (1 + alpha * (lam - 0.2) + lam ** 2)
    chi = min(1 / (phi + math.sqrt(phi ** 2 - lam ** 2)), 1.0)
    return chi * fy / gamma_m0


# ---------------------------------------------------------------- fatigue (IRC:22 cl. 605)
def fatigue_normal_strength(ffn: float, nsc: float) -> float:
    return ffn * (5e6 / nsc) ** (1 / 3) if nsc <= 5e6 else ffn * (5e6 / nsc) ** (1 / 5)


def fatigue_shear_strength(tfn: float, nsc: float) -> float:
    return tfn * (5e6 / nsc) ** (1 / 5)


def mu_r(tp: float) -> float:
    return min((25 / tp) ** 0.25, 1.0) if tp > 25 else 1.0
