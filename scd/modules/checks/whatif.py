"""Why a check fails, in plain words, and what would make it pass (Viraj, v0.12).

`explain(rec)` turns a failing record into a sentence or two: what is demanded, what is allowed and what drives it.
`options(project, module, location)` tries a few practical changes one at a time (one more bolt row, a thicker plate,
the next bolt size...), re-runs the checks on a copy of the project and reports the new worst ratio of that module
at that location, and how many checks fail anywhere after the change. `apply(project, ...)` makes one of them real.
"""
from __future__ import annotations

import copy
from typing import Callable

from scd.core.records import CalcRecord, Verdict

BOLT_SIZES = (16.0, 20.0, 22.0, 24.0, 27.0, 30.0)


def _v(rec: CalcRecord, k: str, default=None):
    v = rec.values.get(k)
    return v[0] if isinstance(v, tuple) else (v if v is not None else default)


def _f(x: float, d: int = 0) -> str:
    return f"{x:,.{d}f}"


def explain(rec: CalcRecord) -> str:
    """Plain-language reason for a NOT OK (or WARNING) record."""
    u = rec.utilisation or 0.0
    R, L, unit = rec.result, rec.limit, rec.unit or ""
    over = f"{(u - 1) * 100:.0f} %" if u > 1 else ""
    key = rec.key
    if "_web_" in key and "Fb" in (rec.formula or ""):
        V, n = _v(rec, "V", 0.0), _v(rec, "bolts each side", 1)
        Mw, h, vert, bv = _v(rec, "Mw total", 0.0), _v(rec, "horizontal", 0.0), _v(rec, "vertical", 0.0), _v(rec, "bolt value", L)
        share = h / R * 100 if R else 0
        return (f"The corner bolt of the web splice is the most loaded: it is farthest from the centre of the bolt group "
                f"(x {_f(_v(rec, 'x max', 0))} mm, y {_f(_v(rec, 'y max', 0))} mm). It carries the shear share V/n = "
                f"{_f(V, 0)}/{n} plus the web moment Mw = {_f(Mw)} kNm as a couple: {_f(h, 1)} kN horizontal and "
                f"{_f(vert, 1)} kN vertical in all, so Fb = {_f(R, 1)} kN against the slip resistance of one bolt "
                f"{_f(bv, 1)} kN ({over} over). The moment part is {share:.0f} % of the force, so the cure is a bigger "
                f"Σr² (more rows down the web or another column) or a stronger bolt.")
    if key.endswith(("_sls", "_uls", "_con")) and "bolts" in rec.title.lower():
        return (f"The flange force needs more bolt capacity than provided: {_f(R, 0)} {unit} against {_f(L, 0)} {unit} "
                f"({over} over). {rec.note} Add rows along the span, bolts across, or use a larger / stronger bolt.").strip()
    if key.endswith("flex_construction"):
        return (f"In the construction stage the bare steel girder (no composite slab yet) carries M = {_f(R)} kNm, but "
                f"lateral-torsional buckling of the compression flange limits it to Md,LT = {_f(L)} kNm ({over} over). "
                f"Shorten the unbraced length (cross frames or temporary bracing closer), widen or thicken the top "
                f"flange, or pour the deck in stages to lower the wet-concrete moment.")
    if key.startswith("st_") and key.endswith("_v"):
        return (f"Each stopper takes γ Fh / n = {_f(R)} kN of seismic force, more than the shear capacity of its web "
                f"{_f(L)} kN ({over} over). Use more stoppers, a deeper or thicker stopper web.")
    if "weld" in key:
        return (f"The weld stress {_f(R, 1)} {unit} is above the design strength {_f(L, 1)} {unit} ({over} over). "
                f"Increase the weld size or the weld length.")
    if L is None:
        return rec.note or ""
    word = "at least" if "≥" in (rec.formula or "") else "at most"
    return (f"{rec.title}: the value is {_f(R, 2 if abs(R) < 10 else 0)} {unit}, it must be {word} "
            f"{_f(L, 2 if abs(L) < 10 else 0)} {unit}{f' ({over} over)' if over else ''}. {rec.note}").strip()


# ---------------- options ----------------
Option = tuple[str, str, Callable]          # id, label, mutate(project)


def _chk(field: str, fn: Callable[[float], float]) -> Callable:
    def m(p):
        setattr(p.checks, field, type(getattr(p.checks, field))(fn(getattr(p.checks, field))))
    return m


