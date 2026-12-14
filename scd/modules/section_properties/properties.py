"""Elastic properties of a section built from rectangles."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Rect:
    name: str
    b: float   # width (already transformed for concrete), mm
    h: float   # height, mm
    yc: float  # centroid above bottom of steel, mm


@dataclass
class SectionProps:
    A: float
    I: float
    yna: float           # NA above bottom of steel
    depth_steel: float
    ybot: float
    ytop_girder: float
    Zbot: float
    Ztop_girder: float
    ytop_deck: float | None = None
    Ztop_deck: float | None = None


def rect_props(rects: list[Rect], depth_steel: float, deck_top: float | None = None) -> SectionProps:
    A = sum(r.b * r.h for r in rects)
    if A <= 0:
        raise ValueError("Section has no area.")
    yna = sum(r.b * r.h * r.yc for r in rects) / A
    I = sum(r.b * r.h ** 3 / 12 + r.b * r.h * (r.yc - yna) ** 2 for r in rects)
    ytop = depth_steel - yna
    props = SectionProps(A=A, I=I, yna=yna, depth_steel=depth_steel, ybot=yna,
                         ytop_girder=ytop, Zbot=I / yna, Ztop_girder=I / ytop)
    if deck_top is not None:
        props.ytop_deck = deck_top - yna
        props.Ztop_deck = I / props.ytop_deck
    return props
