"""PDF design note: design data, section properties and classification (Modules 1 and 2)."""
from __future__ import annotations

import io
from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

from scd import APP_NAME, __version__
from scd.core.records import CalcRecord, Verdict
from scd.materials.is2062 import fu, fy
from scd.modules.design_data.fields import GROUPS, SPEC
from scd.modules.design_data import MODULE as DD_MODULE
from scd.modules.design_data.calcs import run_design_data
from scd.modules.section_properties import MODULE as SP_MODULE
from scd.modules.section_properties.runner import SectionReport
from scd.project.model import Project
from scd.report.sketch import section_figure

GREEN, RED, GREY = colors.HexColor("#1E7B34"), colors.HexColor("#B3261E"), colors.HexColor("#6B7280")
HEAD_BG = colors.HexColor("#E8ECF1")

_ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=_ss["Heading1"], fontSize=15, spaceAfter=6)
H2 = ParagraphStyle("H2", parent=_ss["Heading2"], fontSize=12, spaceBefore=8, spaceAfter=4)
BODY = ParagraphStyle("Body", parent=_ss["BodyText"], fontSize=9, leading=12)
SMALL = ParagraphStyle("Small", parent=BODY, fontSize=8, leading=10, textColor=GREY)
TITLE = ParagraphStyle("Title", parent=_ss["Title"], fontSize=22, leading=28, alignment=TA_CENTER)
CENTER = ParagraphStyle("Center", parent=BODY, alignment=TA_CENTER, fontSize=11, leading=15)


def fnum(v: float | None, unit: str = "") -> str:
    if v is None:
        return "-"
    if unit in ("mm4", "mm3") or abs(v) >= 1e7:
        return f"{v:.4E}"
    if unit == "mm":
        return f"{v:,.1f}"
    if abs(v) >= 1000:
        return f"{v:,.0f}"
    return f"{v:,.3f}".rstrip("0").rstrip(".") if abs(v) < 100 else f"{v:,.1f}"


def _table(rows, col_widths, header_rows=1, zebra=False):
    t = Table(rows, colWidths=col_widths, repeatRows=header_rows)
    style = [("FONT", (0, 0), (-1, -1), "Helvetica", 8.5),
             ("FONT", (0, 0), (-1, header_rows - 1), "Helvetica-Bold", 8.5),
             ("BACKGROUND", (0, 0), (-1, header_rows - 1), HEAD_BG),
             ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C5CBD3")),
             ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("ALIGN", (1, header_rows), (-1, -1), "RIGHT")]
    t.setStyle(TableStyle(style))
    return t


class _NumberedCanvas(rl_canvas.Canvas):
    """Adds 'page n of N' footer and running header after layout."""
    header_text = ""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._pages = []

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        n = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            w, h = A4
            self.setFont("Helvetica", 7.5)
            self.setFillColor(GREY)
            if self._pageNumber > 1:
                self.drawString(18 * mm, h - 12 * mm, self.header_text)
                self.line(18 * mm, h - 13.5 * mm, w - 18 * mm, h - 13.5 * mm)
            self.drawString(18 * mm, 10 * mm, f"{APP_NAME} v{__version__}")
            self.drawRightString(w - 18 * mm, 10 * mm, f"page {self._pageNumber} of {n}")
            super().showPage()
        super().save()


def _fig_image(fig, width_mm: float) -> Image:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200)
    buf.seek(0)
    w_in, h_in = fig.get_size_inches()
    return Image(buf, width=width_mm * mm, height=width_mm * mm * h_in / w_in)