def _sec(section: str, part: str, attr: str, fn: Callable[[float], float]) -> Callable:
    def m(p):
        g = p.sections[section]
        if part == "web":
            setattr(g, attr, fn(getattr(g, attr)))
        else:
            pl = getattr(g, part)[0]
            setattr(pl, attr, fn(getattr(pl, attr)))
    return m


def _splice_set(project, location: str) -> int:
    from .splice import splice_set
    names = [l.name for l in project.forces.locations if l.section in project.sections and l.role == "splice"]
    return splice_set(names.index(location)) if location in names else 1


def _next_bolt(d: float) -> float | None:
    bigger = [x for x in BOLT_SIZES if x > d + 0.1]
    return bigger[0] if bigger else None


def candidates(project, module: str, location: str) -> list[Option]:
    c = project.checks
    loc = next((l for l in project.forces.locations if l.name == location), None)
    sec = loc.section if loc else None
    out: list[Option] = []
    if module in ("splice", "tension_flange"):
        k = _splice_set(project, location)
        pre, nm = f"s{k}_", "I" if k == 1 else "II"
        out += [(f"{pre}web_nr+1", f"Splice {nm} web: one more bolt row ({int(getattr(c, pre + 'web_nr')) + 1} rows)", _chk(pre + "web_nr", lambda v: v + 1)),
                (f"{pre}web_nr+2", f"Splice {nm} web: two more bolt rows ({int(getattr(c, pre + 'web_nr')) + 2} rows)", _chk(pre + "web_nr", lambda v: v + 2)),
                (f"{pre}web_nc+1", f"Splice {nm} web: one more bolt column each side ({int(getattr(c, pre + 'web_nc')) + 1})", _chk(pre + "web_nc", lambda v: v + 1))]
        for part, pn in (("top", "top flange"), ("bot", "bottom flange")):
            out += [(f"{pre}{part}_nl+1", f"Splice {nm} {pn}: one more bolt row along the span ({int(getattr(c, f'{pre}{part}_nl')) + 1})", _chk(f"{pre}{part}_nl", lambda v: v + 1)),
                    (f"{pre}{part}_tp+4", f"Splice {nm} {pn}: cover plates 4 mm thicker ({getattr(c, f'{pre}{part}_tp') + 4:.0f} mm)", _chk(f"{pre}{part}_tp", lambda v: v + 4))]
        nb = _next_bolt(c.bolt_d)
        if nb:
            out.append(("bolt_d+", f"All splices: bolts M{nb:.0f} instead of M{c.bolt_d:.0f}", _chk("bolt_d", lambda v, nb=nb: nb)))
        if c.bolt_fub < 1000:
            out.append(("bolt_fub", "All splices: grade 10.9 bolts", _chk("bolt_fub", lambda v: 1000.0)))
        if c.slip_mu < 0.5:
            out.append(("slip_mu", "All splices: slip factor 0.50 (blast cleaned, no paint at the faying faces; confirm with IS 800 Table 20)", _chk("slip_mu", lambda v: 0.5)))
    if module in ("uls_flexure", "tension_flange", "sls", "fatigue") and sec:
        out += [("bot_t+5", f"Section {sec}: bottom flange 5 mm thicker", _sec(sec, "bottom", "t", lambda v: v + 5)),
                ("bot_t+10", f"Section {sec}: bottom flange 10 mm thicker", _sec(sec, "bottom", "t", lambda v: v + 10)),
                ("top_t+5", f"Section {sec}: top flange 5 mm thicker", _sec(sec, "top", "t", lambda v: v + 5)),
                ("top_b+100", f"Section {sec}: top flange 100 mm wider", _sec(sec, "top", "b", lambda v: v + 100)),
                ("L_LT", f"Construction: unbraced length {c.L_LT * 0.75 / 1000:.1f} m instead of {c.L_LT / 1000:.1f} m (bracing closer)", _chk("L_LT", lambda v: v * 0.75))]
    if module in ("uls_shear", "stiffeners") and sec:
        out += [("web_t+2", f"Section {sec}: web 2 mm thicker", _sec(sec, "web", "web_t", lambda v: v + 2)),
                ("stiff_c", f"Intermediate stiffeners at {c.stiffener_spacing * 0.75:.0f} mm instead of {c.stiffener_spacing:.0f} mm", _chk("stiffener_spacing", lambda v: v * 0.75))]
    if module == "welds":
        out += [("weld_top+2", f"Top flange weld {c.weld_top + 2:.0f} mm", _chk("weld_top", lambda v: v + 2)),
                ("weld_bot+2", f"Bottom flange weld {c.weld_bot + 2:.0f} mm", _chk("weld_bot", lambda v: v + 2))]
    if module == "shear_studs":
        out += [("studs+1", f"{int(c.studs_per_row) + 1} studs per row", _chk("studs_per_row", lambda v: v + 1)),
                ("sp_end", f"Studs at {c.stud_spacing_end - 25:.0f} mm in the end zone", _chk("stud_spacing_end", lambda v: v - 25))]
    if module == "seismic_stopper":
        out += [("st_n_long+2", f"{int(c.st_n_long) + 2} longitudinal stoppers", _chk("st_n_long", lambda v: v + 2)),
                ("st_l_tw+5", f"Longitudinal stopper web {c.st_l_tw + 5:.0f} mm", _chk("st_l_tw", lambda v: v + 5)),
                ("st_weld+2", f"Stopper weld {c.st_weld + 2:.0f} mm", _chk("st_weld", lambda v: v + 2)),
                ("st_t_L+200", f"Transverse stopper base {c.st_t_L + 200:.0f} mm long", _chk("st_t_L", lambda v: v + 200))]
    return out


