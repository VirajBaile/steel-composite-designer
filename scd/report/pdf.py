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
from scd.core import symfmt
from scd.core.records import CalcRecord, Verdict
from scd.core.references import cite, refs_in
from scd.materials.is2062 import fu, fy
from scd.modules.design_data.fields import GROUPS, SPEC
from scd.modules.design_data import MODULE as DD_MODULE
from scd.modules.design_data.calcs import run_design_data
from scd.modules.section_properties import MODULE as SP_MODULE
from scd.modules.section_properties.runner import SectionReport
from scd.modules.forces import MODULE as FO_MODULE
from scd.modules.forces.model import COMBO_TYPES, COMPONENTS, UNITS, stage_split
from scd.modules.checks import MODULES as CHECK_MODULES
from scd.modules.checks.runner import ChecksResult, run_checks
from scd.modules.checks.basis import BASIS, TO_CONFIRM
from scd.project.model import Project
from scd.report.sketch import section_figure, web_revision_figure

GREEN, RED, GREY = colors.HexColor("#1E7B34"), colors.HexColor("#B3261E"), colors.HexColor("#6B7280")
HEAD_BG = colors.HexColor("#E8ECF1")
AMBER = colors.HexColor("#B26A00")


def _register_fonts() -> tuple[str, str]:
    """DejaVu Sans (shipped with matplotlib) carries the Greek letters and symbols the formulas use."""
    try:
        import matplotlib
        from reportlab.lib.fonts import addMapping
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        d = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
        pdfmetrics.registerFont(TTFont("SCD", str(d / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("SCD-Bold", str(d / "DejaVuSans-Bold.ttf")))
        for b, i, name in ((0, 0, "SCD"), (1, 0, "SCD-Bold"), (0, 1, "SCD"), (1, 1, "SCD-Bold")):
            addMapping("SCD", b, i, name)
        return "SCD", "SCD-Bold"
    except Exception:  # noqa: BLE001 - fall back to the built-in font
        return "Helvetica", "Helvetica-Bold"


FONT, FONT_B = _register_fonts()
_ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=_ss["Heading1"], fontSize=15, spaceAfter=6, fontName=FONT_B)
H2 = ParagraphStyle("H2", parent=_ss["Heading2"], fontSize=12, spaceBefore=8, spaceAfter=4, fontName=FONT_B)
BODY = ParagraphStyle("Body", parent=_ss["BodyText"], fontSize=9, leading=12, fontName=FONT)
SMALL = ParagraphStyle("Small", parent=BODY, fontSize=8, leading=10, textColor=GREY)
TITLE = ParagraphStyle("Title", parent=_ss["Title"], fontSize=22, leading=28, alignment=TA_CENTER, fontName=FONT_B)
CENTER = ParagraphStyle("Center", parent=BODY, alignment=TA_CENTER, fontSize=11, leading=15)


_SUP = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


def _sci3(v: float) -> str:
    """Compact 1.235×10¹⁰ for the narrow component tables."""
    import math
    if not v:
        return "0"
    e = int(math.floor(math.log10(abs(v))))
    return f"{v / 10 ** e:.3f}×10{str(e).translate(_SUP)}"


def fnum(v: float | None, unit: str = "") -> str:
    if v is None:
        return "-"
    if unit in ("mm4", "mm3", "mm6") or abs(v) >= 1e7:
        import math
        if v == 0 or math.isinf(v) or math.isnan(v):
            return "0" if v == 0 else "-"
        e = int(math.floor(math.log10(abs(v))))
        return f"{v / 10 ** e:.4f} × 10{str(e).translate(_SUP)}"
    if unit == "mm":
        return f"{v:,.1f}"
    if abs(v) >= 1000:
        return f"{v:,.0f}"
    return f"{v:,.3f}".rstrip("0").rstrip(".") if abs(v) < 100 else f"{v:,.1f}"


def _table(rows, col_widths, header_rows=1, zebra=False):
    t = Table(rows, colWidths=col_widths, repeatRows=header_rows)
    style = [("FONT", (0, 0), (-1, -1), FONT, 8.5),
             ("FONT", (0, 0), (-1, header_rows - 1), FONT_B, 8.5),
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
            self.setFont(FONT, 7.5)
            self.setFillColor(GREY)
            if self._pageNumber > 1:
                from reportlab.pdfbase.pdfmetrics import stringWidth
                ht = self.header_text
                while ht and stringWidth(ht, FONT, 7.5) > w - 36 * mm:
                    ht = ht[:-2]
                self.drawString(18 * mm, h - 12 * mm, ht if ht == self.header_text else ht.rstrip() + "…")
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
    tb.setStyle(TableStyle([("ALIGN", (1, 0), (-1, -1), "LEFT"), ("FONT", (0, 0), (0, -1), FONT_B, 9)]))
    return [logo, Spacer(1, 40 * mm), Paragraph("DESIGN NOTE", TITLE),
            Paragraph("Steel composite plate girder superstructure", CENTER),
            Spacer(1, 30 * mm), tb, PageBreak()]


def _contents(reports: list[SectionReport]) -> list:
    items = ["1. Design data", "2. Section properties"] + \
            [f"   2.{k}. {r.label} section" for k, r in enumerate(reports, 1)] + ["   2.{0}. Section classification".format(len(reports) + 1),
                                                                                "3. Design forces", "Summary of design checks"]
    items += [("4. ULS Design Check: shear, then flexure" if m.key == "uls_flexure" else f"{n}. {m.name}")
              for n, m in enumerate(CHECK_MODULES, 4) if m.key != "uls_shear"] + [f"{4 + len(CHECK_MODULES)}. Code references",
                                                                         "Annex A. Basis of design"]
    return [Paragraph("Contents", H1)] + [Paragraph(x.replace(" ", "&nbsp;"), BODY) for x in items] + [PageBreak()]


# Report wording for coded design-data choices (device QA v0.21.2: the PDF printed "amd1", "yield", "axial").
CHOICE_TEXT = {
    "web_method": {"amd1": "IRC:22 Amd. 1 (July 2017), cl. 603.1.3(4), Fig. 4b", "sp120": "IRC:SP:120 Annexure 2"},
    "web_stress": {"yield": "At yield (fcw = fyw)", "actual": "Actual stresses"},
    "web_r1": {"axial": "Axial force only", "bending": "Average web bending stress"},
    "construction": {"unpropped": "Un-propped", "propped": "Propped"},
    "aggregate": {"quartzite": "Granite / quartzite (1.0)", "limestone": "Limestone (0.9)", "sandstone": "Sandstone (0.7)",
                  "basalt": "Basalt (1.2)"},
}


def _inputs_table(d, keys) -> Table:
    rows = [["Input", "Value", "Unit"]]
    for name in keys:
        _, label, unit, factor, dec, _mx = SPEC[name]
        v = getattr(d, name)
        if factor is None:
            rows.append([label, Paragraph(CHOICE_TEXT.get(name, {}).get(v, str(v)), BODY), ""])
        else:
            shown = v / factor
            rows.append([label, f"{shown:,.{dec}f}", _u(unit or "-") or "-"])
    return _table(rows, [95 * mm, 35 * mm, 25 * mm])


def _design_data(p: Project) -> list:
    d = p.design
    rep = run_design_data(d, next(iter(p.sections.values())).top[0].b, getattr(p, 'layout', None))
    out = [Paragraph("1. Design data", H1),
           Paragraph(f"Module: {DD_MODULE.name} v{DD_MODULE.version} ({DD_MODULE.status.value}). "
                     f"Girder designed: <b>{p.girder}</b>. Effective width used in section properties: "
                     f"<b>{fnum(p.deck.b_eff)} mm</b>.", BODY)]
    for k, (title, rows) in enumerate(GROUPS, 1):
        out += [Paragraph(f"1.{k} {title}", H2), _inputs_table(d, [r[0] for r in rows])]
    n = len(GROUPS) + 1
    out += [PageBreak(), Paragraph(f"1.{n} Derived values", H2)]
    out += [x for r in rep.records for x in record_block(r)]
    steel_head = Paragraph(f"1.{n + 1} Structural steel by element (IS 2062:2011)", H2)
    rows = [["Section", "Element", "Plates", "t total (mm)", "Grade", "fy (MPa)", "fu (MPa)"]]
    for name, g in p.sections.items():
        for el, plates, t in (("Top flange", " + ".join(f"{q.b:g}x{q.t:g}" for q in g.top), g.t_top),
                              ("Web", f"{g.web_d:g}x{g.web_t:g}", g.web_t),
                              ("Bottom flange", " + ".join(f"{q.b:g}x{q.t:g}" for q in g.bottom), g.t_bottom)):
            rows.append([name, el, plates, f"{t:g}", g.grade, f"{fy(g.grade, t):g}", f"{fu(g.grade):g}"])
    out += [KeepTogether([steel_head, _table(rows, [18 * mm, 26 * mm, 42 * mm, 22 * mm, 16 * mm, 18 * mm, 18 * mm])]),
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


def _ref(*keys: str) -> Paragraph:
    return Paragraph(f"Ref.: {cite(*keys)}", SMALL)


SECTION_REFS = ("composite_section", "eff_width", "modular_ratio")
CLASS_REFS = ("classification", "class_steel", "class_composite_flange", "connector_spacing")
WEB_REFS = ("slender_web", "web_revision")


def _class_tables(r: SectionReport) -> list:
    t = r.class_table
    P = lambda x, st=BODY: Paragraph(x, st)  # noqa: E731
    rows = [["Element", "Compression element", "", "Ratio", "Class 1\nPlastic", "Class 2\nCompact", "Class 3\nSemi-Compact"]]
    style = []
    for el in ("Top flange", "Bottom flange", "Web"):
        grp = [x for x in t.rows if x.element == el]
        r0 = len(rows)
        for x in grp:
            lim = [f"{v:.1f}" for v in x.limits] if x.limits else ["Not applicable", "", ""]
            case = x.case + ("  (used)" if x.applies else "")
            rows.append([el if x is grp[0] else "", x.part, case, x.ratio] + lim)
            if not x.limits:
                style.append(("SPAN", (4, len(rows) - 1), (6, len(rows) - 1)))
                style.append(("ALIGN", (4, len(rows) - 1), (6, len(rows) - 1), "CENTER"))
            if not x.applies:
                style.append(("TEXTCOLOR", (2, len(rows) - 1), (-1, len(rows) - 1), GREY))
        style.append(("SPAN", (0, r0), (0, len(rows) - 1)))
        k = r0
        while k < len(rows):
            n = sum(1 for x in grp if x.part == rows[k][1])
            style.append(("SPAN", (1, k), (1, k + n - 1)))
            k += n
    tb = _table(rows, [23 * mm, 31 * mm, 46 * mm, 11 * mm, 18 * mm, 18 * mm, 25 * mm])
    tb.setStyle(TableStyle(style + [("SPAN", (1, 0), (2, 0)), ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                                    ("ALIGN", (1, 1), (2, -1), "LEFT")]))
    srows = [["Element", "t (mm)", "fy (MPa)", "e", "b or d (mm)", "b/t", "Steel stage", "Composite stage"]]
    for x in t.summary:
        srows.append([x.element, f"{x.t:g}", f"{x.fy:g}", f"{x.eps:.4f}", f"{x.b:,.1f}", f"{x.ratio:.2f}", x.steel,
                      x.composite + (" *" if x.element == "Top flange" else "")])
    srows.append(["Section classification", "", "", "", "", "", t.overall[0], t.overall[1]])
    st = _table(srows, [30 * mm, 14 * mm, 16 * mm, 16 * mm, 22 * mm, 16 * mm, 28 * mm, 30 * mm])
    st.setStyle(TableStyle([("SPAN", (0, -1), (5, -1)), ("FONT", (0, -1), (-1, -1), FONT_B, 8.5),
                            ("ALIGN", (6, 0), (-1, -1), "CENTER")]))
    return [Paragraph(f"Section classification for {r.label} section", H2), _ref(*CLASS_REFS), tb, Spacer(1, 3 * mm), st,
            P("* IRC:22-2015 cl. 603.1.3(1): a steel compression flange restrained against buckling by effective "
              "attachment to a concrete flange by shear connectors may be taken as Class 1 if the connector "
              "spacing is per cl. 606.9. Thus the top flange is Plastic in the composite stage. The bottom flange "
              "is in tension under sagging and is not classified.", SMALL)]


def _web_revision(r: SectionReport) -> list:
    w = r.web_rev
    if w is None:
        return []
    fyw = r.class_table.summary[1].fy
    amd = w.method != "sp120"
    if amd:
        rows = [["Item", "Working", "Value"],
                ["ε", f"√(250/{fyw:g})", f"{w.eps:.3f}"],
                ["Web depth in compression dc (gross)", f"yt - tf = {w.yt:,.1f} - {w.tf:g}", f"{w.dc_gross:,.1f} mm"],
                ["Stress ratio ftw/fcw (fcw = fyw)", f"(d - dc)/dc = ({w.d:,.1f} - {w.dc_gross:,.1f}) / {w.dc_gross:,.1f}", f"{w.psi:.3f}"],
                ["Effective compression width dc(eff)", f"120 e tw / [(1 + (fcw - ftw)/fyw)(1 + ftw/fcw)] = 120 x {w.eps:.3f} x {w.tw:g} / ({w.k1:.3f} x {w.k2:.3f})", f"{w.dc:,.1f} mm"],
                ["Web in compression, effective section (iterated)", f"yt,eff - tf = {w.yt_eff:,.1f} - {w.tf:g}", f"{w.comp_web:,.1f} mm"],
                ["Ineffective width of web", f"{w.comp_web:,.1f} - dc(eff) = {w.comp_web:,.1f} - {w.dc:,.1f}", f"{w.excess:,.1f} mm"],
                ["Start of ineffective web from top of web", f"0.4 dc(eff) = 0.4 x {w.dc:,.1f}", f"{w.start:,.1f} mm"],
                ["End of ineffective web from top of web", f"{w.start:,.1f} + {w.excess:,.1f}", f"{w.end:,.1f} mm"],
                ["Effective web just above the NA", "0.6 dc(eff)", f"{w.lower_eff:,.1f} mm"],
                ["Total depth of section, steel only", "", f"{w.depth_steel:,.0f} mm"],
                ["Total depth of section, composite", "", f"{w.depth_steel + r.deck.t + r.deck.haunch:,.0f} mm"],
                ["Actual depth of web", "", f"{w.d:,.1f} mm"],
                ["Revised depth of web", f"{w.d:,.1f} - {w.excess:,.1f}", f"{w.d_revised:,.1f} mm"]]
    else:
      rows = [["Item", "Working", "Value"],
            ["Limit for Semi-Compact web", f"126 ε = 126 × √(250/{fyw:g})", f"{w.limit_ratio:.2f}"],
            ["Web depth limit for Semi-Compact", f"126 e tw = {w.limit_ratio:.2f} x {w.tw:g}", f"{w.limit_depth:,.1f} mm"],
            ["Ineffective excess width of web", f"d - 126 e tw = {w.d:,.1f} - {w.limit_depth:,.1f}", f"{w.excess:,.1f} mm"],
            ["Effective web in compression dc", f"yt - excess - tf = {w.yt:,.1f} - {w.excess:,.1f} - {w.tf:g}", f"{w.dc:,.1f} mm"],
            ["Start of ineffective web from top of web", f"0.4 dc = 0.4 x {w.dc:,.1f}", f"{w.start:,.1f} mm"],
            ["End of ineffective web from top of web", f"{w.start:,.1f} + {w.excess:,.1f}", f"{w.end:,.1f} mm"],
            ["Effective web just above the NA", "0.6 dc", f"{w.lower_eff:,.1f} mm"],
            ["Total depth of section, steel only", "", f"{w.depth_steel:,.0f} mm"],
            ["Total depth of section, composite", "", f"{w.depth_steel + r.deck.t + r.deck.haunch:,.0f} mm"],
            ["Actual depth of web", "", f"{w.d:,.1f} mm"],
            ["Revised depth of web", f"{w.d:,.1f} - {w.excess:,.1f}", f"{w.d_revised:,.1f} mm"]]
    tb = _table(rows, [62 * mm, 78 * mm, 30 * mm])
    tb.setStyle(TableStyle([("ALIGN", (1, 1), (1, -1), "LEFT")]))
    return [KeepTogether([
        Paragraph("Revised web width", H2), _ref(*WEB_REFS),
        Paragraph("The web is Slender. Per IRC:22-2015 cl. 603.1.3(4) and Fig. 4b (Amendment No. 1, July 2017) the compression "
                  "part of the web keeps dc(eff): 0.4 dc(eff) next to the compression flange and 0.6 dc(eff) next to the "
                   "neutral axis of the effective section (iterated); the web between them is ineffective. fcw and ftw are taken from the gross section with the "
                  "compression edge at yield (default), or at the actual construction-stage stress when 'Slender web stresses (ULS)' "
                  "is set to actual.", BODY) if amd else
        Paragraph("The web is Slender, so the section is revised to Semi-Compact (IRC:SP:120-2018 Annexure 2): the "
                  "effective web is limited to the Semi-Compact depth 126 e tw. The effective width is split as in "
                  "IRC:22-2015 Fig. 4b into 0.4 dc from the top of the web and 0.6 dc above the elastic neutral axis; "
                  "the web between them is ineffective.", BODY),
        tb, _fig_image(web_revision_figure(r.girder, w), 150)])]


def _components_table(stage) -> Table:
    rows = [[Paragraph(_rl(f"<b>{x}</b>"), CELLC) for x in ("Component", "b × h<br/>(mm)", "A<br/>(mm²)", "y<br/>(mm)", "A·y<br/>(mm³)", "h<br/>(mm)",
                                                       "A·h²<br/>(mm⁴)", "I<sub>0</sub><br/>(mm⁴)", "I<sub>0</sub> + A·h²<br/>(mm⁴)")]]
    for c in stage.components:
        rows.append([c.name, f"{c.b:,.1f} x {c.h:,.1f}", f"{c.A:,.0f}", f"{c.y:,.1f}", _sci3(c.Ay),
                     f"{c.lever:,.1f}", _sci3(c.Ah2), _sci3(c.I0), _sci3(c.I_total)])
    rows.append(["Total", "", f"{sum(c.A for c in stage.components):,.0f}", "",
                 _sci3(sum(c.Ay for c in stage.components)), "", "", "", _sci3(sum(c.I_total for c in stage.components))])
    t = _table(rows, [25 * mm, 24 * mm, 15 * mm, 14 * mm, 18 * mm, 15 * mm, 19 * mm, 19 * mm, 24 * mm])
    t.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), FONT, 7.5), ("FONT", (0, 0), (-1, 0), FONT_B, 7.5),
                           ("FONT", (0, -1), (-1, -1), FONT_B, 7.5)]))
    return t


