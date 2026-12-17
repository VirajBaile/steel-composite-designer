"""Placeholder forces: PP83-PP84-A (Excel sheet 5, Midas results) entered the way a user enters them in Module 3.

A new project starts with these so every table and check has numbers to show (Viraj, 2026-12-15); replace them
with the forces of the bridge being designed.

End span uses the Excel END column, Mid span the MID column (kN, kNm).
Permanent rows: steel stage = DL (steel only) + green concrete (GC); long-term stage = SIDL + WC.
Load cases (v0.19): the same columns unfactored, live load = LL-A+B; deflections from sheet 7A.
"""
from scd.modules.forces.model import ForceRow, Forces, Location, COMBO_TYPES

END = dict(dl_steel=(2444, 238), gc=(3988, 398), cl=(2092, 209), sidl=(907, 82), wc=(762, 77), ll=(6549, 779),
           uls=(20982, 2290), seis=(15426, 1579), rare=(14719, 1602))
MID = dict(dl_steel=(3616, 154), gc=(5811, 231), cl=(3048, 121), sidl=(1342, 58), wc=(1110, 45), ll=(8950, 523),
           uls=(29612, 1425), seis=(23047, 1023), rare=(20806, 994))
SPL1 = dict(dl_steel=(2296, 169), gc=(3757, 259), cl=(1971, 136), sidl=(851, 59), wc=(718, 50), ll=(6221, 580),
            uls=(19828, 1568), seis=(14497, 1190), rare=(13906, 1104))
SPL2 = dict(dl_steel=(3493, 67), gc=(5621, 100), cl=(2948, 53), sidl=(1295, 25), wc=(1073, 19), ll=(8667, 383),
            uls=(28721, 859), seis=(22226, 483), rare=(20181, 591))
# Fatigue: sheet 8A H70 moment at mid span; shear ranges from sheet 9A rows 196-197 (t -> kN)
FATIGUE_END = [(0.0, 283.0), (0.0, -61.2)]
FATIGUE_MID = [(3200.673238, 209.0), (0.0, -51.0)]
FATIGUE_SPL1 = [(0.0, 232.0), (0.0, -45.0)]
FATIGUE_SPL2 = [(0.0, 172.0), (0.0, -86.9)]


# Deflections from Midas (Excel sheet 7A rows 233-239, PP83-PP84 max), mm: steel, wet concrete, crash barrier, WC, LL.
DEFL = {"End span": (0, 0, 0, 0, 0), "Splice I": (41, 65, 15, 10, 38), "Splice II": (69, 109, 23, 16, 61),
        "Mid span": (73, 114, 25, 17, 63)}


def _loc(name, section, d, fatigue=None):
    L = Location(name, section)
    L.combos = {t: [] for t in COMBO_TYPES}
    L.perm_steel = ForceRow("Steel girder + wet concrete", My=d["dl_steel"][0] + d["gc"][0], Vz=d["dl_steel"][1] + d["gc"][1])
    L.perm_long = ForceRow("SIDL + wearing coat", My=d["sidl"][0] + d["wc"][0], Vz=d["sidl"][1] + d["wc"][1])
    L.combos["ULS"] = [ForceRow("ULS envelope", My=d["uls"][0], Vz=d["uls"][1])]
    L.combos["Seismic"] = [ForceRow("Seismic envelope", My=d["seis"][0], Vz=d["seis"][1])]
    cm = 1.35 * (d["dl_steel"][0] + d["gc"][0] + d["cl"][0])
    cv = 1.35 * (d["dl_steel"][1] + d["gc"][1]) + 1.5 * d["cl"][1]
    L.combos["Construction"] = [ForceRow("Construction", My=cm, Vz=cv)]
    perm = d["dl_steel"][0] + d["gc"][0] + d["sidl"][0] + d["wc"][0]
    permv = d["dl_steel"][1] + d["gc"][1] + d["sidl"][1] + d["wc"][1]
    L.combos["Rare"] = [ForceRow("DL + SIDL + LL", My=perm + d["ll"][0], Vz=permv + d["ll"][1])]
    for k, src in (("steel", "dl_steel"), ("wet", "gc"), ("sidl", "sidl"), ("wc", "wc"), ("ll", "ll")):
        L.cases[k] = ForceRow(L.cases[k].name, My=d[src][0], Vz=d[src][1])
    L.defl = dict(zip(("steel", "wet", "sidl", "wc", "ll"), map(float, DEFL.get(name, (0,) * 5))))
    L.combos["Fatigue"] = [ForceRow(f"Fatigue {k}", My=m, Vz=v) for k, (m, v) in zip(("max", "min"), fatigue)]
    return L


def placeholder_forces() -> Forces:
    """All four locations of the design note (sheet 5 columns END, SPLICE I, SPLICE II, MID) on sections End and Mid."""
    return Forces([_loc("End span", "End", END, FATIGUE_END), _loc("Splice I", "End", SPL1, FATIGUE_SPL1),
                   _loc("Splice II", "Mid", SPL2, FATIGUE_SPL2), _loc("Mid span", "Mid", MID, FATIGUE_MID)])
