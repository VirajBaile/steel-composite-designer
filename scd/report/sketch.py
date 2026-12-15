"""To-scale cross-section sketch, shared by the GUI and the PDF report."""
from __future__ import annotations

from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from scd.modules.section_properties.geometry import Deck, IGirder

STEEL = "#B8BEC6"
EDGE = "#2F3640"
CONCRETE = "#E6E1D3"
HOLE = "#D64545"


def _fmt(v: float) -> str:
    return f"{v:g}"


def section_figure(g: IGirder, deck: Deck | None = None, hole: tuple[float, float] | None = None,
                   dims: bool = True, size: tuple[float, float] = (5.0, 5.0)) -> Figure:
    fig = Figure(figsize=size, dpi=100)
    ax = fig.add_subplot(111)
    ax.set_aspect("equal")
    ax.axis("off")
    fs = 8

    width0 = max([p.b for p in g.top + g.bottom] + ([deck.b_eff] if deck else []))
    lx = width0 / 2 + 80          # label column, right of everything
    step = 0.05 * g.depth          # vertical spacing between stacked labels

    def plate(x0, y0, w, h, color=STEEL, **kw):
        ax.add_patch(Rectangle((x0, y0), w, h, facecolor=color, edgecolor=EDGE, linewidth=0.8, **kw))

    def label(x_edge, y_mid, y_text, text):
        ax.annotate(text, xy=(x_edge, y_mid), xytext=(lx, y_text), va="center", fontsize=fs,
                    arrowprops=dict(arrowstyle="-", color="#7A828C", linewidth=0.6))

    # bottom flanges: first plate adjacent to web, building downward from the web
    y = g.t_bottom
    for i, p in enumerate(g.bottom):
        y -= p.t
        plate(-p.b / 2, y, p.b, p.t)
        if dims:
            label(p.b / 2, y + p.t / 2, (len(g.bottom) - 1 - i) * step + p.t / 2,
                  f"{_fmt(p.b)} x {_fmt(p.t)}")
    web_bot, web_top = g.t_bottom, g.t_bottom + g.web_d
    plate(-g.web_t / 2, web_bot, g.web_t, g.web_d)
    if dims:
        ax.text(g.web_t / 2 + 40, (web_bot + web_top) / 2, f"{_fmt(g.web_d)} x {_fmt(g.web_t)}",
                va="center", fontsize=fs)
    y = web_top
    for i, p in enumerate(g.top):
        plate(-p.b / 2, y, p.b, p.t)
        if dims:
            label(p.b / 2, y + p.t / 2, web_top - (i + 1) * step, f"{_fmt(p.b)} x {_fmt(p.t)}")
        y += p.t
    if hole is not None:
        s, L = hole
        ax.add_patch(Rectangle((-g.web_t / 2, web_top - s - L), g.web_t, L, facecolor=HOLE,
                               edgecolor=HOLE, hatch="////", linewidth=0.8))
        if dims:
            ax.text(-g.web_t / 2 - 40, web_top - s - L / 2, f"ineffective {L:.0f}", ha="right",
                    va="center", fontsize=fs, color=HOLE)
    top = g.depth
    width = max([p.b for p in g.top + g.bottom])
    if deck is not None:
        soffit = g.depth + deck.haunch
        plate(-deck.b_eff / 2, soffit, deck.b_eff, deck.t, color=CONCRETE, hatch="..")
        top = soffit + deck.t
        width = max(width, deck.b_eff)
        if dims:
            ax.text(0, top + 40, f"{_fmt(deck.b_eff)} x {_fmt(deck.t)}", ha="center", va="bottom", fontsize=fs)
    pad = 0.12 * max(width, top)
    ax.set_xlim(-width / 2 - pad, lx + 0.3 * width + pad)
    ax.set_ylim(-g.t_bottom * 0 - pad, top + pad)
    fig.tight_layout()
    return fig