def _cover(p: Project) -> list:
    i = p.info
    logo_ok = bool(i.logo_path) and Path(i.logo_path).is_file()
    logo = Image(i.logo_path, width=40 * mm, height=20 * mm, kind="proportional") if logo_ok else \
        _table([["LOGO"]], [40 * mm])
    rows = [["Client", i.client or "[client]"], ["Project", i.project or "[project]"],
            ["Structure", i.structure or "[structure]"], ["Designed by", i.designed_by or "-"],
            ["Checked by", i.checked_by or "-"], ["Date", f"{date.today():%d %b %Y}"]]
    tb = _table(rows, [40 * mm, 110 * mm], header_rows=0)
    tb.setStyle(TableStyle([("ALIGN", (1, 0), (-1, -1), "LEFT"), ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 9)]))
    return [logo, Spacer(1, 40 * mm), Paragraph("DESIGN NOTE", TITLE),
            Paragraph("Steel composite plate girder superstructure", CENTER),
            Spacer(1, 30 * mm), tb, PageBreak()]


def _contents(reports: list[SectionReport]) -> list:
    items = ["1. Design data", "2. Section properties"] + \
            [f"   2.{k}. {r.label} section" for k, r in enumerate(reports, 1)] + ["3. Section classification"]
    return [Paragraph("Contents", H1)] + [Paragraph(x.replace(" ", "&nbsp;"), BODY) for x in items] + [PageBreak()]


def _inputs_table(d, keys) -> Table:
    rows = [["Input", "Value", "Unit"]]
    for name in keys:
        _, label, unit, factor, dec, _mx = SPEC[name]
        v = getattr(d, name)
        if factor is None:
            rows.append([label, str(v), ""])
        else:
            shown = v / factor
            rows.append([label, f"{shown:,.{dec}f}", (unit or "-").replace("²", "2").replace("³", "3")])
    return _table(rows, [95 * mm, 35 * mm, 25 * mm])


def _design_data(p: Project) -> list:
    d = p.design
    rep = run_design_data(d, next(iter(p.sections.values())).top[0].b)
    out = [Paragraph("1. Design data", H1),
           Paragraph(f"Module: {DD_MODULE.name} v{DD_MODULE.version} ({DD_MODULE.status.value}). "
                     f"Girder designed: <b>{p.girder}</b>. Effective width used in section properties: "
                     f"<b>{fnum(p.deck.b_eff)} mm</b>.", BODY)]
    for k, (title, rows) in enumerate(GROUPS, 1):
        out += [Paragraph(f"1.{k} {title}", H2), _inputs_table(d, [r[0] for r in rows])]
    n = len(GROUPS) + 1
    out += [PageBreak(), Paragraph(f"1.{n} Derived values", H2)]
    out += [record_block(r) for r in rep.records]
    out += [Paragraph(f"1.{n + 1} Structural steel by element (IS 2062:2011)", H2)]
    rows = [["Section", "Element", "Plates", "t total (mm)", "Grade", "fy (MPa)", "fu (MPa)"]]
    for name, g in p.sections.items():
        for el, plates, t in (("Top flange", " + ".join(f"{q.b:g}x{q.t:g}" for q in g.top), g.t_top),
                              ("Web", f"{g.web_d:g}x{g.web_t:g}", g.web_t),
                              ("Bottom flange", " + ".join(f"{q.b:g}x{q.t:g}" for q in g.bottom), g.t_bottom)):
            rows.append([name, el, plates, f"{t:g}", g.grade, f"{fy(g.grade, t):g}", f"{fu(g.grade):g}"])
    out += [_table(rows, [18 * mm, 26 * mm, 42 * mm, 22 * mm, 16 * mm, 18 * mm, 18 * mm]),
            Paragraph("Yield stress by total element thickness: t &lt; 20, 20 &le; t &le; 40, t &gt; 40 mm. "
                      f"Flange type: {', '.join(sorted({g.flange_type for g in p.sections.values()}))}.", SMALL),
            PageBreak()]
    return out


ROWS = [("A", "Area", "mm2"), ("I", "Second moment of area", "mm4"), ("ybot", "y bottom", "mm"),
        ("ytop_girder", "y top of girder", "mm"), ("ytop_deck", "y top of deck", "mm"),
        ("Zbot", "Z bottom", "mm3"), ("Ztop_girder", "Z top of girder", "mm3"), ("Ztop_deck", "Z top of deck", "mm3")]