def _section_props(reports: list[SectionReport]) -> list:
    out = [Paragraph("2. Section properties", H1),
           Paragraph("Elastic properties of the steel girder and of the composite section transformed with "
                     "the modular ratio. y is measured from the bottom of steel; h = y - (neutral axis). "
                     "Moduli are in steel units.", BODY)]
    for k, r in enumerate(reports, 1):
        out += [Paragraph(f"2.{k}. {r.label} section", H2),
                _fig_image(section_figure(r.girder, r.deck, r.hole, size=(5.5, 4.2)), 110)]
        out += _class_tables(r)
        out += _web_revision(r)
        out += [Paragraph("Original section", H2), _ref(*SECTION_REFS), _props_table(r.original)]
        title = "Revised section properties" if r.hole else "Section properties"
        for st in (r.revised if r.hole else r.original):
            refs = SECTION_REFS + (WEB_REFS[:1] if r.hole else ())
            out += [KeepTogether([Paragraph(f"{title}, {st.name}", H2), _ref(*refs), _components_table(st)])]
        if r.hole:
            s, L = r.hole
            out += [Paragraph(f"Revised section summary (ineffective web {L:.1f} mm, starting {s:.1f} mm below "
                              "top of web)", H2), _ref(*WEB_REFS), _props_table(r.revised)]
        out += [Paragraph(f"Section class after revision: <b>{r.cls.label}</b>", BODY), PageBreak()]
    return out


