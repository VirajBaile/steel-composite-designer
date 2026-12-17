"""Bridge layout: the whole-structure geometry of Module 1 (v0.13).

Spans and supports, girders, splices, section zones and tapers, cross frames, end diaphragms,
bearings, seismic stoppers and stiffeners. The layout is for understanding the whole structure and
listing what is to be designed; the design itself still runs on the sections defined in Module 2.

Coordinates (mm): x runs along girder G1 (the reference girder, as drawn in the longitudinal
elevation) from the start of G1; y runs across, from G1 towards the last girder. Supports are square
to the girders: no skew (Viraj, 2026-12-15: straight or curved only).
Defaults are read from drawings 24027-ROB3-SUP-PP83 & PP84-01 and -02 (R0).
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass, field

SPAN_TYPES = {"simple": "Simply supported", "continuous": "Continuous"}
ALIGNMENTS = {"straight": "Straight", "curved": "Curved in plan"}
BEARINGS_UNDER = {"girders": "Under each girder", "diaphragm": "Under the end diaphragm"}
END_DIAPHRAGMS = {"plate": "Solid plate girder / I beam", "frame": "Cross frame"}
LONG_STIFF_TYPES = {"flat": "Flat", "angle": "Angle", "tee": "Tee"}


@dataclass
class Zone:
    section: str            # a section defined in Module 2
    length: float           # constant part, mm (the last zone runs to the girder end)
    taper: float = 0.0      # transition into the next zone, mm (0 = change at a point)


def _pp83_zones() -> list[Zone]:
    # Sheet 02: bottom flange 600x50 at the ends, 800x50 in the middle, 1 500 mm transitions starting 750 mm
    # clear of Splice-1 (placeholder). A splice never sits on a taper (Viraj, v0.13.3).
    return [Zone("End", 10820.0, 1500.0), Zone("Mid", 31500.0, 1500.0), Zone("End", 0.0, 0.0)]


@dataclass
class Layout:
    # Spans and supports
    span_type: str = "simple"
    spans: list[float] = field(default_factory=lambda: [57174.0])      # bearing c/c of each span, along G1
    alignment: str = "straight"
    radius: float = 0.0                       # plan radius of G1 when curved, mm
    bearings_under: str = "girders"
    n_bearings: int = 11                      # per support line
    # Girders and splices
    splices: list[float] = field(default_factory=lambda: [10070.0, 22070.0, 34070.0, 46070.0])
    zones: list[Zone] = field(default_factory=_pp83_zones)
    # Diaphragms, bracing and stoppers
    end_diaphragm: str = "plate"
    bracing_x: list[float] = field(default_factory=lambda: [2570.0 + 5000.0 * k for k in range(11)])
    long_stopper_girders: list[int] = field(default_factory=lambda: list(range(1, 12)))   # at both ends
    trans_stopper_bays: list[int] = field(default_factory=lambda: [2, 4, 7, 9])          # at each end support
    # Stiffeners
    bstiff_pairs: int = 1                     # bearing stiffener pairs at each bearing (sheet 02: 287.5x20)
    vstiff_spacing: float = 2500.0            # intermediate vertical stiffeners (sheet 02: 170x16 at 2 500 typ.)
    n_long_stiff: int = 0
    long_stiff_type: str = "flat"
    long_stiff_b: float = 150.0
    long_stiff_t: float = 16.0
    long_stiff_pos: float = 0.2               # first stiffener from the top of the web, fraction of web depth

    # ----- derived
    def girder_length(self, bearing_to_end: float) -> float:
        return sum(self.spans) + 2 * bearing_to_end

    def effective_spans(self) -> list[tuple[str, float]]:
        """IRC:22 cl. 603.2.2, Fig. 6b: Lo of each span and interior support of a continuous girder (mm).
        Outer spans 0.8 L, inner spans 0.7 L, interior supports 0.25 (L1 + L2). A simple span gives Lo = L."""
        n = len(self.spans)
        if self.span_type != "continuous" or n < 2:
            return [(f"Span {k}", L) for k, L in enumerate(self.spans, 1)]
        out: list[tuple[str, float]] = []
        for k, L in enumerate(self.spans, 1):
            out.append((f"Span {k}", (0.8 if k in (1, n) else 0.7) * L))
            if k < n:
                out.append((f"Support {k + 1}", 0.25 * (L + self.spans[k])))
        return out

    def support_x(self, bearing_to_end: float) -> list[float]:
        xs, x = [bearing_to_end], bearing_to_end
        for s in self.spans:
            x += s
            xs.append(x)
        return xs

    def validate(self, sections: dict, bearing_to_end: float = 500.0, n_girders: int = 11,
                 plate_half: list[float] | None = None) -> list[str]:
        """plate_half: half the cover plate length of each splice, so the whole splice stays clear of a taper."""
        e: list[str] = []
        nums = [*self.spans, self.radius, *self.splices, *self.bracing_x,
                self.vstiff_spacing, self.long_stiff_b, self.long_stiff_t, self.long_stiff_pos,
                *(z.length for z in self.zones), *(z.taper for z in self.zones)]
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in nums):
            return ["All layout values must be finite numbers."]
        if self.span_type not in SPAN_TYPES:
            e.append(f"Unknown span type '{self.span_type}'.")
        if not self.spans or min(self.spans) <= 0:
            e.append("Every span (bearing c/c) must be greater than 0 m.")
        if self.span_type == "continuous" and len(self.spans) < 2:
            e.append("A continuous girder needs at least two spans.")
        if self.span_type == "simple" and len(self.spans) != 1:
            e.append("A simply supported girder has one span; choose Continuous for more.")
        if self.alignment not in ALIGNMENTS:
            e.append(f"Unknown alignment '{self.alignment}'.")
        elif self.alignment == "curved" and self.radius <= 0:
            e.append("Give the plan radius of a curved girder (greater than 0 m).")
        if self.bearings_under not in BEARINGS_UNDER:
            e.append(f"Unknown bearing position '{self.bearings_under}'.")
        if self.n_bearings < 1:
            e.append("At least one bearing per support is needed.")
        if self.end_diaphragm not in END_DIAPHRAGMS:
            e.append(f"Unknown end diaphragm type '{self.end_diaphragm}'.")
        L = self.girder_length(bearing_to_end) if self.spans and min(self.spans) > 0 else 0
        if any(b <= a for a, b in zip(self.splices, self.splices[1:])):
            e.append("Splice distances must increase from the start of the girder.")
        if L and any(not 0 < x < L for x in self.splices):
            e.append(f"Every splice must lie on the girder (between 0 and {L / 1000:.3f} m from its start).")
        if any(b <= a for a, b in zip(self.bracing_x, self.bracing_x[1:])):
            e.append("Cross frame distances must increase from the start of the girder.")
        if L and any(not 0 < x < L for x in self.bracing_x):
            e.append(f"Every cross frame must lie on the girder (between 0 and {L / 1000:.3f} m).")
        if not self.zones:
            e.append("Give at least one section zone.")
        for i, z in enumerate(self.zones, 1):
            if z.section not in sections:
                e.append(f"Zone {i}: section '{z.section}' is not defined in Module 2 (Sections).")
            if z.length < 0 or z.taper < 0:
                e.append(f"Zone {i}: lengths cannot be negative.")
            if i < len(self.zones) and z.length <= 0:
                e.append(f"Zone {i}: the constant length must be greater than 0 (only the last zone runs to the end).")
        if L and self.zones and sum(z.length + z.taper for z in self.zones[:-1]) >= L:
            e.append("The section zones are longer than the girder.")
        x = 0.0
        for k, z in enumerate(self.zones[:-1], 1):          # a splice never sits on a taper (Viraj, v0.13.3)
            x += z.length
            for j, s in enumerate(self.splices, 1):
                h = plate_half[j - 1] if plate_half and j <= len(plate_half) else 0.0
                if z.taper > 0 and x < s + h and s - h < x + z.taper and not (x < s < x + z.taper):
                    e.append(f"Splice {j} cover plates ({(s - h) / 1000:.3f} to {(s + h) / 1000:.3f} m) run onto the taper "
                             f"after zone {k} ({x / 1000:.3f} to {(x + z.taper) / 1000:.3f} m). Keep the whole splice "
                             "in an end or mid zone.")
                if z.taper > 0 and x < s < x + z.taper:
                    e.append(f"Splice {j} at {s / 1000:.3f} m sits on the taper after zone {k} "
                             f"({x / 1000:.3f} to {(x + z.taper) / 1000:.3f} m). Move the splice or the taper: "
                             "a splice must be in an end or mid zone, never on a taper.")
            x += z.taper
        if any(not 1 <= g <= n_girders for g in self.long_stopper_girders):
            e.append(f"Longitudinal stoppers: girder numbers must be 1 to {n_girders}.")
        if any(not 1 <= b <= n_girders - 1 for b in self.trans_stopper_bays):
            e.append(f"Transverse stoppers: bay numbers must be 1 to {n_girders - 1}.")
        if self.bstiff_pairs < 0 or self.n_long_stiff < 0:
            e.append("Stiffener counts cannot be negative.")
        if self.vstiff_spacing < 0:
            e.append("Vertical stiffener spacing cannot be negative (0 = none).")
        if self.n_long_stiff:
            if self.long_stiff_type not in LONG_STIFF_TYPES:
                e.append(f"Unknown longitudinal stiffener type '{self.long_stiff_type}'.")
            if min(self.long_stiff_b, self.long_stiff_t) <= 0:
                e.append("Longitudinal stiffener size must be greater than 0 mm.")
            if not 0 < self.long_stiff_pos < 1:
                e.append("Longitudinal stiffener position must be a fraction of the web depth between 0 and 1.")
        return e


def _num(v) -> float:
    if isinstance(v, bool) or v is None:
        raise ValueError(f"expected a number, got {v!r}")
    return float(v)


def _int(v) -> int:
    n = _num(v)
    if n != int(n):
        raise ValueError(f"expected a whole number, got {v!r}")
    return int(n)


def layout_from_dict(d: dict | None) -> Layout:
    if not d:
        return Layout()
    base = dataclasses.asdict(Layout())
    out = {}
    for f in dataclasses.fields(Layout):
        v = d.get(f.name, base[f.name])
        if f.name == "zones":
            out[f.name] = [Zone(str(z["section"]), _num(z["length"]), _num(z.get("taper", 0))) for z in v]
        elif f.name in ("spans", "splices", "bracing_x"):
            out[f.name] = [_num(x) for x in v]
        elif f.name in ("long_stopper_girders", "trans_stopper_bays"):
            out[f.name] = [_int(x) for x in v]
        elif f.type == "str":
            out[f.name] = str(v)
        elif f.type == "int":
            out[f.name] = _int(v)
        else:
            out[f.name] = _num(v)
    return Layout(**out)


# ----- whole-bridge plan, shared by the 3D view, the components list and later drawings
def _what_changes(a, b) -> str:
    parts = []
    if abs(a.web_d - b.web_d) > 1e-6:
        parts.append("web depth")
    if [(p.b, p.t) for p in a.top] != [(p.b, p.t) for p in b.top]:
        parts.append("top flange")
    if [(p.b, p.t) for p in a.bottom] != [(p.b, p.t) for p in b.bottom]:
        parts.append("bottom flange")
    if abs(a.web_t - b.web_t) > 1e-6:
        parts.append("web thickness")
    return ", ".join(parts) or "no change"


def girder_plan(p) -> dict:
    lay, d = p.layout, p.design
    L = lay.girder_length(d.bearing_to_end)
    girders = []
    for i in range(d.n_girders):
        y = i * d.spacing
        x0, x1 = 0.0, L
        girders.append({"i": i + 1, "name": f"G{i + 1}", "y": y, "x0": x0, "x1": x1, "length": x1 - x0})
    zones, x = [], 0.0
    for k, z in enumerate(lay.zones):
        last = k == len(lay.zones) - 1
        x1 = L if last else x + z.length
        zones.append({"kind": "section", "section": z.section, "x0": x, "x1": x1})
        x = x1
        if not last and z.taper > 0:
            nxt = lay.zones[k + 1].section
            a, b = p.sections.get(z.section), p.sections.get(nxt)
            what = _what_changes(a, b) if a and b else ""
            zones.append({"kind": "taper", "from": z.section, "to": nxt, "x0": x, "x1": x + z.taper, "what": what})
            x += z.taper
    return {"length": L, "girders": girders, "zones": zones, "supports": lay.support_x(d.bearing_to_end)}


def _vstiff_per_girder(lay: Layout) -> int:
    if lay.vstiff_spacing <= 0:
        return 0
    return sum(max(math.ceil(s / lay.vstiff_spacing - 1e-9) - 1, 0) for s in lay.spans)


def components(p) -> list[dict]:
    """Every component of the structure, how many there are, and which module designs it."""
    lay, d = p.layout, p.design
    n, bays = d.n_girders, d.n_girders - 1
    nsup = len(lay.spans) + 1
    ends = 2
    frame_end = lay.end_diaphragm == "frame"
    out = [
        {"key": "girders", "name": "Longitudinal girders", "count": n, "module": "Modules 2 and 4 to 10",
         "note": f"{len(lay.splices) + 1} pieces each, {len(lay.zones)} section zones"},
        {"key": "splices", "name": "Field splices (bolted)", "count": n * len(lay.splices), "module": "Modules 11 and 12",
         "note": f"{len(lay.splices)} per girder"},
        {"key": "cross_frames", "name": "Intermediate cross frames", "count": bays * len(lay.bracing_x), "module": "Module 14",
         "note": f"{len(lay.bracing_x)} lines x {bays} bays"},
        {"key": "end_diaphragms", "name": "End diaphragms (" + ("cross frames" if frame_end else "plate girders") + ")",
         "count": ends * bays, "module": "Module 14" if frame_end else "Module 13", "note": f"{bays} bays at each end"},
        {"key": "bearings", "name": "Bearings", "count": nsup * lay.n_bearings, "module": "Reactions from Module 3 (Forces)",
         "note": BEARINGS_UNDER.get(lay.bearings_under, "")},
        {"key": "bearing_stiffeners", "name": "Bearing stiffener pairs", "count": nsup * lay.n_bearings * lay.bstiff_pairs
         if lay.bearings_under == "girders" else 0, "module": "Module 9", "note": f"{lay.bstiff_pairs} pair(s) per bearing"},
        {"key": "vertical_stiffeners", "name": "Intermediate vertical stiffener pairs", "count": n * _vstiff_per_girder(lay),
         "module": "Module 9", "note": f"at {lay.vstiff_spacing:g} mm" if lay.vstiff_spacing else "none"},
        {"key": "connection_stiffeners", "name": "Connection stiffener pairs at cross frames", "count": n * len(lay.bracing_x),
         "module": "Module 14", "note": "full depth, welded to both flanges"},
        {"key": "long_stiffeners", "name": "Longitudinal web stiffeners", "count": n * lay.n_long_stiff,
         "module": "Planned (not designed yet)", "note": LONG_STIFF_TYPES.get(lay.long_stiff_type, "") if lay.n_long_stiff else "none"},
        {"key": "long_stoppers", "name": "Longitudinal seismic stoppers", "count": ends * len(lay.long_stopper_girders),
         "module": "Module 15", "note": "girders " + ", ".join(f"G{g}" for g in lay.long_stopper_girders)},
        {"key": "trans_stoppers", "name": "Transverse seismic stoppers", "count": ends * 2 * len(lay.trans_stopper_bays),
         "module": "Module 15", "note": "a pair in each of bays " + ", ".join(str(b) for b in lay.trans_stopper_bays)},
        {"key": "studs", "name": "Shear studs", "count": None, "module": "Module 8", "note": "rows from Check inputs"},
    ]
    return out


def sync_to_checks(lay: Layout, design, checks):
    """Check inputs that repeat the layout, set from it (the user presses 'Use the layout values')."""
    c = dataclasses.replace(checks)
    c.stiffener_spacing = lay.vstiff_spacing
    pts = [design.bearing_to_end, *lay.bracing_x, design.bearing_to_end + sum(lay.spans)]
    gaps = [b - a for a, b in zip(pts, pts[1:]) if b > a]
    if lay.bracing_x and gaps:
        c.br_spacing = max(gaps)
        c.L_LT = round(max(gaps), 1)                  # restraint spacing; x1.2 by the llt_12 input (Viraj 2026-12-17)
    c.brg_stiff_pairs = lay.bstiff_pairs
    c.br_girder_spacing = design.spacing
    return c


def differences(lay: Layout, design, checks) -> list[dict]:
    """Check inputs that disagree with the layout."""
    want = sync_to_checks(lay, design, checks)
    labels = {"stiffener_spacing": "Intermediate stiffener spacing", "br_spacing": "Cross frame spacing (largest bay)",
              "brg_stiff_pairs": "Bearing stiffener pairs", "br_girder_spacing": "Girder spacing for the cross frames",
              "L_LT": "Distance between cross frames for LTB (largest bay)"}
    return [{"name": k, "label": lab, "checks": getattr(checks, k), "layout": getattr(want, k)}
            for k, lab in labels.items() if abs(getattr(checks, k) - getattr(want, k)) > 1e-6]