def _props_table(stages) -> Table:
    rows = [["Property", "Unit"] + [s.name for s in stages]]
    for key, label, unit in ROWS:
        u = Paragraph(f"mm<super>{unit[-1]}</super>", BODY) if unit[-1].isdigit() else unit
        rows.append([label, u] + [fnum(getattr(s.props, key), unit) for s in stages])
    return _table(rows, [44 * mm, 14 * mm, 38 * mm, 38 * mm, 38 * mm])


def _section_props(reports: list[SectionReport]) -> list:
    out = [Paragraph("2. Section properties", H1),
           Paragraph("Elastic properties of the steel girder and of the composite section transformed with "
                     "the modular ratio. Distances are from the elastic neutral axis; moduli are in steel units.", BODY)]
    for k, r in enumerate(reports, 1):
        out += [Paragraph(f"2.{k}. {r.label} section", H2),
                _fig_image(section_figure(r.girder, r.deck, r.hole, size=(5.5, 4.2)), 110),
                Paragraph("Original section", H2), _props_table(r.original)]
        if r.hole:
            s, L = r.hole
            out += [Paragraph(f"Revised section (ineffective web {L:.1f} mm, starting {s:.1f} mm below "
                              "top of web, IRC:22 Fig. 4b)", H2), _props_table(r.revised)]
        out += [Paragraph(f"Section class after revision: <b>{r.cls.label}</b>", BODY), PageBreak()]
    return out


def record_block(rec: CalcRecord) -> KeepTogether:
    vals = ", ".join(f"{k} = {fnum(v)} {'' if u == '-' else u}".strip() for k, (v, u) in rec.values.items())
    colour = {Verdict.OK: GREEN, Verdict.NOT_OK: RED, Verdict.INFO: GREY}[rec.verdict]
    res = f"{fnum(rec.result)} {rec.unit}".strip()
    if rec.limit is not None:
        res += f"  (limit {fnum(rec.limit)})"
    verdict = {Verdict.OK: "OK", Verdict.NOT_OK: "NOT OK", Verdict.INFO: "INFO"}[rec.verdict]
    rows = [[Paragraph(f"<b>{rec.title}</b> &nbsp; <font size=8 color='{GREY.hexval()}'>{rec.clause}</font>", BODY), ""],
            [Paragraph("Formula", SMALL), Paragraph(rec.formula, BODY)],
            [Paragraph("Values", SMALL), Paragraph(vals or "-", BODY)],
            [Paragraph("Result", SMALL), Paragraph(f"{res} &nbsp; <font color='{colour.hexval()}'><b>{verdict}</b></font>", BODY)]]
    if rec.note:
        rows.append([Paragraph("Note", SMALL), Paragraph(rec.note, BODY)])
    t = Table(rows, colWidths=[30 * mm, 142 * mm])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#C5CBD3")),
                           ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("SPAN", (0, 0), (1, 0))]))
    return KeepTogether([t, Spacer(1, 4 * mm)])


def _classification(reports: list[SectionReport]) -> list:
    out = [Paragraph("3. Section classification", H1)]
    for r in reports:
        out.append(Paragraph(f"{r.label} section: {r.cls_original.label} as built, "
                             f"<b>{r.cls.label}</b> for design", H2))
        out += [record_block(rec) for rec in r.records]
    return out


def build_pdf(p: Project, reports: list[SectionReport], path: Path) -> None:
    _NumberedCanvas.header_text = (f"{p.info.project or 'Project'} - {p.info.structure or ''}  |  "
                                   "; ".join(f"{m.name} v{m.version} ({m.status.value})" for m in (DD_MODULE, SP_MODULE)))
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=20 * mm, bottomMargin=18 * mm, title="Design note", author=APP_NAME)
    story = _cover(p) + _contents(reports) + _design_data(p) + _section_props(reports) + _classification(reports)
    doc.build(story, canvasmaker=_NumberedCanvas)
