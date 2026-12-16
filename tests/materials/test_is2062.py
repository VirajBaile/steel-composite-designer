import pytest
from scd.materials.is2062 import fy, fu, epsilon


def test_fy_bands_e350():
    assert fy("E350", 19.9) == 350
    assert fy("E350", 20) == 330
    assert fy("E350", 40) == 330
    assert fy("E350", 40.1) == 320


def test_fy_stacked_flange_uses_combined_thickness():
    assert fy("E350", 25 + 25) == 320


def test_fu():
    assert fu("E250") == 410 and fu("E350") == 490 and fu("E450") == 570


def test_epsilon():
    assert epsilon(330) == pytest.approx(0.8703882797784892)


def test_unknown_grade():
    with pytest.raises(ValueError):
        fy("E999", 10)


def test_nonpositive_thickness():
    with pytest.raises(ValueError):
        fy("E350", 0)


def test_flange_fy_follows_each_plate_as_entered():
    """QA 2026-12-16: a flange entered as two 25 mm plates gets fy 330 (each plate is 25 mm thick); one 50 mm plate 320."""
    from scd.materials.is2062 import flange_fy
    from scd.modules.section_properties.geometry import Plate
    assert flange_fy("E350", [Plate(800, 25), Plate(750, 25)]) == 330
    assert flange_fy("E350", [Plate(800, 50)]) == 320
