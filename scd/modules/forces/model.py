"""Design forces entered per location (End span, Splice I, ...) and per load combination.

Axes: x along the span, y across the deck, z up. Units kN and kNm.
N tension +; My sagging + (bottom flange in tension); Vz vertical shear.
Each combination row is one set of forces acting together.
Two unfactored permanent rows per location split the moment by construction stage:
steel + wet concrete act on the steel section, SIDL + wearing coat on the long-term composite
section (m long); the rest of each combination acts on the short-term composite section.
Construction rows (factored steel girder + wet concrete + construction load) act on the steel section alone.
"""
from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, field

COMPONENTS = ("N", "Vy", "Vz", "Mx", "My", "Mz")
UNITS = {"N": "kN", "Vy": "kN", "Vz": "kN", "Mx": "kNm", "My": "kNm", "Mz": "kNm"}
COMBO_TYPES = ("ULS", "Seismic", "Construction", "Rare", "Frequent", "Quasi", "Fatigue")
DEFAULT_COUNTS = {"ULS": 8, "Seismic": 3, "Construction": 1, "Rare": 4, "Frequent": 4, "Quasi": 1, "Fatigue": 1}
# Load factors on the permanent rows (steel stage, long-term stage) per combination type.
# ULS/Seismic: IRC:6 Annex B partial factor 1.35 on dead load (surfacing 1.75: edit when WC dominates).
DEFAULT_FACTORS = {"ULS": [1.35, 1.35], "Seismic": [1.35, 1.35], "Construction": [1.35, 0.0], "Rare": [1.0, 1.0],
                   "Frequent": [1.0, 1.0], "Quasi": [1.0, 1.0], "Fatigue": [0.0, 0.0]}
DEFAULT_LOCATIONS = ("End span", "Splice I", "Splice II", "Mid span")


@dataclass
class ForceRow:
    name: str = ""
    N: float = 0.0
    Vy: float = 0.0
    Vz: float = 0.0
    Mx: float = 0.0
    My: float = 0.0
    Mz: float = 0.0


# Unfactored load cases per location (Viraj 2026-12-17): the SLS stresses are M/Z of each case on its own section
# (steel girder + wet concrete on the steel section, SIDL + wearing coat on the long-term section, live load on the
# short-term section), as Excel sheet 7A; the rare combinations are then built in the app.
LOAD_CASES = (("steel", "Steel girder dead load"), ("wet", "Wet concrete (deck slab)"),
              ("sidl", "SIDL (crash barrier, railing)"), ("wc", "Wearing coat"), ("ll", "Live load incl. impact"))
# Temperature difference stresses typed by hand (compression +, MPa), as the table of Excel sheet 7A.
TEMP_LEVELS = (("deck_top", "Top of deck slab"), ("deck_bot", "Bottom of deck slab"),
               ("girder_top", "Top of steel girder"), ("girder_bot", "Bottom of steel girder"))


def _cases():
    return {k: ForceRow(n) for k, n in LOAD_CASES}


LOCATION_KINDS = {"": "From the name", "end": "End / support", "mid": "Mid span", "splice": "Splice", "other": "Other"}


@dataclass
class Location:
    name: str
    section: str
    flip_my: bool = False
    kind: str = ""               # "" = from the name; "end", "mid", "splice", "other" (which checks apply, Viraj 2026-12-16)
    combos: dict[str, list[ForceRow]] = field(default_factory=lambda: {t: [] for t in COMBO_TYPES})
    perm_steel: ForceRow = field(default_factory=lambda: ForceRow("Steel girder + wet concrete"))
    perm_long: ForceRow = field(default_factory=lambda: ForceRow("SIDL + wearing coat"))
    cases: dict[str, ForceRow] = field(default_factory=_cases)
    defl: dict[str, float] = field(default_factory=lambda: {k: 0.0 for k, _ in LOAD_CASES})   # mm, from the analysis
    temp_rise: dict[str, float] = field(default_factory=lambda: {k: 0.0 for k, _ in TEMP_LEVELS})
    temp_fall: dict[str, float] = field(default_factory=lambda: {k: 0.0 for k, _ in TEMP_LEVELS})

    @property
    def has_cases(self) -> bool:
        return any(getattr(r, c) for r in self.cases.values() for c in COMPONENTS)

    @property
    def has_defl(self) -> bool:
        return any(self.defl.values())

    @property
    def has_temp_hand(self) -> bool:
        return any(self.temp_rise.values()) or any(self.temp_fall.values())

    @property
    def role(self) -> str:
        """End / mid / splice / other: decides which design checks run here (scd.modules.checks.locations)."""
        if self.kind in LOCATION_KINDS and self.kind:
            return self.kind
        n = self.name.lower()
        if "splice" in n:
            return "splice"
        if "mid" in n:
            return "mid"
        if "end" in n or "support" in n or "pier" in n:
            return "end"
        return "other"

    def design_row(self, r: ForceRow) -> ForceRow:
        """The row as the checks use it (My sign flipped when the user's software reports sagging negative)."""
        if not self.flip_my:
            return r
        return ForceRow(r.name, r.N, r.Vy, r.Vz, r.Mx, -r.My, r.Mz)


