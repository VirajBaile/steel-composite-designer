"""Engine module metadata: each design module is QA'd and signed off on its own."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ModuleStatus(Enum):
    DRAFT = "Draft"
    IN_QA = "In QA"
    FINAL = "Final"


@dataclass(frozen=True)
class ModuleInfo:
    key: str
    name: str
    version: str
    status: ModuleStatus
    codes: tuple[str, ...]
