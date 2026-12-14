"""Section properties for each construction/service stage."""
from __future__ import annotations

from .geometry import Deck, IGirder
from .properties import Rect, SectionProps, rect_props


def _check(g: IGirder) -> None:
    errors = g.validate()
    if errors:
        raise ValueError(" ".join(errors))


def steel_rects(g: IGirder, web_hole: tuple[float, float] | None = None) -> list[Rect]:
    """Rectangles of the steel girder, y from bottom of steel.

    web_hole = (start below top of web, length) of the ineffective web strip.
    """
    rects: list[Rect] = []
    # top plates: the first (adjacent to web) sits lowest
    y_web_top = g.t_bottom + g.web_d
    y = y_web_top
    for i, p in enumerate(g.top, 1):
        rects.append(Rect(f"Top flange {i}", p.b, p.t, y + p.t / 2))
        y += p.t
    if web_hole is None:
        rects.append(Rect("Web", g.web_t, g.web_d, g.t_bottom + g.web_d / 2))
    else:
        s, L = web_hole
        if s < 0 or L <= 0 or s + L > g.web_d:
            raise ValueError("Ineffective web strip lies outside the web.")
        rects.append(Rect("Web above hole", g.web_t, s, y_web_top - s / 2))
        h2 = g.web_d - s - L
        rects.append(Rect("Web below hole", g.web_t, h2, g.t_bottom + h2 / 2))
    y = g.t_bottom
    for i, p in enumerate(g.bottom, 1):
        rects.append(Rect(f"Bottom flange {i}", p.b, p.t, y - p.t / 2))
        y -= p.t
    return rects


def steel_props(g: IGirder, web_hole: tuple[float, float] | None = None) -> SectionProps:
    _check(g)
    return rect_props(steel_rects(g, web_hole), g.depth)


def composite_props(g: IGirder, deck: Deck, m: float,
                    web_hole: tuple[float, float] | None = None) -> SectionProps:
    """Transformed composite section; slab width b_eff/m. Moduli in steel units."""
    _check(g)
    errors = deck.validate()
    if m <= 0:
        errors.append("Modular ratio must be greater than 0.")
    if errors:
        raise ValueError(" ".join(errors))
    rects = composite_rects(g, deck, m, web_hole)
    return rect_props(rects, g.depth, deck_top=g.depth + deck.haunch + deck.t)


def composite_rects(g: IGirder, deck: Deck, m: float,
                    web_hole: tuple[float, float] | None = None) -> list[Rect]:
    soffit = g.depth + deck.haunch
    return steel_rects(g, web_hole) + [Rect("Deck slab / m", deck.b_eff / m, deck.t, soffit + deck.t / 2)]
