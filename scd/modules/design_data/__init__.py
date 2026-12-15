"""Module 1: Design Data (geometry, deck, materials and derived values)."""
from scd.core.module import ModuleInfo, ModuleStatus

MODULE = ModuleInfo(
    key="design_data",
    name="Design Data",
    version="0.1.0",
    status=ModuleStatus.DRAFT,
    codes=("IRC:22-2015 cl. 603.2.1", "IRC:112-2020 Table 6.5", "IS 2062:2011 Table 2", "IRC:24-2010 cl. 512.4.5.1.1"),
)
