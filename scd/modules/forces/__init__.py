"""Design forces: section forces per location and load combination, taken from the global analysis."""
from scd.core.module import ModuleInfo, ModuleStatus
from scd.core.references import cite

MODULE = ModuleInfo(
    key="forces",
    name="Design Forces",
    version="0.1.0",
    status=ModuleStatus.DRAFT,
    codes=(cite("modular_ratio"), cite("composite_section")),
)