MONO = ParagraphStyle("Calc", parent=BODY, fontSize=8.6, leading=11.5)
CALC_HEAD = ParagraphStyle("CalcHead", parent=BODY, fontSize=9.5, leading=13, fontName=FONT_B)


def _u(unit: str) -> str:
    from scd.core import symfmt
    return symfmt.unit(unit)


def _esc(t: str) -> str:
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _rhs(sym: str, formula: str) -> str:
    """'a = (fy/γm)/...' -> '(fy/γm)/...' when the formula starts with the step's own symbol."""
    head = f"{sym} ="
    return formula[len(head):].strip() if sym and formula.startswith(head) else formula


def record_block(rec: CalcRecord) -> list:
    """One check written out vertically, as the IRC:SP:120 worked examples: inputs with symbol, description and
    value; the formula; each derived value as formula = numbers = result; case table; result against the limit."""
    from scd.core.symbols import describe
    colour = {Verdict.OK: GREEN, Verdict.NOT_OK: RED, Verdict.INFO: GREY, Verdict.WARN: AMBER}[rec.verdict]
    out = [Paragraph(f"{_esc(rec.title)} &nbsp; <font size=8 color='{GREY.hexval()}'>[{_esc(rec.clause)}]</font>", CALC_HEAD)]
    W = [62 * mm, 26 * mm, 5 * mm, 30 * mm, 18 * mm]
    if rec.values:
        rows = [[Paragraph(_esc(describe(k)), SMALL), Paragraph(_esc(k), MONO), "=",
                 Paragraph(f"<b>{fnum(v, u)}</b>", MONO), Paragraph(_u(u), SMALL)] for k, (v, u) in rec.values.items()]
        t = Table(rows, colWidths=W, hAlign="LEFT")
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("FONT", (0, 0), (-1, -1), FONT, 8.6),
                               ("ALIGN", (3, 0), (3, -1), "RIGHT"), ("TOPPADDING", (0, 0), (-1, -1), 0.6),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 0.6),
                               ("LINEBELOW", (0, -1), (-1, -1), 0.3, colors.HexColor("#C5CBD3"))]))
        out.append(t)
    if rec.formula and not rec.steps:
        lines = [x.strip() for x in str(rec.formula).split(";") if x.strip()]
        out.append(Paragraph("<i>Formula</i><br/>" + "<br/>".join(_esc(x) for x in lines), MONO))
    if rec.steps:
        rows = []
        for st in rec.steps:
            if st.text:
                rows.append([Paragraph(f"<i>{_esc(st.text)}</i>", MONO), "", ""])
                continue
            f = _rhs(st.sym, st.formula)
            first = True
            for line in [f, st.subst] if st.subst and st.subst != f else [f]:
                if line:
                    rows.append([Paragraph(_esc(st.sym) if first else "", MONO), "=", Paragraph(_esc(line), MONO)])
                    first = False
            if st.value is not None:
                rows.append([Paragraph(_esc(st.sym) if first else "", MONO), "=",
                             Paragraph(f"<b>{fnum(st.value, st.unit)}</b> {_u(st.unit)}"
                                       + (f" &nbsp; <font size=7.5 color='{GREY.hexval()}'>{_esc(st.desc)}</font>" if st.desc else ""), MONO)])
        t = Table(rows, colWidths=[30 * mm, 5 * mm, 137 * mm], hAlign="LEFT")
        sty = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("FONT", (0, 0), (-1, -1), FONT, 8.6),
               ("TOPPADDING", (0, 0), (-1, -1), 0.8), ("BOTTOMPADDING", (0, 0), (-1, -1), 0.8)]
        sty += [("SPAN", (0, k), (2, k)) for k, st_row in enumerate(rows) if st_row[1] == ""]
        t.setStyle(TableStyle(sty))
        out += [Spacer(1, 1.5 * mm), t]
    if rec.table:
        hdr, body = rec.table[0], rec.table[1:]
        rows = [[Paragraph(f"<b>{_esc(h)}</b>", SMALL) for h in hdr]]
        for r in body:
            app = r[-1].lower().startswith("applicable")
            rows.append([Paragraph(("<b>%s</b>" % _esc(c)) if app else _esc(c), SMALL) for c in r])
        t = Table(rows, colWidths=[12 * mm, 38 * mm, 50 * mm, 46 * mm, 26 * mm], hAlign="LEFT")
        sty = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C5CBD3")), ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
               ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
        sty += [("BACKGROUND", (0, k), (-1, k), colors.HexColor("#E3F1E6")) for k, r in enumerate(body, 1)
                if r[-1].lower().startswith("applicable")]
        t.setStyle(TableStyle(sty))
        out += [Spacer(1, 2 * mm), t]
    if rec.sketch.get("type") == "pna":
        from scd.report.sketch import pna_figure
        out += [Spacer(1, 1 * mm), _fig_image(pna_figure(rec.sketch), 120)]
    rs, ls = rec.syms()
    res = f"{_esc(rs)} = <b>{fnum(rec.result)}</b> {_u(rec.unit)}"
    if rec.limit is not None:
        op = "≤" if rec.result <= rec.limit else "&gt;"
        res += f" &nbsp;{op}&nbsp; {_esc(ls)} = <b>{fnum(rec.limit)}</b> {_u(rec.unit)}"
        if rec.limit:
            res += f" &nbsp;&nbsp; ratio {rec.result / rec.limit:.2f}"
    res += f" &nbsp;&nbsp; <font color='{colour.hexval()}'><b>{'Hence ' if rec.verdict in (Verdict.OK, Verdict.NOT_OK) else ''}{rec.verdict.value}</b></font>"
    box = Table([[Paragraph(res, BODY)]], colWidths=[172 * mm], hAlign="LEFT")
    box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, colour), ("BACKGROUND", (0, 0), (-1, -1), HEAD_BG)]))
    out += [Spacer(1, 1.5 * mm), box]
    if rec.note:
        out.append(Paragraph(f"<i>Note:</i> {_esc(rec.note)}", BODY))
    if rec.basis:
        out.append(Paragraph(f"<i>Basis:</i> {_rl(symfmt.text(rec.basis))}", SMALL))
    out.append(Spacer(1, 5 * mm))
    small = len(rec.values) + 2 * len(rec.steps) < 40 and not rec.sketch
    return [KeepTogether(out)] if small else out


