"""Runs Modules 4 to 15: per force location, then the components that are not tied to a location."""
from __future__ import annotations

from dataclasses import dataclass, field

from scd.core.records import CalcRecord, Verdict
from scd.materials.is2062 import flange_fy, fy as fy_of

from . import MODULES
from .connectors import is_end_zone, run_connectors
from .context import build_ctx
from .locations import applies
from .fatigue import run_fatigue
from .sls import run_sls
from .stiffeners import run_bearing, run_intermediate, run_web_thickness
from .uls import run_flexure, run_shear, shear_strength
from .welds import run_welds
from .bracing import NAME as BRACING, run_bracing
from .cross_girder import NAME as CROSS_GIRDER, run_cross_girder
from .splice import is_splice, run_splice, splice_set
from .stopper import run_stoppers
from .tension_flange import run_tension_flange

ORDER = [m.key for m in MODULES]


@dataclass
class ChecksResult:
    locations: list[str]
    results: dict[str, dict[str, list[CalcRecord]]] = field(default_factory=dict)   # module -> location -> records
    errors: list[str] = field(default_factory=list)
    components: list[str] = field(default_factory=list)   # result keys that are not force locations
    roles: dict[str, str] = field(default_factory=dict)    # location -> end / mid / splice / other

    def summary(self) -> list[dict]:
        """Worst utilisation per module and location."""
        out = []
        for mk in ORDER:
            for loc, recs in self.results.get(mk, {}).items():
                checks = [r for r in recs if r.verdict in (Verdict.OK, Verdict.NOT_OK, Verdict.WARN)]
                if not checks:
                    continue
                worst = max(checks, key=lambda r: (r.verdict is Verdict.NOT_OK, r.utilisation or 0))
                verdict = (Verdict.NOT_OK if any(r.verdict is Verdict.NOT_OK for r in checks)
                           else Verdict.WARN if any(r.verdict is Verdict.WARN for r in checks) else Verdict.OK)
                out.append({"module": mk, "location": loc, "title": worst.title, "utilisation": worst.utilisation,
                            "verdict": verdict.value, "clause": worst.clause})
        return out


def _support_location(locs):
    for loc in locs:
        if loc.role == "end":
            return loc
    return locs[0]


def _deflection_location(locs):
    for loc in locs:
        if loc.role == "mid":
            return loc
    return max(locs, key=lambda l: max((abs(l.design_row(r).My) for r in l.combos.get("Rare", [])), default=0.0))


def run_checks(project) -> ChecksResult:
    f = project.forces
    locs = [l for l in f.locations if l.section in project.sections]
    res = ChecksResult([l.name for l in locs], {k: {} for k in ORDER},
                       components=[CROSS_GIRDER, BRACING, "Longitudinal stoppers", "Transverse stoppers"])
    if not locs:
        res.errors.append("Add at least one force location in Design Forces.")
        return res
    res.roles = {l.name: l.role for l in locs}
    inp = project.checks
    sup, dfl = _support_location(locs), _deflection_location(locs)
    splices = [l for l in locs if l.role == "splice"]
    reaction = inp.support_reaction or max(
        (abs(l.design_row(r).Vz) for l in locs for t in ("ULS", "Seismic") for r in l.combos.get(t, [])), default=0.0)
    for loc in locs:
        try:
            ctx = build_ctx(loc, f, project.sections[loc.section], project.deck, project.design, inp)
            on = lambda mk: applies(mk, loc.role)
            if on("uls_shear"):
                res.results["uls_shear"][loc.name] = run_shear(ctx)
            if on("uls_flexure"):
                res.results["uls_flexure"][loc.name] = run_flexure(ctx)
            if on("sls") or loc is dfl:
                res.results["sls"][loc.name] = run_sls(ctx, deflection=loc is dfl)
            if on("fatigue"):
                res.results["fatigue"][loc.name] = run_fatigue(ctx)
            if on("shear_studs"):
                res.results["shear_studs"][loc.name] = run_connectors(ctx)
            if on("stiffeners") or loc is sup:
                st = run_web_thickness(ctx) + run_intermediate(ctx, shear_strength(ctx))
                if loc is sup:
                    st += run_bearing(ctx, reaction)
                res.results["stiffeners"][loc.name] = st
            if on("welds"):
                res.results["welds"][loc.name] = run_welds(ctx)
            if on("splice") and loc in splices:
                k = splice_set(splices.index(loc))
                res.results["splice"][loc.name] = run_splice(ctx, k)
                res.results["tension_flange"][loc.name] = run_tension_flange(ctx, k, project.design)
        except (ValueError, ZeroDivisionError) as e:
            res.errors.append(f"{loc.name}: {e}")
    grade = next(iter(project.sections.values())).grade
    try:
        res.results["cross_girder"][CROSS_GIRDER] = run_cross_girder(inp, project.design, grade)
    except (ValueError, ZeroDivisionError) as e:
        res.errors.append(f"{CROSS_GIRDER}: {e}")
    try:
        g = project.sections[dfl.section]
        res.results["bracing"][BRACING] = run_bracing(inp, project.design, sum(p.b * p.t for p in g.top),
                                                      flange_fy(g.grade, g.top))
    except (ValueError, ZeroDivisionError) as e:
        res.errors.append(f"{BRACING}: {e}")
    try:
        res.results["seismic_stopper"].update(run_stoppers(inp, project.design, grade))
    except (ValueError, ZeroDivisionError) as e:
        res.errors.append(f"Seismic stoppers: {e}")
    return res


__all__ = ["run_checks", "ChecksResult", "ORDER", "is_end_zone"]
