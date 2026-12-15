"""The project: everything the user enters, saved as one .sbd file."""
from __future__ import annotations

from dataclasses import dataclass, field

from scd.modules.checks.inputs import CheckInputs
from scd.modules.design_data.layout import Layout
from scd.modules.design_data.model import DesignData
from scd.modules.forces.model import Forces, default_forces
from scd.modules.forces.pp83 import placeholder_forces
from scd.modules.section_properties.geometry import Deck, IGirder, Plate


@dataclass
class ProjectInfo:
    client: str = ""
    project: str = ""
    structure: str = ""
    designed_by: str = ""
    checked_by: str = ""
    logo_path: str = ""


@dataclass
class Project:
    info: ProjectInfo
    sections: dict[str, IGirder]
    design: DesignData = field(default_factory=DesignData)
    girder: str = "inner"   # girder being designed: "inner" or "outer"
    forces: Forces = field(default_factory=Forces)
    checks: CheckInputs = field(default_factory=CheckInputs)
    layout: Layout = field(default_factory=Layout)   # whole-bridge layout (v0.13)

    # Values the Section Properties module reads, all from Design Data.
    @property
    def deck(self) -> Deck:
        return self.design.deck(self.girder)

    @property
    def m_short(self) -> float:
        return self.design.m_short

    @property
    def m_long(self) -> float:
        return self.design.m_long

    @classmethod
    def default(cls) -> "Project":
        p = cls(
            info=ProjectInfo(),
            sections={
                "End": IGirder([Plate(600, 25)], 2275, 20, [Plate(800, 25)]),
                "Mid": IGirder([Plate(600, 25)], 2275, 20, [Plate(800, 25), Plate(750, 25)]),
            },
        )
        # Placeholder forces from the PP83-PP84-A design note, so a new project shows working tables and checks.
        p.forces = placeholder_forces() if set(p.sections) >= {"End", "Mid"} else default_forces(p.sections)
        p.checks.defl_ll, p.checks.defl_total = 63.0, 292.0    # PP83-PP84 Midas deflections (sheet 7A), placeholders
        return p