@dataclass
class Forces:
    locations: list[Location] = field(default_factory=list)
    factors: dict[str, list[float]] = field(default_factory=lambda: {k: list(v) for k, v in DEFAULT_FACTORS.items()})

    def to_dict(self) -> dict:
        return asdict(self)

    def validate(self, section_names) -> list[str]:
        errs, seen = [], set()
        for loc in self.locations:
            if not loc.name.strip():
                errs.append("Every location needs a name.")
            if loc.name in seen:
                errs.append(f"Location '{loc.name}' is used twice.")
            seen.add(loc.name)
            if loc.section not in section_names:
                errs.append(f"Location '{loc.name}': section '{loc.section}' does not exist.")
            for t, rows in loc.combos.items():
                for r in rows:
                    for c in COMPONENTS:
                        if not math.isfinite(getattr(r, c)):
                            errs.append(f"{loc.name}, {t} {r.name}: {c} is not a number.")
            for r in loc.cases.values():
                for c in COMPONENTS:
                    if not math.isfinite(getattr(r, c)):
                        errs.append(f"{loc.name}, load case {r.name}: {c} is not a number.")
            for attr, what in (("defl", "deflection"), ("temp_rise", "temperature rise stress"), ("temp_fall", "temperature fall stress")):
                for k, v in getattr(loc, attr).items():
                    if not math.isfinite(v):
                        errs.append(f"{loc.name}: {what} {k} is not a number.")
            if any(v < 0 for v in loc.defl.values()):
                errs.append(f"{loc.name}: enter deflections as positive values (downwards).")
        for t, fs in self.factors.items():
            if len(fs) != 2 or any((not math.isfinite(x)) or x < 0 for x in fs):
                errs.append(f"Load factors for {t} must be two numbers of 0 or more.")
        return errs

    def warnings(self) -> list[str]:
        out = []
        for loc in self.locations:
            if loc.role == "mid":
                ms = [m for r in loc.combos.get("ULS", []) if (m := loc.design_row(r).My) != 0]
                if ms and max(ms) < 0:
                    out.append(f"{loc.name}: every ULS moment My is negative (hogging). Sagging should be positive "
                               "at mid-span; check the sign or switch on 'Flip sign of My'.")
        return out


def stage_split(f: Forces, loc: Location, ctype: str, row: ForceRow) -> dict[str, float]:
    """My of one combination split by stage: factored permanent rows, and the remainder (short term)."""
    g1, g2 = f.factors.get(ctype, [1.0, 1.0])
    steel = g1 * loc.design_row(loc.perm_steel).My
    long_ = g2 * loc.design_row(loc.perm_long).My
    return {"steel": steel, "long": long_, "short": loc.design_row(row).My - steel - long_}


def default_forces(section_names) -> Forces:
    names = list(section_names)

    def pick(loc: str) -> str:
        key = loc.split()[0].lower()
        for s in names:
            if s.lower().startswith(key):
                return s
        return names[-1] if "mid" in loc.lower() or "splice" in loc.lower() else names[0]
    locs = []
    for ln in DEFAULT_LOCATIONS:
        loc = Location(ln, pick(ln))
        loc.combos = {t: [ForceRow(f"Comb {i}") for i in range(1, DEFAULT_COUNTS[t] + 1)] for t in COMBO_TYPES}
        locs.append(loc)
    return Forces(locs)


def _row(d: dict) -> ForceRow:
    r = ForceRow(str(d.get("name", "")))
    for c in COMPONENTS:
        v = float(d.get(c, 0) or 0)
        setattr(r, c, v)
    return r


def forces_from_dict(d: dict) -> Forces:
    locs = []
    for ld in d.get("locations", []):
        loc = Location(str(ld["name"]), str(ld["section"]), bool(ld.get("flip_my", False)))
        loc.kind = str(ld.get("kind", "") or "")
        if loc.kind not in LOCATION_KINDS:
            loc.kind = ""
        combos = ld.get("combos") or {}
        loc.combos = {t: [_row(r) for r in combos.get(t, [])] for t in COMBO_TYPES}
        if ld.get("perm_steel"):
            loc.perm_steel = _row(ld["perm_steel"])
        if ld.get("perm_long"):
            loc.perm_long = _row(ld["perm_long"])
        for k, r in (ld.get("cases") or {}).items():
            if k in loc.cases:
                loc.cases[k] = _row(r)
        for attr in ("defl", "temp_rise", "temp_fall"):
            for k, v in (ld.get(attr) or {}).items():
                if k in getattr(loc, attr):
                    getattr(loc, attr)[k] = float(v or 0)
        locs.append(loc)
    factors = {k: list(v) for k, v in DEFAULT_FACTORS.items()}
    for k, v in (d.get("factors") or {}).items():
        if k in factors:
            factors[k] = [float(x) for x in v]
    return Forces(locs, factors)


_NUM = re.compile(r"^[+-]?(\d{1,3}(,\d{3})+|\d+)?(\.\d+)?([eE][+-]?\d+)?$")


def _cell(s: str):
    t = s.strip()
    if t and _NUM.match(t) and any(ch.isdigit() for ch in t):
        return float(t.replace(",", "")) if ("." in t or "e" in t.lower() or "," in t) else int(t)
    return t


def parse_paste(text: str) -> list[list]:
    """Rows of a block copied from Excel, Midas or SOFiSTiK tables (tab, or runs of spaces, separated)."""
    out = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if not line.strip():
            continue
        parts = line.split("\t") if "\t" in line else re.split(r"\s{2,}|\s(?=[+-]?\d)", line.strip())
        out.append([_cell(p) for p in parts if p.strip() != ""])
    return out
