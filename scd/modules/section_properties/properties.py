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


@dataclass
class ComponentRow:
    name: str
    b: float
    h: float
    A: float
    y: float          # centroid above bottom of steel
    Ay: float
    lever: float      # y - NA
    Ah2: float
    I0: float         # own second moment b h^3 / 12
    I_total: float    # I0 + A h^2


def component_rows(rects: list[Rect], yna: float) -> list[ComponentRow]:
    out = []
    for r in rects:
        A = r.b * r.h
        lever = r.yc - yna
        I0 = r.b * r.h ** 3 / 12
        out.append(ComponentRow(r.name, r.b, r.h, A, r.yc, A * r.yc, lever, A * lever ** 2, I0, I0 + A * lever ** 2))
    return out