def _score(res, module: str, location: str, key: str | None = None) -> tuple[float | None, bool, int, float | None]:
    recs = res.results.get(module, {}).get(location, [])
    target = next((r.utilisation for r in recs if r.key == key), None) if key else None
    judged = [r for r in recs if r.verdict in (Verdict.OK, Verdict.NOT_OK)]
    worst = max((r.utilisation or 0 for r in judged), default=None)
    ok = not any(r.verdict is Verdict.NOT_OK for r in recs)
    fails = sum(1 for mk, by in res.results.items() for loc, rs in by.items() for r in rs
                if r.verdict is Verdict.NOT_OK and not (mk == module and loc == location))      # failures elsewhere
    return worst, ok, fails, target


def options(project, module: str, location: str, limit: int = 6) -> list[dict]:
    """Each candidate change evaluated on a copy of the project; the ones that help, best first."""
    from .runner import run_checks
    base = run_checks(project)
    bad = [r for r in base.results.get(module, {}).get(location, []) if r.verdict is Verdict.NOT_OK]
    key = max(bad, key=lambda r: r.utilisation or 0).key if bad else None
    base_w, _, base_fails, _ = _score(base, module, location, key)
    out = []
    for oid, label, mut in candidates(project, module, location):
        p = copy.deepcopy(project)
        try:
            mut(p)
            if p.checks.validate():
                continue
            w, ok, fails, tgt = _score(run_checks(p), module, location, key)
        except Exception:  # noqa: BLE001 - an option that cannot be evaluated is left out
            continue
        if w is None or base_w is None or w >= base_w - 1e-4:
            continue
        out.append({"id": oid, "label": label, "ratio": w, "check_ratio": tgt, "passes": ok, "fails_elsewhere": fails,
                    "other_change": fails - base_fails})
    out.sort(key=lambda o: (not o["passes"], o["other_change"] > 0, o["ratio"]))
    return out[:limit]


def apply(project, module: str, location: str, option_id: str) -> bool:
    for oid, _, mut in candidates(project, module, location):
        if oid == option_id:
            mut(project)
            return True
    return False


def apply_all(project, module: str, location: str, ids: list[str] | None = None) -> list[str]:
    """Apply the listed changes at once (Viraj v0.17). Only the options shown in the list (``ids``, or the ones
    ``options`` returns), and only those that cause no new failure elsewhere (device QA v0.17.0). Options on the
    same input (ids sharing the part before '+', e.g. bot_t+5 / bot_t+10) are alternatives: only the larger,
    listed last among the candidates, is applied. Returns the option ids applied."""
    if ids is None:
        ids = [o["id"] for o in options(project, module, location) if o["other_change"] <= 0]
    want = set(ids)
    chosen: dict[str, tuple[str, Callable]] = {}
    for oid, _, mut in candidates(project, module, location):
        if oid in want:
            chosen[oid.split("+")[0]] = (oid, mut)        # later (larger) step replaces the earlier one
    for _, mut in chosen.values():
        mut(project)
    return [oid for oid, _ in chosen.values()]