def _classification(reports: list[SectionReport]) -> list:
    out = [Paragraph("2A. Section classification", H1)]
    for r in reports:
        out.append(Paragraph(f"{r.label} section: {r.cls_original.label} as built, "
                             f"<b>{r.cls.label}</b> for design", H2))
        out += [x for rec in r.records for x in record_block(rec)]
    return out


FORCE_REFS = ("composite_section", "modular_ratio")
ASSETS = Path(__file__).resolve().parent / "assets"
SOFTWARE_NAMES = [("N", "Axial force along the girder, tension positive", "Axial", "N", "Fx"),
                  ("Vy", "Shear across the deck", "Shear-y", "Vy", "Fy"),
                  ("Vz", "Vertical shear", "Shear-z", "Vz", "Fz"),
                  ("Mx", "Torsion about the girder axis", "Torsion", "Mt", "Mx"),
                  ("My", "Main bending, sagging positive (bottom flange in tension)", "Moment-y", "My", "My"),
                  ("Mz", "Lateral bending about the vertical axis", "Moment-z", "Mz", "Mz")]


def _f(v: float) -> str:
    return "0" if v == 0 else f"{v:,.1f}"


def _forces(p: Project) -> list:
    f = p.forces
    out = [PageBreak(), Paragraph("3. Design forces", H1),
           Paragraph("Section forces per girder are taken from the global grillage analysis at each design location. "
                     "Axes: x along the span, y across the deck, z up. Each row below is one load combination whose "
                     "six forces act together and is checked as one set.", BODY), Spacer(1, 2 * mm)]
    img = ASSETS / "girder-3d-forces.png"
    if img.exists():
        w = 170 * mm
        out.append(Image(str(img), width=w, height=w * 1500 / 2850))
        out.append(Paragraph("Figure 4.1: sign convention for section forces at a cut.", SMALL))
    rows = [["Ours", "Meaning", "Midas Civil", "SOFiSTiK", "LUSAS", "Unit"]]
    rows += [[k, Paragraph(m, BODY), a, b, c, UNITS[k]] for k, m, a, b, c in SOFTWARE_NAMES]
    t = _table(rows, [14 * mm, 76 * mm, 24 * mm, 20 * mm, 18 * mm, 14 * mm])
    t.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "LEFT")]))
    out += [Paragraph("3.1 Sign convention and names used by analysis software", H2), t]
    fr = [["Combination type", "γ on steel-stage row", "γ on long-term row"]]
    fr += [[k, f"{v[0]:.2f}", f"{v[1]:.2f}"] for k, v in f.factors.items()]
    out += [Paragraph("3.2 Construction stages", H2),
            Paragraph(f"Two unfactored permanent rows are given per location: steel girder + wet concrete, acting on the "
                      f"steel section alone, and SIDL + wearing coat, acting on the long-term composite section "
                      f"(m = {p.design.m_long:g}). For each combination the remaining moment "
                      "My<sub>short</sub> = My − γ<sub>1</sub>·My<sub>steel</sub> − γ<sub>2</sub>·My<sub>long</sub> acts on the "
                      f"short-term composite section (m = {p.design.m_short:g}), and stresses are summed stage by stage.", BODY),
            _ref(*FORCE_REFS), Spacer(1, 2 * mm), _table(fr, [50 * mm, 40 * mm, 40 * mm])]
    head = ["Combination"] + [f"{c} ({UNITS[c]})" for c in COMPONENTS]
    cw = [40 * mm] + [21 * mm] * 6
    for n, loc in enumerate(f.locations, 3):
        part = [Paragraph(f"3.{n} {loc.name}: section {loc.section}", H2)]
        if loc.flip_my:
            part.append(Paragraph("The sign of My from the analysis was reversed so that sagging is positive.", SMALL))
        pr = [head] + [[r.name] + [_f(getattr(loc.design_row(r), c)) for c in COMPONENTS] for r in (loc.perm_steel, loc.perm_long)]
        part += [Paragraph("Permanent loads by stage (unfactored)", BODY), _table(pr, cw)]
        out.append(KeepTogether(part))
        any_rows = False
        for ct in COMBO_TYPES:
            rs = [r for r in loc.combos.get(ct, []) if any(getattr(r, c) for c in COMPONENTS)]
            if not rs:
                continue
            any_rows = True
            body = [head + ["My short"]] if ct in ("ULS", "Seismic") else [head]
            for r in rs:
                d = loc.design_row(r)
                row = [r.name] + [_f(getattr(d, c)) for c in COMPONENTS]
                if ct in ("ULS", "Seismic"):
                    row.append(_f(stage_split(f, loc, ct, r)["short"]))
                body.append(row)
            widths = cw if ct not in ("ULS", "Seismic") else [34 * mm] + [19.5 * mm] * 7
            out += [Spacer(1, 2 * mm), Paragraph(f"{ct} combinations", BODY), _table(body, widths)]
        if not any_rows:
            out.append(Paragraph("No combination forces entered for this location yet.", SMALL))
    return out


