import pytest
from scd.materials.concrete import concrete, GRADES
from scd.materials.is2062 import fy, fu


def test_m45_irc112_table_6_5():
    c = concrete("M45")
    assert (c.fck, c.fcm, c.fctm, c.Ecm) == (45, 55, 3.3, 34000)


def test_all_grades_m15_to_m90():
    assert GRADES[0] == "M15" and GRADES[-1] == "M90" and len(GRADES) == 16
    assert concrete("M40").Ecm == 33000 and concrete("M90").Ecm == 41000


def test_unknown_concrete():
    with pytest.raises(ValueError):
        concrete("M42")


def test_high_strength_steel_grades():  # IS 2062 Table 2 (as in sheet 2)
    assert fy("E550", 10) == 550 and fy("E600", 30) == 580 and fy("E650", 50) == 620
    assert fu("E650") == 780
