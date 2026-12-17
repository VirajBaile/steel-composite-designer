"""Excel template for design forces: one sheet per location, laid out like the design note."""
from __future__ import annotations

from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from .model import LOAD_CASES, COMBO_TYPES, COMPONENTS, UNITS, ForceRow, Forces, Location

HEAD = ["Comb type", "No. of case", "N", "VY", "VZ", "MXX", "MYY", "MZZ"]
FILL = PatternFill("solid", fgColor="E8F1FD")
INPUT = PatternFill("solid", fgColor="FFFBEA")
THIN = Side(style="thin", color="B7C0CC")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
README = [
    "Steel Composite Designer - design forces template",
    "",
    "One sheet per location. Fill the yellow cells; add or delete combination rows inside a block as needed.",
    "Each row is one set of forces acting together (from one load combination).",
    "Axes: x along the span, y across the deck, z up.",
    "N  axial force along x, tension +            VY  lateral shear (across the deck)",
    "VZ vertical shear                             MXX torsion about x",
    "MYY main bending about y, SAGGING + (bottom flange in tension)    MZZ lateral bending about z",
    "Units: kN and kNm.",
    "Typical names: Midas Axial/Shear-y/Shear-z/Torsion/Moment-y/Moment-z;",
    "SOFiSTiK N/Vy/Vz/Mt/My/Mz; LUSAS Fx/Fy/Fz/Mx/My/Mz. Check your member local axes and sign.",
    "If your software gives sagging as negative, set 'Flip sign of MYY' to Yes.",
    "Permanent loads by stage (unfactored): steel girder + wet concrete act on the steel section;",
    "SIDL + wearing coat act on the long-term composite section (IRC:22-2015 cl. 604.3).",
]


def write_workbook(f: Forces, path: Path) -> None:
    wb = openpyxl.Workbook()
    rd = wb.active
    rd.title = "Read me"
    for i, line in enumerate(README, 1):
        rd.cell(i, 1, line).font = Font(bold=(i == 1), size=12 if i == 1 else 10)
    rd.column_dimensions["A"].width = 110
    for loc in f.locations:
        ws = wb.create_sheet(loc.name[:31])
        ws["A1"] = f"{loc.name} location"
        ws["A1"].font = Font(bold=True, size=12)
        ws["A2"], ws["C2"] = "Section", loc.section
        ws["E2"], ws["G2"] = "Flip sign of MYY", "Yes" if loc.flip_my else "No"
        for c in ("C2", "G2"):
            ws[c].fill = INPUT
        r = 4
        for j, h in enumerate(HEAD, 1):
            ws.cell(r, j, h).font = Font(bold=True)
            ws.cell(r, j).fill = FILL
            ws.cell(r + 1, j, "" if j < 3 else UNITS[COMPONENTS[j - 3]]).fill = FILL
            for rr in (r, r + 1):
                ws.cell(rr, j).border = BOX
                ws.cell(rr, j).alignment = Alignment(horizontal="center")
        r += 2
        for t in COMBO_TYPES:
            for k, row in enumerate(loc.combos.get(t, [])):
                ws.cell(r, 1, t if k == 0 else None).font = Font(bold=True)
                ws.cell(r, 2, row.name)
                for j, c in enumerate(COMPONENTS, 3):
                    ws.cell(r, j, getattr(row, c)).fill = INPUT
                for j in range(1, 9):
                    ws.cell(r, j).border = BOX
                r += 1
        r += 1
        ws.cell(r, 1, "Permanent loads by stage (unfactored)").font = Font(bold=True)
        r += 1
        for tag, row in (("Steel stage", loc.perm_steel), ("Long term", loc.perm_long)):
            ws.cell(r, 1, tag).font = Font(bold=True)
            ws.cell(r, 2, row.name)
            for j, c in enumerate(COMPONENTS, 3):
                ws.cell(r, j, getattr(row, c)).fill = INPUT
            for j in range(1, 9):
                ws.cell(r, j).border = BOX
            r += 1
        r += 1
        ws.cell(r, 1, "Load cases (unfactored)").font = Font(bold=True)
        ws.cell(r, 9, "Deflection mm").font = Font(bold=True)
        r += 1
        for k, nm in LOAD_CASES:
            row = loc.cases[k]
            ws.cell(r, 1, k).font = Font(bold=True)
            ws.cell(r, 2, nm)
            for j, c in enumerate(COMPONENTS, 3):
                ws.cell(r, j, getattr(row, c)).fill = INPUT
            ws.cell(r, 9, loc.defl.get(k, 0.0)).fill = INPUT
            for j in range(1, 10):
                ws.cell(r, j).border = BOX
            r += 1
        ws.column_dimensions["A"].width = 16
        ws.column_dimensions["B"].width = 26
        for col in "CDEFGH":
            ws.column_dimensions[col].width = 12
    wb.save(path)


def _num(v) -> float:
    if v is None or v == "":
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    return float(str(v).replace(",", "").strip())


def read_workbook(path: Path) -> Forces:
    wb = openpyxl.load_workbook(path, data_only=True)
    out = Forces()
    for ws in wb.worksheets:
        if ws.title == "Read me":
            continue
        title = str(ws["A1"].value or ws.title)
        name = title[:-len(" location")] if title.endswith(" location") else ws.title
        loc = Location(name, str(ws["C2"].value or ""), str(ws["G2"].value or "No").strip().lower() in ("yes", "y", "true", "1"))
        ctype, perm, cases = None, False, False
        for r in range(6, ws.max_row + 1):
            a, b = ws.cell(r, 1).value, ws.cell(r, 2).value
            if isinstance(a, str) and a.startswith("Permanent loads"):
                perm = True
                continue
            if isinstance(a, str) and a.startswith("Load cases"):
                cases = True
                continue
            vals = [ws.cell(r, j).value for j in range(3, 9)]
            if cases:
                if a in loc.cases:
                    loc.cases[a] = ForceRow(loc.cases[a].name, *[_num(v) for v in vals])
                    loc.defl[a] = _num(ws.cell(r, 9).value)
                continue
            if perm:
                if a in ("Steel stage", "Long term"):
                    row = ForceRow(str(b or a), *[_num(v) for v in vals])
                    if a == "Steel stage":
                        loc.perm_steel = row
                    else:
                        loc.perm_long = row
                continue
            if isinstance(a, str) and a.strip() in COMBO_TYPES:
                ctype = a.strip()
            if ctype and (b not in (None, "") or any(v not in (None, "") for v in vals)):
                loc.combos[ctype].append(ForceRow(str(b or f"Comb {len(loc.combos[ctype]) + 1}"), *[_num(v) for v in vals]))
        out.locations.append(loc)
    return out
