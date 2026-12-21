"""Module 2: Section Properties (stages, classification, effective web)."""
from scd.core.references import cite
from scd.core.module import ModuleInfo, ModuleStatus

MODULE = ModuleInfo(
    key="section_properties",
    name="Section Properties",
    version="1.0.0",
    status=ModuleStatus.FINAL,      # locked by Viraj 2026-12-21; pinned by tests/modules/test_locked_sp_sls.py
    codes=(cite("classification"), cite("slender_web"), cite("web_revision"), cite("class_steel"), cite("steel")),
)
