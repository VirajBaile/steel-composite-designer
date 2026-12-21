"""One open project and everything the window can do with it. Every method returns JSON-ready data."""
from __future__ import annotations

import copy
import math
import dataclasses
from scd.modules.forces.pp83 import placeholder_forces
from pathlib import Path

from scd import APP_NAME, __version__
from scd.core.records import CalcRecord
from scd.core.symbols import describe
from scd.core import symfmt
from scd.materials import concrete, is2062
from scd.modules.design_data import MODULE as DD_MODULE
from scd.modules.design_data.calcs import run_design_data
from scd.modules.design_data.fields import GROUPS
from scd.modules.design_data import layout as LY
from scd.modules.section_properties import MODULE as SP_MODULE
from scd.modules.section_properties.classification import classify_section
from scd.modules.section_properties.runner import SectionReport, run_section_calcs
from scd.modules.section_properties.stages import steel_props
from scd.modules.checks.basis import BASIS, TO_CONFIRM
from scd.modules.checks import MODULES as CHECK_MODULES
from scd.modules.checks.inputs import GROUPS as CHECK_GROUPS, CheckInputs
from scd.modules.checks import whatif
from scd.modules.checks.runner import run_checks
from scd.modules.forces import MODULE as FO_MODULE
from scd.modules.forces.excel import read_workbook, write_workbook
from scd.modules.forces.model import forces_from_dict
from scd.project import io
from scd.project.model import Project, ProjectInfo

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "pp83_84a.sbd"

PLANNED: list[tuple[str, str]] = []   # every planned module of the I-girder is built (v0.8.0)


def _forces_empty(f) -> bool:
    rows = [r for l in f.locations for t in l.combos for r in l.combos[t]] + [r for l in f.locations for r in (l.perm_steel, l.perm_long)]
    return not any(getattr(r, c) for r in rows for c in ("N", "Vy", "Vz", "Mx", "My", "Mz"))


def _fin(x):
    """JSON has no Infinity or NaN: send null instead."""
    return x if not isinstance(x, float) or math.isfinite(x) else None


def _flow() -> list:
    from scd.modules.checks.flow import design_flow
    return design_flow()


def _chips(clause: str) -> list:
    try:
        from scd.knowledge.codes import chips
        return chips(clause or "")
    except Exception:  # noqa: BLE001 - a citation the graph cannot parse never breaks the results page
        return []


def _links(h: str, clause: str = "") -> str:
    try:
        from scd.knowledge.codes import linkify
        first = (clause or "").split(" ")[0] or None
        return linkify(h, first)
    except Exception:  # noqa: BLE001
        return h


def record_dict(r: CalcRecord, module: str = "") -> dict:
    return {"key": r.key, "title": r.title, "clause": r.clause, "formula": r.formula,
            "values": [[k, _fin(v), u] for k, (v, u) in r.values.items()], "result": _fin(r.result), "unit": r.unit,
            "limit": _fin(r.limit), "verdict": r.verdict.value, "note": r.note, "basis": r.basis,
            "utilisation": _fin(r.utilisation),
            "desc": {k: describe(k, module) for k in r.values},
            "steps": [{"sym": st.sym, "formula": st.formula, "subst": st.subst, "value": _fin(st.value) if st.value is not None else None,
                       "unit": st.unit, "desc": st.desc, "text": st.text} for st in r.steps],
            "table": r.table, "sketch": r.sketch, "syms": list(r.syms()),
            "sample": symfmt.sample(r, module), "flines": symfmt.formula_lines(r),
            "titleh": symfmt.text(r.title), "basish": _links(symfmt.text(r.basis), r.clause) if r.basis else "",
            "cites": _chips(r.clause), "noteh": symfmt.text(r.note) if r.note else "",
            "symh": {k: symfmt.sub(symfmt.esc(k), {t for t in k.replace("/", " ").split() if t not in symfmt.WORDS and not symfmt._plain_word(t)} | symfmt.COMMON) for k in list(r.values) + [st.sym for st in r.steps if st.sym] + list(r.syms())}}


def _girder_from(d: dict):
    return io._girder(copy.deepcopy(d))


