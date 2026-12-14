"""Inner girder of Design Note for Superstructure PP83-PP84-A.xlsm, sheet 3A."""
from scd.modules.section_properties.geometry import IGirder, Plate

MID = IGirder(top=[Plate(600, 25)], web_d=2275, web_t=20,
              bottom=[Plate(800, 25), Plate(750, 25)])
END = IGirder(top=[Plate(600, 25)], web_d=2275, web_t=20, bottom=[Plate(800, 25)])