def web_revision_figure(g: IGirder, r, size: tuple[float, float] = (6.4, 4.2)) -> Figure:
    """Girder with the non-effective web zone and the linear stress diagram (design note sheet 3A)."""
    fig = Figure(figsize=size, dpi=100)
    ax = fig.add_subplot(111)
    ax.axis("off")
    fs = 7.5
    yW = g.t_bottom + g.web_d            # top of web, y up from the bottom of steel
    yN = yW - r.comp_web
    # schematic girder (widths not to scale), true vertical scale
    D = g.depth
    fw = 0.32 * D
    ax.add_patch(Rectangle((-fw / 2, yW), fw, max(g.t_top, 0.012 * D), facecolor=STEEL, edgecolor=EDGE, lw=.8))
    ax.add_patch(Rectangle((-fw * .6, 0), fw * 1.2, max(g.t_bottom, 0.012 * D), facecolor=STEEL, edgecolor=EDGE, lw=.8))
    tw = 0.025 * D
    ax.add_patch(Rectangle((-tw / 2, g.t_bottom), tw, g.web_d, facecolor=STEEL, edgecolor=EDGE, lw=.8))
    ax.add_patch(Rectangle((-tw, yW - r.end), 2 * tw, r.excess, facecolor="white", edgecolor=HOLE, hatch="////", lw=.8))
    ax.annotate("non-effective zone", xy=(tw, yW - r.start - r.excess / 2), xytext=(0.25 * D, yW - r.start - r.excess / 2),
                va="center", fontsize=fs, color=HOLE, arrowprops=dict(arrowstyle="-", color=HOLE, lw=.6))
    # neutral axis
    xa, cw = 1.05 * D, 0.28 * D
    ax.plot([-0.3 * D, xa + 0.55 * D], [yN, yN], color="#2E7D32", lw=.8, ls="-.")
    ax.text(-0.3 * D, yN + 0.015 * D, "elastic NA of gross steel section", fontsize=fs, color="#2E7D32")
    # stress diagram
    ct = cw * r.below_na / r.comp_web
    ax.plot([xa, xa], [-0.03 * D, yW + 0.05 * D], color=EDGE, lw=1)
    ax.fill([xa, xa - cw, xa], [yW, yW, yN], color="#D6E6FB", ec="#1565C0", lw=.9)
    ax.fill([xa, xa + ct, xa], [yN, g.t_bottom, g.t_bottom], color="#FDE7D6", ec="#E06A10", lw=.9)
    xs = lambda y: xa - cw * (y - yN) / (yW - yN)  # noqa: E731
    yS, yE = yW - r.start, yW - r.end
    ax.fill([xa, xs(yS), xs(yE), xa], [yS, yS, yE, yE], facecolor="white", edgecolor=HOLE, hatch="////", lw=.8)
    for y in (yW, g.t_bottom):
        ax.plot([tw, xa], [y, y], color="#9AA3B0", lw=.5, ls=":")

    def vdim(x, y1, y2, text, side=-1, color=EDGE):
        ax.annotate("", xy=(x, y1), xytext=(x, y2), arrowprops=dict(arrowstyle="<->", color=color, lw=.7))
        ax.text(x + side * 0.02 * D, (y1 + y2) / 2, text, fontsize=fs, color=color, va="center",
                ha="right" if side < 0 else "left")

    xl = xa - cw - 0.06 * D
    vdim(xl, yW, yS, f"0.4 dc = {r.start:,.0f}")
    vdim(xl, yS, yE, f"{r.excess:,.0f}", color=HOLE)
    vdim(xl, yE, yN, f"0.6 dc = {r.lower_eff:,.0f}")
    xr = xa + max(ct, 0.1 * D) + 0.06 * D
    vdim(xr, yW, yN, f"{r.comp_web:,.0f} (compression)", side=1)
    vdim(xr, yN, g.t_bottom, f"{r.below_na:,.0f} (tension)", side=1)
    ax.set_xlim(-0.35 * D, xa + 0.75 * D)
    ax.set_ylim(-0.06 * D, D * 1.06)
    fig.tight_layout()
    return fig


def pna_figure(s: dict, size: tuple[float, float] = (6.4, 3.6)) -> Figure:
    """Composite section with the plastic neutral axis at xu and the stress blocks (IRC:22 Fig. I.1 to I.3)."""
    fig = Figure(figsize=size)
    ax = fig.add_axes([0.02, 0.04, 0.96, 0.92])
    beff, ds, h, bf, tf, tw, dw, bb, tb, xu = (s[k] for k in ("beff", "ds", "haunch", "bf", "tf", "tw", "dw", "bb", "tb", "xu"))
    D = ds + h + tf + dw + tb
    sx = 1.0                                    # draw true to scale, centred on x = 0
    def rect(x0, y0, w, hh, fc, ec="#33475B", lw=0.8, hatch=None):
        ax.add_patch(Rectangle((x0, y0), w, hh, facecolor=fc, edgecolor=ec, lw=lw, hatch=hatch))
    y = 0.0                                     # y measured downwards from the top of the slab
    rect(-beff / 2, -ds, beff, ds, "#D9DDE3")
    if h:
        rect(-bf / 2, -ds - h, bf, h, "#D9DDE3")
    rect(-bf / 2, -(ds + h + tf), bf, tf, "#4A90D9")
    rect(-tw / 2, -(ds + h + tf + dw), max(tw, beff / 300), dw, "#4A90D9")
    rect(-bb / 2, -D, bb, tb, "#4A90D9")
    # plastic neutral axis
    ax.plot([-beff / 2 - 0.08 * beff, beff / 2 + 0.08 * beff], [-xu, -xu], color="#B3261E", lw=1.4, ls="--")
    ax.annotate(f"PNA, xu = {xu:,.0f} mm", (beff / 2 + 0.09 * beff, -xu), color="#B3261E", fontsize=8, va="center")
    ax.annotate("", (-beff / 2 - 0.12 * beff, 0), (-beff / 2 - 0.12 * beff, -xu),
                arrowprops=dict(arrowstyle="<->", color="#B3261E", lw=0.8))
    ax.annotate(f"beff = {beff:,.0f}", (0, 0.03 * D), ha="center", fontsize=7.5, color="#33475B")
    ax.annotate(f"ds = {ds:,.0f}", (beff / 2 + 0.02 * beff, -ds / 2), fontsize=7.5, va="center", color="#33475B")
    ax.annotate(f"{bf:,.0f} × {tf:,.0f}", (bf / 2 + 0.02 * beff, -(ds + h + tf / 2)), fontsize=7, va="center", color="#33475B")
    ax.annotate(f"web {dw:,.0f} × {tw:,.0f}", (tw / 2 + 0.02 * beff, -(ds + h + tf + dw / 2)), fontsize=7, va="center", color="#33475B")
    ax.annotate(f"{bb:,.0f} × {tb:,.0f}", (bb / 2 + 0.02 * beff, -D + tb / 2), fontsize=7, va="center", color="#33475B")
    ax.annotate(f"Case {s.get('case', '')}: compression above the PNA, tension below", (0, -D - 0.08 * D), ha="center",
                fontsize=7.5, color="#6B7280")
    ax.set_xlim(-beff / 2 - 0.2 * beff, beff / 2 + 0.45 * beff)
    ax.set_ylim(-D - 0.14 * D, 0.1 * D)
    ax.set_aspect("auto")
    ax.axis("off")
    return fig
