"""Plate I-girder geometry inputs."""
from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class Plate:
    b: float  # width, mm
    t: float  # thickness, mm


@dataclass
class IGirder:
    """Welded plate I-girder. Flange plate lists run from the web outward."""
    top: list[Plate]
    web_d: float
    web_t: float
    bottom: list[Plate]
    grade: str = "E350"
    flange_type: str = "welded"  # "welded" or "rolled" (IRC:24 Table 2)

    @property
    def t_top(self) -> float:
        return sum(p.t for p in self.top)

    @property
    def t_bottom(self) -> float:
        return sum(p.t for p in self.bottom)

    @property
    def depth(self) -> float:
        return self.t_top + self.web_d + self.t_bottom

    def validate(self) -> list[str]:
        errors: list[str] = []
        nums = [self.web_d, self.web_t] + [v for p in self.top + self.bottom for v in (p.b, p.t)]
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in nums):
            return ["All dimensions must be finite numbers."]
        if not self.top:
            errors.append("Add at least one top flange plate.")
        if not self.bottom:
            errors.append("Add at least one bottom flange plate.")
        if self.web_d <= 0:
            errors.append("Web depth must be greater than 0 mm.")
        if self.web_t <= 0:
            errors.append("Web thickness must be greater than 0 mm.")
        for side, plates in (("Top", self.top), ("Bottom", self.bottom)):
            for i, p in enumerate(plates, 1):
                if p.b <= 0 or p.t <= 0:
                    errors.append(f"{side} flange plate {i}: width and thickness must be greater than 0 mm.")
                elif p.b < self.web_t:
                    errors.append(f"{side} flange plate {i} is narrower than the web.")
        if self.flange_type not in ("welded", "rolled"):
            errors.append("Flange type must be 'welded' or 'rolled'.")
        return errors


@dataclass
class Deck:
    """Concrete deck slab acting compositely with one girder."""
    b_eff: float          # effective width, mm
    t: float              # slab thickness, mm
    haunch: float = 0.0   # gap between top of steel and soffit of slab, mm
    fck: float = 45.0     # MPa
    Ecm: float = 34000.0  # MPa

    def validate(self) -> list[str]:
        errors = []
        if not all(math.isfinite(v) for v in (self.b_eff, self.t, self.haunch, self.fck, self.Ecm)):
            return ["Deck values must be finite numbers."]
        if self.b_eff <= 0:
            errors.append("Effective deck width must be greater than 0 mm.")
        if self.t <= 0:
            errors.append("Deck thickness must be greater than 0 mm.")
        if self.haunch < 0:
            errors.append("Haunch cannot be negative.")
        return errors
