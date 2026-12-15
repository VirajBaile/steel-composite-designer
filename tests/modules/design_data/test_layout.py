"""Bridge layout (Module 1 geometry, v0.13): spans, supports, splices, zones, bracing, stoppers, stiffeners."""
import math

import pytest

from scd.modules.design_data.layout import Layout, Zone, components, girder_plan, layout_from_dict, sync_to_checks
from scd.modules.checks.inputs import CheckInputs
from scd.project.model import Project


def test_default_is_the_pp83_pp84_drawing():
    lay = Layout()
    assert lay.span_type == "simple" and lay.spans == [57174.0]
    assert lay.bearings_under == "girders" and lay.end_diaphragm == "plate"
    assert len(lay.splices) == 4 and lay.splices[0] == pytest.approx(10070)
    assert [z.section for z in lay.zones] == ["End", "Mid", "End"]
    assert len(lay.bracing_x) == 11
    assert lay.n_long_stiff == 0


def test_validate_catches_bad_layouts():
    p = Project.default()
    assert Layout().validate(p.sections) == []
    bad = Layout(spans=[0.0])
    assert any("span" in e.lower() for e in bad.validate(p.sections))
    bad = Layout(splices=[30000.0, 20000.0])
    assert any("splice" in e.lower() for e in bad.validate(p.sections))
    bad = Layout(splices=[90000.0])
    assert any("splice" in e.lower() for e in bad.validate(p.sections))
    bad = Layout(zones=[Zone("Nope", 1000, 0)])
    assert any("Nope" in e for e in bad.validate(p.sections))
    bad = Layout(alignment="curved", radius=0)
    assert any("radius" in e.lower() for e in bad.validate(p.sections))
    bad = Layout(span_type="continuous", spans=[40000.0])
    assert any("continuous" in e.lower() for e in bad.validate(p.sections))


def test_girder_length_and_skew():
    p = Project.default()
    g = girder_plan(p)
    # G1 is the reference girder: 2 x bearing-to-end + bearing c/c
    assert g["girders"][0]["length"] == pytest.approx(57174 + 2 * p.design.bearing_to_end)
    # with a skew at the start, the last girder starts earlier by (n-1) s tan(theta)
    n, s = p.design.n_girders, p.design.spacing
    shift = (n - 1) * s * math.tan(math.radians(p.layout.skew_start))
    assert g["girders"][-1]["x0"] == pytest.approx(-shift)


def test_zones_cover_the_girder_and_report_what_tapers():
    p = Project.default()
    g = girder_plan(p)
    segs = g["zones"]
    assert segs[0]["x0"] == 0 and segs[-1]["x1"] == pytest.approx(g["girders"][0]["length"])
    tapers = [z for z in segs if z["kind"] == "taper"]
    assert len(tapers) == 2
    assert "bottom flange" in tapers[0]["what"]


def test_components_list_counts_what_is_to_be_designed():
    p = Project.default()
    c = {x["key"]: x for x in components(p)}
    assert c["girders"]["count"] == 11
    assert c["splices"]["count"] == 44
    assert c["cross_frames"]["count"] == 11 * 10
    assert c["end_diaphragms"]["count"] == 2 * 10
    assert c["bearings"]["count"] == 22
    assert c["long_stoppers"]["count"] == 22
    assert c["splices"]["module"]


def test_round_trip_through_dict():
    lay = Layout(span_type="continuous", spans=[30000.0, 35000.0], alignment="curved", radius=400000.0,
                 n_long_stiff=1, long_stiff_type="angle")
    import dataclasses
    assert layout_from_dict(dataclasses.asdict(lay)) == lay
    assert layout_from_dict(None) == Layout()


def test_sync_to_checks_copies_layout_counts():
    p = Project.default()
    c = sync_to_checks(p.layout, p.design, CheckInputs())
    assert c.stiffener_spacing == p.layout.vstiff_spacing
    pts = [p.design.bearing_to_end, *p.layout.bracing_x, p.design.bearing_to_end + sum(p.layout.spans)]
    assert c.br_spacing == pytest.approx(max(b - a for a, b in zip(pts, pts[1:])))   # end bays count too
    assert c.brg_stiff_pairs == p.layout.bstiff_pairs
    assert c.br_girder_spacing == p.design.spacing


def test_bridge_spec_for_the_3d_view():
    from scd.modules.design_data.bridge3d import bridge_spec
    p = Project.default()
    s = bridge_spec(p)
    assert s["kind"] == "bridge" and s["n"] == 11 and s["spacing"] == 2250
    assert [sp["type"] for sp in s["splices"]] == [1, 2, 2, 1]          # Splice-1, -2, -2, -1 as drawn
    sp1 = s["splices"][0]
    assert sp1["top"]["wo"] == pytest.approx(600) and sp1["bot"]["wo"] == pytest.approx(600)
    assert set(s["sections"]) == {"End", "Mid"} and s["sections"]["Mid"]["tb"] == 50
    assert s["cg"]["D"] == 2100 and s["stiff"]["vs"] == 2500
    assert len(s["bracing_x"]) == 11 and s["supports"][0] == 500
