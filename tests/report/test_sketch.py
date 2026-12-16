import io
from scd.report.sketch import section_figure
from tests.fixtures.pp83_84a import MID, DECK, HOLE_MID


def _texts(fig):
    return " ".join(t.get_text() for ax in fig.axes for t in ax.texts)


def test_mid_sketch_has_plates_slab_and_labels():
    fig = section_figure(MID, DECK)
    ax = fig.axes[0]
    assert len(ax.patches) == 5  # tf, web, bf1, bf2, slab
    txt = _texts(fig)
    for s in ("600 x 25", "2275 x 20", "800 x 25", "750 x 25", "2250 x 200"):
        assert s in txt


def test_hole_drawn_and_png_renders():
    fig = section_figure(MID, DECK, hole=HOLE_MID)
    assert len(fig.axes[0].patches) == 6
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    assert buf.getvalue()[:4] == b"\x89PNG"


def test_steel_only_sketch():
    assert len(section_figure(MID).axes[0].patches) == 4


def test_web_revision_figure_draws():
    from scd.modules.section_properties.effective_web import web_revision
    from scd.modules.section_properties.stages import steel_props
    from scd.report.sketch import web_revision_figure
    from tests.fixtures.pp83_84a import END
    fig = web_revision_figure(END, web_revision(END, steel_props(END).ytop_girder, method="sp120"))
    texts = [t.get_text() for ax in fig.axes for t in ax.texts]
    assert any("451" in t for t in texts) and any("1,066" in t for t in texts)
