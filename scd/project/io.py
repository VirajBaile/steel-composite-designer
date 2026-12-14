"""Save and load .sbd project files (JSON)."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path

from scd import APP_NAME
from scd.modules.section_properties.geometry import Deck, IGirder, Plate

from .model import Project, ProjectInfo

SCHEMA = 1


class ProjectFileError(Exception):
    pass


def _known(cls, d: dict) -> dict:
    names = {f.name for f in dataclasses.fields(cls)}
    return {k: v for k, v in d.items() if k in names}


def _girder(d: dict) -> IGirder:
    d = _known(IGirder, d)
    d["top"] = [Plate(**_known(Plate, p)) for p in d.get("top", [])]
    d["bottom"] = [Plate(**_known(Plate, p)) for p in d.get("bottom", [])]
    return IGirder(**d)


def save(p: Project, path: Path) -> None:
    data = {"schema": SCHEMA, "app": APP_NAME, **dataclasses.asdict(p)}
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
    if schema != SCHEMA:
        if isinstance(schema, int) and schema > SCHEMA:
            raise ProjectFileError(f"{path.name} was saved by a newer version of {APP_NAME}. Please update.")
        raise ProjectFileError(f"{path.name} is not a valid {APP_NAME} project (schema {schema!r}).")
    try:
        base = Project.default()
        return Project(
            info=ProjectInfo(**_known(ProjectInfo, d.get("info", {}))),
            sections={k: _girder(v) for k, v in d.get("sections", {}).items()} or base.sections,
            deck=Deck(**_known(Deck, d["deck"])) if "deck" in d else base.deck,
            m_short=d.get("m_short", base.m_short),
            m_long=d.get("m_long", base.m_long),
            span_eff=d.get("span_eff", base.span_eff),
            girder_spacing=d.get("girder_spacing", base.girder_spacing),
        )
    except (TypeError, KeyError, AttributeError) as e:
        raise ProjectFileError(f"{path.name} has missing or invalid data: {e}") from e
