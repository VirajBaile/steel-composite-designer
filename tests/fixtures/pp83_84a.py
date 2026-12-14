"""Inner girder of Design Note for Superstructure PP83-PP84-A.xlsm, sheet 3A."""
from scd.modules.section_properties.geometry import IGirder, Plate

MID = IGirder(top=[Plate(600, 25)], web_d=2275, web_t=20,
              bottom=[Plate(800, 25), Plate(750, 25)])
END = IGirder(top=[Plate(600, 25)], web_d=2275, web_t=20, bottom=[Plate(800, 25)])

from scd.modules.section_properties.geometry import Deck  # noqa: E402

DECK = Deck(b_eff=2250, t=200)
M_LONG, M_SHORT = 15.0, 7.5
HOLE_MID = (534.3161215330902, 81.62153495820679)