CHECK_INTRO = {
    "uls_flexure": "The steel girder alone carries the steel self weight, wet concrete and construction load. Its design "
                   "bending strength is βb Zp fy/γm0 (IRC:24-2010 cl. 509.2.1.2), reduced for lateral torsional buckling "
                   "between cross frames (cl. 509.2.2, Annex C). The composite section resists the ULS moment by its plastic "
                   "moment (IRC:22-2015 Annex I.1.1, Table I.1); the slender web is first reduced to its effective part "
                   "(Annex I.2). Where V > 0.6 Vd the moment capacity is reduced to Mdv, and for a Semi-Compact section to "
                   "Ze fy/γm0 (IRC:22-2015 cl. 603.3.3.3; IRC:24-2010 cl. 510.2).",
    "uls_shear": "The web carries the vertical shear. Its strength is the least of the plastic shear resistance, the simple "
                 "post-critical method and, when 1.0 ≤ c/d ≤ 3.0, the tension field method (IRC:22-2015 cl. 603.3.3.2; "
                 "IRC:24-2010 cl. 509.4). Av = d tw (IRC:24 cl. 509.4.1.1) with d the full web depth, as IRC:SP:120 worked "
                 "example 7.2(B) and EN 1993-1-5 cl. 5 (the effective web is for bending only); an option takes the revised "
                 "web, as the Excel design note. "
                 "Tension field strength is shown but not relied on.",
    "sls": "Stresses are worked out stage by stage with the section that carries each load (steel; long-term composite, "
           "m long; short-term composite, m short) and added (IRC:22-2015 cl. 604.3), together with differential shrinkage "
           "and any temperature stresses entered. Limits: fy/γm,ser in bending, fy/(√3 γm,ser) in shear, √(fb² + 3τb²) ≤ "
           "fy/γm,ser, the frequent stress range ≤ 1.5 fy/γm,ser (cl. 604.3.1), and 0.48 fck in the deck under the rare "
           "combination (IRC:112-2020 cl. 12.2.1). Deflection: L/800 under live load, L/600 in total, or "
           "precamber for the permanent loads (cl. 604.3.2).",
    "fatigue": "The fatigue stress range in the bottom flange and the shear stress range in the web are compared with the "
               "fatigue strength of the detail category for the design number of cycles, with the stress range limits of "
               "cl. 605.4 (IRC:22-2015 cl. 605.2 to 605.4).",
    "shear_studs": "Connector spacing is the least of SL1 (ultimate longitudinal shear), SL2 (full shear connection over the "
                   "shear span) and SR (fatigue), with the detailing rules of cl. 606.6, the spacing and edge limits of cl. 606.9, "
                   "the transverse shear check of cl. 606.10 and the transverse reinforcement of cl. 606.11 "
                   "(IRC:22-2015 cl. 606; IRC:SP:120-2018 C.6).",
    "stiffeners": "The web thickness is checked for serviceability and flange buckling (IRC:24-2010 cl. 509.6.1). "
                  "Intermediate transverse stiffeners are checked for outstand, minimum stiffness, buckling and their weld to "
                  "the web; bearing stiffeners at the support for web capacity, buckling, bearing and torsional restraint "
                  "(IRC:24-2010 cl. 509.7).",
    "splice": "Bolted cover-plate splices with HSFG bolts at each location named 'Splice'. The flange splice plates "
              "carry at least the flange area plus 5 percent; the bolts resist the flange force at service without slip "
              "(IRC:24-2010 cl. 512.6) and, at ULS and in the factored construction stage, the greater of 1.10 x the flange "
              "force and 0.80 x the flange capacity as bearing-type bolts (cl. 512.5.2(b), 512.6.3). The web splice carries "
              "the shear, the web share of the moment and the moment of the shear eccentricity (cl. 512.5.2(c)).",
    "tension_flange": "Bolt holes in the tension flange at each splice: if Anf/Agf is below (fy/fu)(γm1/γm0)/0.9 the "
                      "tension flange is reduced to Aef and the flexure checks of Module 4 are repeated on the revised "
                      "section (IRC:24-2010 cl. 509.2.1.4).",
    "cross_girder": "The end cross girder is checked in service and when the superstructure is jacked for bearing "
                    "replacement: shear (IRC:24-2010 cl. 509.4), bending with lateral torsional buckling (cl. 509.2) and "
                    "the jacking stiffeners for local web capacity, bearing, buckling and stiffness (cl. 509.7).",
    "bracing": "The intermediate cross frames resist 2.5 percent of the maximum compression flange force (IRC:24-2010 "
               "cl. 509.3.4) and the wind on the superstructure (IRC:6 cl. 209.3). The top lateral member and the diagonals, "
               "two equal angles back to back, are checked for buckling (cl. 507.1.2), tension yield and rupture "
               "(cl. 506.1), end bolts and gusset.",
    "seismic_stopper": "Steel stoppers for the seismic force of the span, Ah = (Z/2)(Sa/g) I (IRC:6 cl. 219.5.1), "
                       "shared by the stoppers and factored for the limit state: shear and bending of the stopper "
                       "section (IRC:24-2010 cl. 509) and the fillet weld to the girder under combined stresses (cl. 512.4.8).",
    "welds": "The web-to-flange fillet welds carry the longitudinal shear flow q = V Ay/I, summed stage by stage "
             "(IRC:24-2010 cl. 512.4.5), and checked for the minimum fillet size (cl. 512.4.4.1).",
}


def _util(v) -> str:
    return "-" if v is None else f"{v:.2f}"