class Session:
    def __init__(self):
        self.project = Project.default()
        self.path: Path | None = None
        self.dirty = False
        self.last_run: dict | None = None
        self.forces_note = ""

    # ----- reading
    def meta(self) -> dict:
        mods = [{"key": m.key, "name": m.name, "number": i, "version": m.version, "status": m.status.value,
                 "codes": list(m.codes), "ready": True}
                for i, m in enumerate((DD_MODULE, SP_MODULE, FO_MODULE) + CHECK_MODULES, 1)]
        mods += [{"key": k, "name": n, "number": i, "status": "Planned", "ready": False, "codes": []}
                 for i, (k, n) in enumerate(PLANNED, 4 + len(CHECK_MODULES))]
        from scd.modules.checks.help import help_for
        from scd.core.code_values import picks_for_ui, C123, C123_SOURCE
        check_groups = [{"title": t, "fields": [{"name": n, "label": lab, "unit": u, "factor": f, "decimals": dec,
                                                 "help": help_for(n)}
                                                for n, lab, u, f, dec in rows]} for t, rows in CHECK_GROUPS]
        groups = [{"title": t, "fields": [{"name": n, "label": lab, "unit": u, "factor": f, "decimals": dec,
                                           "max": mx} for n, lab, u, f, dec, mx in rows]} for t, rows in GROUPS]
        basis = {"items": [dataclasses.asdict(b) for b in BASIS], "confirm": list(TO_CONFIRM)}
        return {"app": APP_NAME, "version": __version__, "modules": mods, "groups": groups, "check_groups": check_groups,
                "basis": basis, "flow": _flow(), "picks": picks_for_ui(),
                "c123": {"source": C123_SOURCE, "cases": [list(c) for c in C123]},
                "concrete_grades": concrete.GRADES, "steel_grades": list(is2062.GRADES)}

    def state(self) -> dict:
        p = self.project
        return {"project": {"info": dataclasses.asdict(p.info),
                            "sections": {k: dataclasses.asdict(g) for k, g in p.sections.items()},
                            "design": dataclasses.asdict(p.design), "girder": p.girder,
                            "forces": p.forces.to_dict(), "checks": p.checks.to_dict(),
                            "layout": dataclasses.asdict(p.layout)},
                "bridge": self._bridge(),
                "deck": dataclasses.asdict(p.deck), "derived": self._derived(),
                "previews": {k: self._preview(g) for k, g in p.sections.items()},
                "moduli": {k: self._moduli(k, g) for k, g in p.sections.items()},
                "forces_warnings": p.forces.warnings(), "forces_note": self.forces_note,
                "path": str(self.path) if self.path else None, "dirty": self.dirty,
                "results": self.last_run}

    def _bridge(self) -> dict:
        p = self.project
        errs = p.layout.validate(p.sections, p.design.bearing_to_end, p.design.n_girders, self._plate_half(p.layout))
        out = {"errors": errs, "diffs": LY.differences(p.layout, p.design, p.checks)}
        if errs or p.design.validate():
            return {**out, "plan": None, "components": [], "spec": None}
        from scd.modules.design_data.bridge3d import bridge_spec
        return {**out, "plan": LY.girder_plan(p), "components": LY.components(p), "spec": bridge_spec(p)}

    def _plate_half(self, lay) -> list[float]:
        """Half the longest cover plate of each splice (Splice I or II by position), for the splice-on-taper check."""
        from scd.modules.checks.splice import flange_plates
        from scd.modules.design_data.bridge3d import splice_type
        p = self.project
        sup = lay.support_x(p.design.bearing_to_end)
        span = max(lay.spans) if lay.spans and min(lay.spans) > 0 else 1.0
        tw = next(iter(p.sections.values())).web_t
        out = []
        for x in lay.splices:
            k = splice_type(x, sup, span)
            out.append(max(flange_plates(p.checks, k, s, tw)["L"] for s in ("top", "bot")) / 2)
        return out

    def set_layout(self, layout: dict) -> dict:
        p = self.project
        try:
            lay = LY.layout_from_dict(layout)
        except (ValueError, TypeError, KeyError) as e:
            return {"errors": [f"Check the layout: {e}"], "bridge": self._bridge()}
        errs = lay.validate(p.sections, p.design.bearing_to_end, p.design.n_girders, self._plate_half(lay))
        if errs:
            return {"errors": errs, "bridge": {**self._bridge(), "errors": errs}}
        if lay != p.layout:
            if lay.spans != p.layout.spans:      # pier c/c follows the bearing c/c (v0.13.2)
                p.design.span_total = sum(lay.spans) + 2 * p.design.bearing_to_ej
                if lay.span_type == "simple":    # Lo = full girder length (Viraj, v0.13.6); continuous: left as typed
                    p.design.span_eff = lay.girder_length(p.design.bearing_to_end)
            p.layout = lay
            self._changed()
        return {"errors": [], "bridge": self._bridge()}

    def sync_layout(self) -> dict:
        p = self.project
        c = LY.sync_to_checks(p.layout, p.design, p.checks)
        if c != p.checks:
            p.checks = c
            self._changed()
        return {"errors": [], "bridge": self._bridge()}

    def _bf_top(self) -> float:
        return next(iter(self.project.sections.values())).top[0].b

    def _derived(self) -> list[dict]:
        if self.project.design.validate():
            return []
        return [record_dict(r) for r in run_design_data(self.project.design, self._bf_top(), self.project.layout).records]

    def _preview(self, g) -> dict:
        if g.validate():
            return {}
        cls, _ = classify_section(g, composite=False)
        sp = steel_props(g)
        return {"class": cls.label, "depth": g.depth, "A": sp.A, "I": sp.I, "yna": sp.yna,
                "mass": sp.A * 1e-6 * 7850}

    def _web_loc(self, name: str, g):
        """(location, fcw/fyw) that sets this section's effective web: a location using the section where ULS flexure
        runs (not a splice), with the largest factored construction moment. At yield (default) the ratio is 1.0 at
        every location. Used so the Section properties page, Results and the PDF show the strip the checks use."""
        from scd.modules.checks.context import web_stress_ratio
        from scd.modules.section_properties.stages import steel_props as _sp
        p = self.project
        locs = p.forces.locations
        mine = [l for l in locs if l.section == name]
        pool = [l for l in mine if l.role != "splice"] or mine
        if not pool:
            return (locs[0] if locs else None), 1.0
        mode = getattr(p.design, "web_stress", "yield")
        if mode != "actual" or g.validate():
            return pool[0], 1.0
        gross = _sp(g)
        with_c = [l for l in pool if any(r.My for r in l.combos.get("Construction", []))] or pool
        best = max(with_c, key=lambda l: web_stress_ratio(l, g, gross, mode))
        return best, web_stress_ratio(best, g, gross, mode)

    def _moduli(self, name: str, g) -> dict:
        """Zp, Ze and the elastic properties of one section, gross and as the ULS checks use them (Viraj 2026-12-21:
        Excel and app Zp/Ze differ). Live: needs no Run."""
        if g.validate():
            return {}
        from scd.modules.checks import formulas as F
        from scd.modules.checks.context import build_ctx
        from scd.modules.checks.uls import steel_bending, steel_effective
        from scd.modules.section_properties.stages import composite_props, steel_rects
        p = self.project
        try:
            loc = self._web_loc(name, g)[0]
            if loc is None:
                return {}
            ctx = build_ctx(loc, p.forces, g, p.deck, p.design, p.checks)
            sb = steel_bending(ctx)
        except Exception as e:      # an input that the checks cannot use yet: say so on the page
            return {"error": str(e)}

        def el(sp):
            return {"A": sp.A, "I": sp.I, "ybot": sp.ybot, "ytop": sp.ytop_girder, "Ztop": sp.Ztop_girder,
                    "Zbot": sp.Zbot, "Ze": min(sp.Ztop_girder, sp.Zbot), "Ztop_deck": sp.Ztop_deck}
        gross = el(ctx.steel_gross)
        gross["Zp"] = F.plastic_modulus(steel_rects(g))
        g_eff, eff_sp, _, trim = steel_effective(ctx)
        eff = el(eff_sp)
        eff["Zp"] = sb["Zp"]
        semi = sb["beta"] < 1.0
        fy, gm0 = sb["fy"], p.checks.gamma_m0
        md = lambda zp, ze, beta: min(beta * zp * fy / gm0, 1.2 * ze * fy / gm0) / 1e6
        gross["beta"] = gross["Ze"] / gross["Zp"] if semi else 1.0
        eff["beta"] = sb["beta"]
        gross["Md"], eff["Md"] = md(gross["Zp"], gross["Ze"], gross["beta"]), sb["Md"] / 1e6
        return {"location": loc.name, "class": sb["cls"].label, "web_method": p.design.web_method, "web_ratio": ctx.web_ratio, "semi": semi, "fy": fy, "gamma_m0": gm0,
                "hole": list(ctx.hole) if ctx.hole else None, "trim": trim,
                "gross": gross, "effective": eff,
                "short": el(ctx.short), "long": el(ctx.long), "m_short": ctx.m_short, "m_long": ctx.m_long,
                # original (gross) composite, for the Original | Revised sheet-3 table (Viraj 2026-12-21)
                "short_gross": el(composite_props(g, p.deck, ctx.m_short, None)),
                "long_gross": el(composite_props(g, p.deck, ctx.m_long, None)),
                "revised": bool(ctx.hole) or trim is not None,
                "plates_eff": {"bt": g_eff.top[0].b, "At": sum(q.b * q.t for q in g_eff.top),
                               "Aw": eff_sp.A - sum(q.b * q.t for q in g_eff.top) - sum(q.b * q.t for q in g.bottom)},
                "plates": {"bt": g.top[0].b, "tt": g.t_top, "tw": g.web_t, "d": g.web_d, "bb": g.bottom[0].b,
                           "tb": g.t_bottom, "At": sum(q.b * q.t for q in g.top), "Ab": sum(q.b * q.t for q in g.bottom),
                           "Aw": g.web_t * (g.web_d - (ctx.hole[1] if ctx.hole else 0.0)), "Aw_gross": g.web_t * g.web_d},
                "deck": {"b_eff": p.deck.b_eff, "t": p.deck.t, "haunch": p.deck.haunch}}

    def _changed(self):
        self.dirty = True
        self.last_run = None

    # ----- editing
    def set_info(self, info: dict) -> dict:
        names = {f.name for f in dataclasses.fields(ProjectInfo)}
        new = ProjectInfo(**{k: str(v) for k, v in info.items() if k in names})
        if new != self.project.info:
            self.project.info = new
            self.dirty = True
        return {"ok": True}

    def set_design(self, design: dict, girder: str) -> dict:
        try:
            dd = io._design(design)
        except (ValueError, TypeError) as e:
            return {"errors": [f"Check the inputs: {e}"], "derived": self._derived()}
        errs = dd.validate()
        if girder not in ("inner", "outer"):
            errs.append("Girder position must be inner or outer.")
        if errs:
            return {"errors": errs, "derived": self._derived()}
        if dd != self.project.design or girder != self.project.girder:
            lay, old_n = self.project.layout, self.project.design.n_girders
            if dd.n_girders != old_n:               # keep the layout lists on girders that exist
                lay.long_stopper_girders = [g for g in lay.long_stopper_girders if g <= dd.n_girders]
                if lay.long_stopper_girders and max(lay.long_stopper_girders, default=0) == min(old_n, dd.n_girders) and old_n < dd.n_girders:
                    lay.long_stopper_girders += list(range(old_n + 1, dd.n_girders + 1))
                lay.trans_stopper_bays = [b for b in lay.trans_stopper_bays if b <= dd.n_girders - 1]
                if lay.bearings_under == "girders" and lay.n_bearings == old_n:
                    lay.n_bearings = dd.n_girders
            if dd.bearing_to_end != self.project.design.bearing_to_end and lay.span_type == "simple":
                dd.span_eff = lay.girder_length(dd.bearing_to_end)      # Lo = full girder length (v0.13.6)
            if dd.bearing_to_ej != self.project.design.bearing_to_ej:
                dd.span_total = sum(lay.spans) + 2 * dd.bearing_to_ej
            if dd.steel_grade != self.project.design.steel_grade:   # the project grade drives every girder section
                for g in self.project.sections.values():
                    g.grade = dd.steel_grade
            self.project.design, self.project.girder = dd, girder
            self._changed()
        return {"errors": [], "derived": self._derived(), "deck": dataclasses.asdict(self.project.deck)}

    def set_section(self, name: str, girder: dict) -> dict:
        try:
            g = _girder_from(girder)
        except (ValueError, TypeError, KeyError) as e:
            return {"errors": [f"Check the inputs: {e}"], "preview": {}}
        errs = g.validate()
        if errs:
            return {"errors": errs, "preview": {}}
        if g != self.project.sections.get(name):
            self.project.sections[name] = g
            self._changed()
        return {"errors": [], "preview": self._preview(g)}

    def set_forces(self, forces: dict) -> dict:
        try:
            f = forces_from_dict(forces)
        except (ValueError, TypeError, KeyError) as e:
            return {"errors": [f"Check the forces: {e}"], "warnings": []}
        errs = f.validate(self.project.sections)
        if errs:
            return {"errors": errs, "warnings": []}
        if f != self.project.forces:
            self.project.forces = f
            self._changed()
        return {"errors": [], "warnings": f.warnings()}

    def set_checks(self, checks: dict) -> dict:
        try:
            c = CheckInputs.from_dict(checks)
        except (ValueError, TypeError) as e:
            return {"errors": [f"Check the inputs: {e}"]}
        errs = c.validate()
        if errs:
            return {"errors": errs}
        if c != self.project.checks:
            self.project.checks = c
            self._changed()
        return {"errors": []}

    def forces_template(self, path: str) -> dict:
        target = Path(path).with_suffix(".xlsx")
        try:
            write_workbook(self.project.forces, target)
        except OSError as e:
            return {"ok": False, "error": f"Could not write {target.name}: {e}"}
        return {"ok": True, "path": str(target)}

    def forces_import(self, path: str) -> dict:
        try:
            f = read_workbook(Path(path))
        except Exception as e:  # noqa: BLE001 - any unreadable workbook is reported, not raised
            return {"ok": False, "error": f"Could not read {Path(path).name}: {e}"}
        errs = f.validate(self.project.sections)
        if errs:
            return {"ok": False, "error": " ".join(errs[:3])}
        self.project.forces = f
        self._changed()
        return {"ok": True, "warnings": f.warnings()}

    def add_section(self, name: str, copy_from: str | None = None) -> dict:
        name = name.strip()
        if not name or name in self.project.sections:
            raise ValueError(f"A section called '{name}' already exists." if name else "Give the section a name.")
        src = self.project.sections.get(copy_from) or next(iter(self.project.sections.values()))
        self.project.sections[name] = copy.deepcopy(src)
        self._changed()
        return {"ok": True}

    def rename_section(self, old: str, new: str) -> dict:
        new = new.strip()
        if not new or new in self.project.sections:
            raise ValueError(f"A section called '{new}' already exists." if new else "Give the section a name.")
        self.project.sections = {(new if k == old else k): v for k, v in self.project.sections.items()}
        for loc in self.project.forces.locations:
            if loc.section == old:
                loc.section = new
        for z in self.project.layout.zones:
            if z.section == old:
                z.section = new
        self._changed()
        return {"ok": True}

    def delete_section(self, name: str) -> dict:
        if len(self.project.sections) <= 1:
            raise ValueError("A project needs at least one section.")
        del self.project.sections[name]
        first = next(iter(self.project.sections))
        for loc in self.project.forces.locations:
            if loc.section == name:
                loc.section = first
        for z in self.project.layout.zones:
            if z.section == name:
                z.section = first
        self._changed()
        return {"ok": True}

    # ----- calculating
    def run(self) -> dict:
        p = self.project
        errs = [f"Design data: {e}" for e in p.design.validate()]
        errs += [f"Section {k}: {e}" for k, g in p.sections.items() for e in g.validate()]
        if errs:
            return {"errors": errs}
        try:
            reps = [run_section_calcs(k, g, p.deck, p.m_short, p.m_long, p.design.web_method, p.design.web_r1, self._web_loc(k, g)[1]) for k, g in p.sections.items()]
        except ValueError as e:
            return {"errors": [str(e)]}
        self.last_run = {"errors": [], "sections": [self._report(r) for r in reps], "checks": self._checks()}
        return self.last_run

    def _checks(self) -> dict:
        p = self.project
        errs = p.forces.validate(p.sections) + p.checks.validate()
        if errs:
            return {"errors": errs, "locations": [], "components": [], "results": {}, "summary": []}
        r = run_checks(p)
        results = {}
        whatif_opts: dict = {}
        for mk, by in r.results.items():
            results[mk] = {}
            for loc, recs in by.items():
                rows = []
                for x in recs:
                    d = record_dict(x, mk)
                    if x.verdict.value in ("NOT OK", "WARNING"):
                        d["why"] = whatif.explain(x)       # plain words (v0.12)
                    rows.append(d)
                results[mk][loc] = rows
                if any(x.verdict.value == "NOT OK" for x in recs):
                    try:
                        whatif_opts.setdefault(mk, {})[loc] = whatif.options(p, mk, loc)
                    except Exception:  # noqa: BLE001 - suggestions are a help, never block the run
                        pass
        return {"errors": r.errors, "locations": r.locations, "components": r.components, "summary": r.summary(), "roles": r.roles,
                "results": results, "whatif": whatif_opts}

    def apply_option(self, module: str, location: str, option: str) -> dict:
        """Make one of the 'what would make it pass' changes real, then the UI re-runs (v0.12)."""
        if not whatif.apply(self.project, module, location, option):
            return {"errors": ["That option is no longer available; press Run."]}
        self._changed()
        return {"errors": []}

    def apply_all_options(self, module: str, location: str, ids: list | None = None) -> dict:
        """The listed 'what would make it pass' changes at once (Viraj v0.17); none that fails another check."""
        done = whatif.apply_all(self.project, module, location, ids)
        if not done:
            return {"errors": ["Nothing to apply; press Run."]}
        self._changed()
        return {"errors": [], "applied": done}

    @staticmethod
    def _report(r: SectionReport) -> dict:
        def stages(lst):
            return [{"name": s.name, "props": dataclasses.asdict(s.props),
                     "components": [dataclasses.asdict(c) for c in s.components]} for s in lst]
        return {"label": r.label, "class": r.cls.label, "class_original": r.cls_original.label,
                "hole": list(r.hole) if r.hole else None, "girder": dataclasses.asdict(r.girder),
                "deck": dataclasses.asdict(r.deck), "original": stages(r.original),
                "revised": stages(r.revised), "records": [record_dict(x) for x in r.records],
                "web_rev": dataclasses.asdict(r.web_rev) if r.web_rev else None,
                "class_table": dataclasses.asdict(r.class_table)}

    # ----- files
    def new(self) -> dict:
        self.__init__()
        return {"ok": True}

    def open(self, path: str) -> dict:
        try:
            p = io.load(Path(path))
        except io.ProjectFileError as e:
            return {"ok": False, "error": str(e)}
        self.project, self.path, self.dirty, self.last_run = p, Path(path), False, None
        self.forces_note = ""
        if _forces_empty(p.forces):
            self._placeholders()
            self.forces_note = ("This file had no design forces, so the PP83-PP84 Excel forces were filled in as "
                                "placeholders. Replace them with your own, then save.")
        return {"ok": True}

    def _placeholders(self) -> None:
        secs = list(self.project.sections)
        f = placeholder_forces()
        for loc in f.locations:                  # keep the placeholder on sections this project has
            if loc.section not in self.project.sections:
                loc.section = secs[0] if loc.section == "End" else secs[-1]
        self.project.forces = f
        self._changed()

    def fill_placeholder_forces(self) -> dict:
        self._placeholders()
        self.forces_note = "The PP83-PP84 Excel forces were filled in as placeholders."
        return {"errors": [], "warnings": self.project.forces.warnings()}

    def open_example(self) -> dict:
        r = self.open(str(EXAMPLE))
        self.path = None            # never overwrite the bundled example
        return r

    def save(self, path: str | None = None) -> dict:
        target = Path(path) if path else self.path
        if target is None:
            return {"ok": False, "error": "Choose where to save the project."}
        if target.suffix.lower() != ".sbd":
            target = target.with_suffix(".sbd")
        try:
            io.save(self.project, target)
        except OSError as e:
            return {"ok": False, "error": f"Could not save {target.name}: {e}"}
        self.path, self.dirty = target, False
        return {"ok": True, "path": str(target)}

    def export_pdf(self, path: str) -> dict:
        from scd.report.pdf import build_pdf
        r = self.run()
        if r["errors"]:
            return {"ok": False, "error": r["errors"][0]}
        p = self.project
        reps = [run_section_calcs(k, g, p.deck, p.m_short, p.m_long, p.design.web_method, p.design.web_r1, self._web_loc(k, g)[1]) for k, g in p.sections.items()]
        target = Path(path)
        if target.suffix.lower() != ".pdf":
            target = target.with_suffix(".pdf")
        try:
            build_pdf(p, reps, target)
        except OSError as e:
            return {"ok": False, "error": f"Could not write {target.name}: {e}"}
        return {"ok": True, "path": str(target)}
