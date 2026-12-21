"""Design checks of the composite I-girder: Modules 4 to 15 (IRC:22-2015, IRC:SP:120-2018, IRC:24-2010)."""
from scd.core.module import ModuleInfo, ModuleStatus
from scd.core.references import cite


def _m(key, name, *refs, version="0.1.0", status=ModuleStatus.DRAFT):
    return ModuleInfo(key=key, name=name, version=version, status=status, codes=tuple(cite(r) for r in refs))


# Locked by Viraj on 2026-12-16 ("lock down ULS flexure and shear"): results are pinned by
# tests/modules/checks/test_locked_uls.py. Change them only with his approval and a new version.
LOCKED = {"uls_flexure", "uls_shear"}
# Locked by Viraj on 2026-12-21 ("yeah lets lock it", slender web per IRC:22 Amendment No. 1, July 2017): SLS results
# and the Section Properties of the default project are pinned by tests/modules/test_locked_sp_sls.py.
LOCKED_SLS = {"sls"}


MODULES = (
    _m("uls_flexure", "ULS Flexure", "plastic_moment", "bending_steel", "ltb_strength", version="1.3.0", status=ModuleStatus.FINAL),
    _m("uls_shear", "ULS Shear", "vertical_shear", "shear_steel", version="1.0.0", status=ModuleStatus.FINAL),
    _m("sls", "SLS Stresses and Deflection", "sls_stress", "deflection", version="1.0.0", status=ModuleStatus.FINAL),
    _m("fatigue", "Fatigue", "fatigue_strength", "fatigue_assess"),
    _m("shear_studs", "Shear Connectors", "connector_static", "connector_uls", "transverse_shear"),
    _m("stiffeners", "Web Stiffeners", "int_stiffener", "bearing_stiffener"),
    _m("welds", "Web-Flange Welds", "weld_shear_flow"),
    _m("splice", "Splices", "flange_splice", "web_splice", "hsfg"),
    _m("tension_flange", "Tension Flange at Splice", "holes_tension"),
    _m("cross_girder", "End Cross Girder", "shear_steel", "ltb_strength", "bearing_stiffener"),
    _m("bracing", "Cross Frame Bracing", "restraint_force", "compression_design", "wind_load"),
    _m("seismic_stopper", "Seismic Stoppers", "seismic_coeff", "shear_steel", "weld_combined"),
)