def _checks_summary(ck: ChecksResult) -> list:
    out = [PageBreak(), Paragraph("Summary of design checks", H1),
           Paragraph("Worst utilisation (design effect / resistance) of each module at each force location. "
                     "NOT OK marks a check that fails; WARNING marks an action the code asks for (for example precamber), "
                     "or missing input. Chapters 6 to 17 give the working clause by clause; under each check, 'Basis' says why "
                     "the method or limit applies. Annex A lists every assumption with its clause.", BODY), Spacer(1, 3 * mm)]
    if ck.errors:
        out += [Paragraph("Not checked: " + "; ".join(ck.errors), BODY)]
    rows = [["Module"] + ck.locations]
    marks = []
    summ = {(x["module"], x["location"]): x for x in ck.summary()}
    comp_rows = [["Module", "Component", "Result"]]
    comp_marks = []
    for r, m in enumerate(CHECK_MODULES, 1):
        own = [k for k in ck.results.get(m.key, {}) if k not in ck.locations]
        if own:
            for item in own:
                x = summ.get((m.key, item))
                res = "-" if not x else (x["verdict"] if x["verdict"] != "OK" else _util(x["utilisation"]))
                comp_rows.append([f"{3 + r}. {m.name}", item, res])
                if x:
                    comp_marks.append((2, len(comp_rows) - 1, {"OK": GREEN, "NOT OK": RED, "WARNING": AMBER}[x["verdict"]]))
            continue
        row = [f"{3 + r}. {m.name}"]
        for c, loc in enumerate(ck.locations, 1):
            x = summ.get((m.key, loc))
            if not x:
                row.append("-")
                continue
            row.append(x["verdict"] if x["verdict"] != "OK" else _util(x["utilisation"]))
            marks.append((c, len(rows), {"OK": GREEN, "NOT OK": RED, "WARNING": AMBER}[x["verdict"]]))
        rows.append(row)
    lw = 58 * mm
    cw = (172 * mm - lw) / max(len(ck.locations), 1)
    t = _table(rows, [lw] + [cw] * len(ck.locations))
    t.setStyle(TableStyle([("ALIGN", (0, 0), (0, -1), "LEFT")] + [("TEXTCOLOR", (c, r), (c, r), col) for c, r, col in marks]))
    out.append(t)
    if len(comp_rows) > 1:
        t2 = _table(comp_rows, [70 * mm, 70 * mm, 32 * mm])
        t2.setStyle(TableStyle([("ALIGN", (0, 0), (1, -1), "LEFT")] + [("TEXTCOLOR", (c, r), (c, r), col) for c, r, col in comp_marks]))
        out += [Spacer(1, 4 * mm), Paragraph("Components checked once for the bridge:", BODY), t2]
    return out


RIGHT = ParagraphStyle("Margin", parent=BODY, fontSize=7.5, leading=9, textColor=GREY)
CRIT = ParagraphStyle("Crit", parent=BODY, fontSize=10, leading=13, fontName=FONT_B, spaceBefore=6)
CELL = ParagraphStyle("Cell", parent=BODY, fontSize=8, leading=9.5)
CELLC = ParagraphStyle("CellC", parent=CELL, alignment=TA_CENTER)


def _margin(content: list, clause: str) -> Table:
    """Body on the left, the clause reference in the right margin, as IRC:SP:120 prints it."""
    t = Table([[content, Paragraph(_esc(clause).replace("; ", ";<br/>").replace("cl. ", "cl.&nbsp;").replace("Annex ", "Annex&nbsp;"), RIGHT)]], colWidths=[136 * mm, 36 * mm], hAlign="LEFT")
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (0, -1), 6)]))
    return t


def _line(sym: str, parts: list[str], bold_last: bool = True) -> list[list]:
    """'sym = a = b = c' as SP:120 writes it; long expressions continue on the next line under the '='."""
    parts = [x for x in parts if x]
    if bold_last and parts:
        parts[-1] = f"<b>{parts[-1]}</b>"
    one = " = ".join(parts)
    if len(re_tags.sub("", one)) <= 78:
        return [[Paragraph(_esc_keep(sym), MONO), "=", Paragraph(one, MONO)]]
    return [[Paragraph(_esc_keep(sym) if k == 0 else "", MONO), "=", Paragraph(x, MONO)] for k, x in enumerate(parts)]


import re as _re
re_tags = _re.compile(r"<[^>]+>")


def _esc_keep(t: str) -> str:
    return t if ("</sub>" in t or "</super>" in t or "&" in t) else _esc(t)


def _rl(html: str) -> str:
    """symfmt markup (HTML <sup>) to reportlab paragraph markup."""
    return (str(html).replace("<sup>", '<super rise="3" size="6">').replace("</sup>", "</super>")
            .replace("<sub>", '<sub rise="1.6" size="6.4">'))


def _lines_table(rows: list[list]) -> Table:
    t = Table(rows, colWidths=[24 * mm, 5 * mm, 111 * mm], hAlign="LEFT")
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("FONT", (0, 0), (-1, -1), FONT, 8.6),
                           ("TOPPADDING", (0, 0), (-1, -1), 0.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 0.5),
                           ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    return t


def _where(rec: CalcRecord, module: str = "") -> list:
    """'where,' followed by symbol = description, as IRC:22 Annex I lists them."""
    from scd.core.symbols import describe
    from scd.core import symfmt
    syms = symfmt.symbols_of(rec)
    rows = [[Paragraph(_rl(symfmt.sub(symfmt.esc(k), syms | symfmt._own(k))), MONO), "=", Paragraph(_esc(describe(k, module)), MONO)]
            for k in rec.values if describe(k, module)]
    return [Paragraph("where,", MONO), _lines_table(rows)] if rows else []


def _sample(rec: CalcRecord, module: str = "") -> list:
    """The worked calculation at one location, one line per variable: symbol = description = formula = value."""
    from scd.core import symfmt
    rows = []
    for r in symfmt.sample(rec, module):
        if "text" in r:
            rows.append([Paragraph(_rl(r["text"]), MONO), "", ""])
        else:
            d = [f"<i>{_rl(r['desc'])}</i>"] if r.get("desc") else []
            rows += _line(_rl(r["sym"]), d + [_rl(x) for x in r["parts"]], bold_last=False)
    if not rows:
        return []
    t = _lines_table(rows)
    t.setStyle(TableStyle([("SPAN", (0, k), (2, k)) for k, r in enumerate(rows) if r[1] == ""]))
    return [t]


