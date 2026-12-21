"""Save and load .sbd project files (JSON)."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path

from scd import APP_NAME
from scd.materials.concrete import GRADES as CONCRETE_GRADES
from scd.modules.design_data.calcs import effective_width
from scd.modules.design_data.layout import layout_from_dict
from scd.modules.design_data.model import GIRDER_POSITIONS, DesignData
from scd.modules.section_properties.geometry import Deck, IGirder, Plate

from scd.modules.forces.model import default_forces, forces_from_dict

from scd.modules.checks.inputs import CheckInputs

from .model import Project, ProjectInfo

SCHEMA = 5   # 3: design forces; 4: check inputs and Construction combinations; 5: bridge layout


class ProjectFileError(Exception):
    pass


def _known(cls, d: dict) -> dict:
    names = {f.name for f in dataclasses.fields(cls)}
    return {k: v for k, v in d.items() if k in names}


def _num(v) -> float:
    if isinstance(v, bool) or v is None:
        raise ValueError(f"expected a number, got {v!r}")
    return float(v)


def _plate(d: dict) -> Plate:
    return Plate(b=_num(d["b"]), t=_num(d["t"]))


def _girder(d: dict) -> IGirder:
    d = _known(IGirder, d)
    d["top"] = [_plate(p) for p in d.get("top", [])]
    d["bottom"] = [_plate(p) for p in d.get("bottom", [])]
    d["web_d"], d["web_t"] = _num(d["web_d"]), _num(d["web_t"])
    d["grade"] = str(d.get("grade", "E350"))
    d["flange_type"] = str(d.get("flange_type", "welded"))
    return IGirder(**d)


def _deck(d: dict) -> Deck:
    return Deck(**{k: _num(v) for k, v in _known(Deck, d).items()})


_TEXT = {"concrete_grade", "steel_grade", "web_method", "web_stress", "construction", "aggregate", "web_r1"}


def _design(d: dict) -> DesignData:
    out = {}
    for f in dataclasses.fields(DesignData):
        if f.name not in d:
            continue
        v = d[f.name]
        if f.name in _TEXT:
            out[f.name] = str(v)
        elif f.type == "int":
            n = _num(v)
            if n != int(n):
                raise ValueError(f"{f.name} must be a whole number")
            out[f.name] = int(n)
        else:
            out[f.name] = _num(v)
    return DesignData(**out)


def _from_schema1(d: dict) -> DesignData:
    """Schema 1 kept a bare deck, modular ratios, span and spacing; the rest takes the defaults."""
    base = DesignData()
    deck = _deck(d["deck"]) if "deck" in d else base.deck()
    span = _num(d.get("span_eff", 0)) or base.span_eff
    spacing = _num(d.get("girder_spacing", 0)) or base.spacing
    grade = f"M{deck.fck:g}"
    dd = DesignData(span_total=max(base.span_total, span), span_eff=span, spacing=spacing,
                    slab_t=deck.t, haunch=deck.haunch, Ecm=deck.Ecm,
                    concrete_grade=grade if grade in CONCRETE_GRADES else base.concrete_grade,
                    m_short=_num(d.get("m_short", base.m_short)), m_long=_num(d.get("m_long", base.m_long)))
    if abs(deck.b_eff - effective_width(span, spacing, dd.cantilever, "inner")) > 1e-6:
        dd.b_eff_override = deck.b_eff
    return dd


def save(p: Project, path: Path) -> None:
    from scd import __version__
    data = {"schema": SCHEMA, "app": APP_NAME, "app_version": __version__, **dataclasses.asdict(p)}
    tmp = Path(path).with_suffix(".sbd.tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(path)


def load(path: Path) -> Project:
    path = Path(path)
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ProjectFileError(f"Could not read {path.name}: {e}") from e
    if not isinstance(d, dict):
        raise ProjectFileError(f"{path.name} is not a project file.")
    schema = d.get("schema")
    if schema not in (1, 2, 3, 4, SCHEMA):
        if isinstance(schema, int) and schema > SCHEMA:
            raise ProjectFileError(f"{path.name} was saved by a newer version of {APP_NAME}. Please update.")
        raise ProjectFileError(f"{path.name} is not a valid {APP_NAME} project (schema {schema!r}).")
    try:
        base = Project.default()
        girder = str(d.get("girder", "inner"))
        if girder not in GIRDER_POSITIONS:
            raise ValueError(f"girder must be 'inner' or 'outer', not {girder!r}")
        sections = {k: _girder(v) for k, v in d.get("sections", {}).items()} or base.sections
        forces = forces_from_dict(d["forces"]) if d.get("forces") else default_forces(sections)
        layout = layout_from_dict(d.get("layout"))
        if not d.get("layout"):                  # older file: fit the drawing's zones to this file's sections
            names = list(sections)
            for k, z in enumerate(layout.zones):
                if z.section not in sections:
                    z.section = names[-1] if 0 < k < len(layout.zones) - 1 else names[0]
        design = _from_schema1(d) if schema == 1 else _design(d.get("design") or {})
        grades = {g.grade for g in sections.values()}
        if len(grades) == 1 and design.steel_grade not in grades:   # saved before v0.19.1: Materials grade never reached the sections
            for g in sections.values():
                g.grade = design.steel_grade
        checks = CheckInputs.from_dict(d.get("checks"))
        if "app_version" not in d and checks.ltb_load_top == 1:   # pre-v0.19.4 default: LTB load now at the centroid
            checks.ltb_load_top = 0
        return Project(
            info=ProjectInfo(**{k: str(v) for k, v in _known(ProjectInfo, d.get("info") or {}).items()}),
            sections=sections,
            design=design,
            girder=girder,
            forces=forces,
            checks=checks,
            layout=layout,
        )
    except (TypeError, KeyError, AttributeError, ValueError) as e:
        raise ProjectFileError(f"{path.name} has missing or invalid data: {e}") from e
