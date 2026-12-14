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
