"""Which design checks run at which force location (Viraj, 2026-12-16).

Locations differ from project to project (End, Mid, Splice I, Splice II, ...). Each has a role, set on the Forces
page or taken from its name. A check runs only where it can govern:
- ULS flexure and ULS shear: End and Mid (Viraj).
- Shear connectors: End, Mid and the splices (Viraj).
- SLS stresses and deflection, web stiffeners, web-flange welds: End and Mid (the sections and the extreme moment
  and shear; a splice sits inside an End or Mid zone at a lower moment and shear).
- Fatigue: End, Mid and the splices (the bolted splice is its own fatigue detail).
- Splices and tension flange at a splice: the splices only.
A location with the role "other" (added by the user, e.g. quarter span or a pier) gets every girder check except the
splice checks.
"""
from __future__ import annotations

ALL = ("end", "mid", "splice", "other")
APPLIES: dict[str, tuple[str, ...]] = {
    "uls_flexure": ("end", "mid", "other"),
    "uls_shear": ("end", "mid", "other"),
    "sls": ("end", "mid", "other"),
    "fatigue": ("end", "mid", "splice", "other"),
    "shear_studs": ("end", "mid", "splice", "other"),
    "stiffeners": ("end", "mid", "other"),
    "welds": ("end", "mid", "other"),
    "splice": ("splice",),
    "tension_flange": ("splice",),
}
ROLE_LABEL = {"end": "End", "mid": "Mid", "splice": "Splice", "other": "Other"}


def applies(module: str, role: str) -> bool:
    return role in APPLIES.get(module, ALL)
