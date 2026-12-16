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
    ax.text(-0.3 * D, yN + 0.015 * D, ("elastic NA of gross steel section" if getattr(r, "method", "amd1") == "sp120" else "elastic NA of effective steel section"), fontsize=fs, color="#2E7D32")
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


def pna_figure(s: dict, size: tuple[float, float] = (7.2, 3.2)) -> Figure:
    """Composite section with the plastic neutral axis at xu and the plastic stress blocks, as IRC:22 Fig. I.1 to I.3."""
    fig = Figure(figsize=size)
    ax = fig.add_axes([0.01, 0.02, 0.98, 0.96])
    beff, ds, h, bf, tf, tw, dw, bb, tb, xu = (s[k] for k in ("beff", "ds", "haunch", "bf", "tf", "tw", "dw", "bb", "tb", "xu"))
    case = s.get("case", 1)
    D = ds + h + tf + dw + tb
    W = 2.2 * D                                  # drawing width units; section drawn with beff scaled to 0.9 D
    k = 0.9 * D / beff
    cx = 0.45 * D

    def rect(x0, y0, w, hh, fc, lw=0.6):
        ax.add_patch(Rectangle((x0, y0), w, hh, facecolor=fc, edgecolor="#33475B", lw=lw))
    rect(cx - beff * k / 2, -ds, beff * k, ds, "#D9DDE3")
    rect(cx - bf * k / 2, -(ds + h + tf), bf * k, tf, "#4A90D9")
    rect(cx - max(tw * k, D / 250) / 2, -(ds + h + tf + dw), max(tw * k, D / 250), dw, "#4A90D9")
    rect(cx - bb * k / 2, -D, bb * k, tb, "#4A90D9")
    bx, bw = 1.55 * D, 0.16 * D
    cbot = 0.8 * xu if case == 1 else ds
    rect(bx - bw, -cbot, bw, cbot, "#C9CED6", 0.5)
    ax.text(bx - bw - 0.02 * D, -cbot / 2, r"$F_{cc}$", ha="right", va="center", fontsize=7.5)
    top_s = ds + h
    if case == 1:
        rect(bx, -D, bw, D - top_s, "#9EC3EC", 0.5)
        ax.text(bx + bw + 0.02 * D, -(top_s + D) / 2, r"$F_{st} = A_s f_y/\gamma_m$", va="center", fontsize=7.5)
    else:
        rect(bx - bw, -xu, bw, xu - top_s, "#F2C4C4", 0.5)
        ax.text(bx - bw - 0.02 * D, -(top_s + xu) / 2, r"$F_{sc}$", ha="right", va="center", fontsize=7.5)
        rect(bx, -D, bw, D - xu, "#9EC3EC", 0.5)
        ax.text(bx + bw + 0.02 * D, -(xu + D) / 2, r"$F_{st}\ (f_y/\gamma_m)$", va="center", fontsize=7.5)
    ax.plot([bx, bx], [0.04 * D, -D - 0.04 * D], color="#33475B", lw=0.7)
    ax.plot([-0.05 * D, W * 0.95], [-xu, -xu], color="#B3261E", lw=1.1, ls="--")
    ax.text(-0.05 * D, -xu + 0.02 * D, "PNA", color="#B3261E", fontsize=7.5, va="bottom")
    ax.annotate("", (1.02 * D, 0), (1.02 * D, -xu), arrowprops=dict(arrowstyle="<->", color="#B3261E", lw=0.8))
    ax.text(1.05 * D, -xu / 2, f"$x_u$ = {xu:,.0f} mm", color="#B3261E", fontsize=7.5, va="center", ha="left", rotation=90)
    ax.text(cx, 0.04 * D, f"$b_{{eff}}$ = {beff:,.0f}", ha="center", fontsize=7, color="#33475B")
    ax.text(cx - beff * k / 2 + 0.02 * D, -ds / 2, f"$d_s$ = {ds:,.0f}", fontsize=7, va="center", ha="left", color="#33475B")
    ax.text(bx, -D - 0.12 * D, "compression ←  |  → tension", ha="center", fontsize=7, color="#6B7280")
    ax.set_xlim(-0.1 * D, W)
    ax.set_ylim(-D - 0.18 * D, 0.12 * D)
    ax.axis("off")
    return fig
