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
