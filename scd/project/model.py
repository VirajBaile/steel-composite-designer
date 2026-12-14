"""The project: everything the user enters, saved as one .sbd file."""
from __future__ import annotations

from dataclasses import dataclass, field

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
    deck: Deck
    m_short: float = 7.5
    m_long: float = 15.0
    span_eff: float = 0.0        # mm
    girder_spacing: float = 0.0  # mm

    @classmethod
    def default(cls) -> "Project":
        return cls(
            info=ProjectInfo(),
            sections={
                "End": IGirder([Plate(600, 25)], 2275, 20, [Plate(800, 25)]),
                "Mid": IGirder([Plate(600, 25)], 2275, 20, [Plate(800, 25), Plate(750, 25)]),
            },
            deck=Deck(b_eff=2250, t=200),
        )
