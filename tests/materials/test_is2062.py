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