def _case_table(recs_by_loc: dict, sample_loc: str) -> list:
    """IRC:22 Table I.1 with the applicable case marked, and where each case applies."""
    first = recs_by_loc[sample_loc]
    hdr = first.table[0]
    applies = {}
    for loc, r in recs_by_loc.items():
        for row in r.table[1:]:
            if row[-1].lower().startswith("applicable"):
                applies.setdefault(row[0], []).append(loc)
    from scd.modules.checks.uls import MP_FORMULA
    rows = [[Paragraph(_rl(f"<b>{h}</b>"), CELLC) for h in ("Case", "Position of plastic neutral axis",
                                                      "Value of x<sub>u</sub>", "Moment capacity M<sub>p</sub>", f"At {sample_loc}", "Applies at")]]
    for row in first.table[1:]:
        at = ", ".join(applies.get(row[0], [])) or "-"
        b = row[0] in applies
        c = int(row[0])
        from scd.core import symfmt
        S = lambda x: _rl(symfmt.fml(x, symfmt.symbols_of(first)))  # noqa: E731
        cells = [row[0], f"{row[1]} (Fig. I.{c})<br/>{S(row[2])}", S(MP_FORMULA[c][0]), S(MP_FORMULA[c][1]),
                 _esc(row[3]) + "<br/>" + row[4], _esc(at)]
        rows.append([Paragraph(("<b>%s</b>" if b else "%s") % x, CELL) for x in cells])
    t = Table(rows, colWidths=[12 * mm, 32 * mm, 30 * mm, 48 * mm, 28 * mm, 22 * mm], hAlign="LEFT")
    sty = [("GRID", (0, 0), (-1, -1), 0.5, colors.black), ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
    sty += [("BACKGROUND", (0, k), (-1, k), colors.HexColor("#E3F1E6")) for k, row in enumerate(first.table[1:], 1) if row[0] in applies]
    t.setStyle(TableStyle(sty))
    return [KeepTogether([Paragraph("<b>Table I.1 Positive moment capacity of composite section with full shear interaction</b> (IRC:22-2015)", MONO), t])]


def _loc_table(recs_by_loc: dict) -> Table:
    """S.No | Component | Unit | one column per location, as the IRC:SP:120 tables."""
    locs = list(recs_by_loc)
    order: list[tuple[str, str]] = []
    def add(sym, unit):
        if sym and (sym, unit) not in order and sym not in [o[0] for o in order]:
            order.append((sym, unit))
    for r in recs_by_loc.values():
        for k, (_, u) in r.values.items():
            add(k, u)
        for st in r.steps:
            if st.value is not None and st.sym:
                add(st.sym, st.unit)
    from scd.core import symfmt
    def val(r, sym):
        if sym in r.values:
            v, u = r.values[sym]
            return _rl(symfmt.num(v, u))
        for st in r.steps:
            if st.sym == sym and st.value is not None:
                return _rl(symfmt.num(st.value, st.unit))
        return "-"
    body = [[sym, u] + [val(recs_by_loc[l], sym) for l in locs] for sym, u in order]
    any_r = next(iter(recs_by_loc.values()))
    rs, ls = any_r.syms()
    if any_r.table:
        body.append(["Case (Table I.1)", "-"] + [next((row[0] for row in recs_by_loc[l].table[1:] if row[-1].lower().startswith("applicable")), "-") for l in locs])
    if rs not in [o[0] for o in order] and not (rs == "Result" and all(r.limit is None for r in recs_by_loc.values())):
        body.append([rs, any_r.unit] + [fnum(recs_by_loc[l].result) for l in locs])
    if any(r.limit is not None for r in recs_by_loc.values()):
        if ls not in [o[0] for o in order]:
            body.append([ls, any_r.unit] + [fnum(recs_by_loc[l].limit) for l in locs])
        body.append(["Ratio", "-"] + [f"{recs_by_loc[l].utilisation:.2f}" if recs_by_loc[l].utilisation is not None else "-" for l in locs])
        body.append(["Status", "-"] + [recs_by_loc[l].verdict.value for l in locs])
    if not body:
        return Spacer(1, 0)
    loc_w = (172 - 10 - 40 - 14) / max(len(locs), 1)
    rows = [[Paragraph("<b>S. No.</b>", CELLC), Paragraph("<b>Component</b>", CELLC), Paragraph("<b>Unit</b>", CELLC)]
            + [Paragraph(f"<b>{_esc(l)}</b>", CELLC) for l in locs]]
    for k, r in enumerate(body, 1):
        comp = _rl(symfmt.sub(symfmt.esc(r[0]), symfmt.symbols_of(any_r) | symfmt._own(r[0])))
        rows.append([Paragraph(str(k), CELLC), Paragraph(comp, CELLC), Paragraph(_u(r[1]) if r[1] != "-" else "-", CELLC)]
                    + [Paragraph(c if "</super>" in c else _esc(c), CELLC) for c in r[2:]])
    t = Table(rows, colWidths=[10 * mm, 40 * mm, 14 * mm] + [loc_w * mm] * len(locs), hAlign="LEFT", repeatRows=1)
    sty = [("GRID", (0, 0), (-1, -1), 0.5, colors.black), ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]
    if body and body[-1][0] == "Status":
        for j, l in enumerate(locs, 3):
            v = recs_by_loc[l].verdict
            c = {Verdict.OK: GREEN, Verdict.NOT_OK: RED, Verdict.WARN: AMBER}.get(v)
            if c is not None:
                sty.append(("TEXTCOLOR", (j, len(body)), (j, len(body)), c))
    t.setStyle(TableStyle(sty))
    return t


def _criterion(num: str, recs_by_loc: dict, module: str = "") -> list:
    """One criterion of a module: heading and clause in the margin, formula, one line per variable (symbol = description = working) at
    the governing location, Table I.1 where it applies, and every location in one table."""
    locs = list(recs_by_loc)
    util = {l: (r.utilisation if r.utilisation is not None else -1) for l, r in recs_by_loc.items()}
    sample = max(locs, key=lambda l: util[l]) if any(u >= 0 for u in util.values()) else locs[-1]
    rec = recs_by_loc[sample]
    from scd.core import symfmt
    body = [Paragraph(f"{num} {_rl(symfmt.text(_re.sub(r" \([^()]*\)$", "", rec.title)))}", CRIT)]
    if rec.formula and not rec.steps:
        from scd.core import symfmt
        body.append(Paragraph("<br/>".join(_rl(x) for x in symfmt.formula_lines(rec)), MONO))
    out = [_margin(body, rec.clause)]
    if len(locs) > 1:      # one line per variable: description, formula and value together (Viraj 2026-12-16)
        out += [Spacer(1, 1 * mm), Paragraph(f"At {sample}; the other locations are tabulated below.", MONO)]
    out += [Spacer(1, 1 * mm)] + _sample(rec, module)
    if rec.table and rec.key == "plastic_mp":
        out += [Spacer(1, 2 * mm)] + _case_table(recs_by_loc, sample)
    if rec.sketch.get("type") == "pna":
        from scd.report.sketch import pna_figure
        out += [Spacer(1, 1 * mm), _fig_image(pna_figure(rec.sketch), 150),
                Paragraph(f"Fig. I.{rec.sketch.get('case', 1)} Stress distribution at {sample}, plastic neutral axis {['within the slab', 'within the top flange', 'within the web'][rec.sketch.get('case', 1) - 1]} (IRC:22-2015 Annex I)", CENTER_S)]
    out += [Spacer(1, 2 * mm), _loc_table(recs_by_loc)]
    notes = {}
    for l, r in recs_by_loc.items():
        if r.note:
            notes.setdefault(r.note, []).append(l)
    for note, at in notes.items():
        lab = "" if len(locs) == 1 else (" (all locations)" if len(at) == len(locs) else f" ({', '.join(at)})")
        out.append(Paragraph(f"<i>Note{lab}:</i> {_rl(symfmt.text(note))}", MONO))
    if rec.basis:
        out.append(Paragraph(f"<i>Basis:</i> {_rl(symfmt.text(rec.basis))}", SMALL))
    out.append(Spacer(1, 5 * mm))
    return out


CENTER_S = ParagraphStyle("CenterS", parent=BODY, alignment=TA_CENTER, fontSize=7.5, leading=9, textColor=GREY)


def _group(results: dict) -> list[dict]:
    """Records of one module grouped by key across locations, in first-seen order."""
    groups: dict[str, dict] = {}
    for loc, recs in results.items():
        seen: dict[str, int] = {}
        for r in recs:
            seen[r.key] = seen.get(r.key, 0) + 1
            gk = f"{r.key}#{seen[r.key]}"
            groups.setdefault(gk, {})[loc] = r
    return list(groups.values())


# One ULS Design Check chapter, shear first (Viraj 2026-12-21/24, same order as the app's ULS Design Check tab): Vd
# decides whether V > 0.6 Vd, and so Md or Mdv; then each stage checks shear and then the moment.
ULS_MODS = ("uls_flexure", "uls_shear")
ULS_STAGES = [
    ("Design shear strength of the web, Vd", "IRC:24-2010 cl. 509.4; IRC:22-2015 cl. 603.3.3.2",
     "Shear is designed first: Vd = Vn/γm0, the lesser of plastic shear and shear buckling. It decides below whether "
     "V > 0.6 Vd, and so whether the moment capacity is Md or the reduced Mdv.",
     ("shear_plastic", "shear_buckling", "shear_tension_field", "shear_vd", "shear_end_panel")),
    ("Construction stage: bare steel girder, shear then flexure", "IRC:24-2010 cl. 509.4, 509.2, 509.3; IRC:22-2015 cl. 603.3.3.1",
     "The steel girder alone carries its self weight, the wet concrete and the construction load. Shear V ≤ Vd first, then "
     "the moment against Md,LT, reduced to Mdv where V > 0.6 Vd (IRC:24 cl. 509.2.1.2).",
     ("shear_construction", "steel_md", "ltb_mcr", "ltb_md", "flex_construction")),
    ("Service stage: composite section, shear then flexure", "IRC:22-2015 cl. 603.3.3.2, 603.3.3.3, Annex I",
     "The steel web carries all the shear; check V ≤ Vd, then the plastic moment Mp of Annex I, reduced to Mdv where "
     "V > 0.6 Vd.",
     ("shear_uls", "shear_seismic", "plastic_mp", "hybrid_rh", "shear_connection", "flex_uls", "flex_seismic")),
]


def _uls_chapter(ck: ChecksResult) -> list:
    mods = {m.key: m for m in CHECK_MODULES}
    codes = list(dict.fromkeys(c for k in ("uls_shear", "uls_flexure") for c in mods[k].codes))
    out = [PageBreak(), Paragraph("4. ULS Design Check: shear, then flexure (Modules 4 and 5)", H1),
           Paragraph(CHECK_INTRO["uls_shear"], BODY), Paragraph(CHECK_INTRO["uls_flexure"], BODY),
           Paragraph("; ".join(codes), SMALL), Spacer(1, 3 * mm)]
    res: dict = {}
    owner: dict = {}
    for mk in ("uls_shear", "uls_flexure"):
        for loc, recs in ck.results.get(mk, {}).items():
            res.setdefault(loc, []).extend(recs)
            for r in recs:
                owner.setdefault(r.key, mk)
    if res:
        out.append(Paragraph("Locations checked: " + ", ".join(res) + ".", MONO))
    groups = _group(res)
    key = lambda g: next(iter(g.values())).key
    used: set = set()
    stages = []
    for title, cl, intro, keys in ULS_STAGES:
        gs = [g for g in groups if key(g) in keys and id(g) not in used]
        used |= {id(g) for g in gs}
        stages.append((title, cl, intro, gs))
    rest = [g for g in groups if id(g) not in used]
    if rest:
        stages.append(("Other checks", "", "", rest))
    s = 0
    for title, cl, intro, gs in stages:
        if not gs:
            continue
        s += 1
        out += [Paragraph(f"4.{s} {title}", H2)] + ([Paragraph(cl, SMALL)] if cl else []) + ([Paragraph(intro, BODY)] if intro else [])
        for k, g in enumerate(gs, 1):
            out += _criterion(f"4.{s}.{k}", g, owner.get(key(g), "uls_flexure"))
    if not groups:
        out.append(Paragraph("No checks.", SMALL))
    return out


def _check_chapters(ck: ChecksResult) -> list:
    out = []
    for n, m in enumerate(CHECK_MODULES, 4):
        if m.key in ULS_MODS:
            if m.key == ULS_MODS[0]:
                out += _uls_chapter(ck)
            continue
        out += [PageBreak(), Paragraph(f"{n}. {m.name} (Module {n})", H1), Paragraph(CHECK_INTRO.get(m.key, ""), BODY),
                Paragraph("; ".join(m.codes), SMALL), Spacer(1, 3 * mm)]
        res = ck.results.get(m.key, {})
        if res:
            out.append(Paragraph("Locations checked: " + ", ".join(res) + ".", MONO))
        groups = _group(res)
        for k, g in enumerate(groups, 1):
            out += _criterion(f"{n}.{k}", g, m.key)
        if not groups:
            out.append(Paragraph("No checks.", SMALL))
    return out


def _references(p: Project, reports: list[SectionReport], ck: ChecksResult | None = None) -> list:
    clauses = [rec.clause for rec in run_design_data(p.design, next(iter(p.sections.values())).top[0].b, getattr(p, 'layout', None)).records]
    if ck:
        clauses += [r.clause for by in ck.results.values() for recs in by.values() for r in recs if r.clause]
    clauses += [rec.clause for r in reports for rec in r.records]
    clauses += [cite(*SECTION_REFS), cite(*CLASS_REFS), cite(*WEB_REFS), cite(*FORCE_REFS)]
    rows = [["Code", "Clause", "Provision used"]]
    for ref in sorted(refs_in(clauses), key=lambda x: (x.code, x.clause)):
        rows.append([ref.code, Paragraph(ref.clause, BODY), Paragraph(ref.title, BODY)])
    t = _table(rows, [32 * mm, 48 * mm, 94 * mm])
    t.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "LEFT"), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return [PageBreak(), Paragraph(f"{4 + len(CHECK_MODULES)}. Code references", H1),
            Paragraph("Clauses applied in this design note. IRC:22-2015 governs the steel-concrete composite girder; "
                      "IRC:24-2010 governs the steel girder alone during construction; IRC:SP:120-2018 is the "
                      "explanatory handbook to IRC:22 whose worked method is followed for the slender web.", BODY),
            Spacer(1, 3 * mm), t]


def _basis() -> list:
    out = [PageBreak(), Paragraph("Annex A. Basis of design", H1),
           Paragraph("Each method and assumption used in this note, the clause behind it and why it applies. Source: "
                     "<b>Code</b> = clause text checked in the code (IRC:22-2015 through IRC:SP:120-2018, which quotes "
                     "it); <b>Design note</b> = taken from the PP83-PP84-A design note where the IRC:22 text is not "
                     "available to check; <b>Assumption</b> = engineering choice to be confirmed.", BODY), Spacer(1, 3 * mm)]
    rows = [["Topic", "Method or assumption", "Clause", "Justification", "Source"]]
    for b in BASIS:
        rows.append([Paragraph(b.topic, SMALL), Paragraph(b.item, SMALL), Paragraph(b.clause, SMALL),
                     Paragraph(b.justification, SMALL), Paragraph(b.source, SMALL)])
    t = _table(rows, [20 * mm, 40 * mm, 30 * mm, 66 * mm, 16 * mm])
    t.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "LEFT"), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    out += [t, Spacer(1, 4 * mm), Paragraph("Points to confirm", H2)]
    out += [Paragraph(f"{k}. {x}", BODY) for k, x in enumerate(TO_CONFIRM, 1)]
    return out


def build_pdf(p: Project, reports: list[SectionReport], path: Path, checks: ChecksResult | None = None) -> None:
    ck = checks or run_checks(p)
    _NumberedCanvas.header_text = (f"{p.info.project or 'Project'} - {p.info.structure or ''}  |  "
                                   f"{APP_NAME} v{__version__} (draft, under QA)")
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=20 * mm, bottomMargin=18 * mm, title="Design note", author=APP_NAME)
    story = (_cover(p) + _contents(reports) + _design_data(p) + _section_props(reports) + _classification(reports)
             + _forces(p) + _checks_summary(ck) + _check_chapters(ck) + _references(p, reports, ck) + _basis())
    doc.build(story, canvasmaker=_NumberedCanvas)
