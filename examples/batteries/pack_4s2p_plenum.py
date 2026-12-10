"""4S2P 18650 pack, 2 mm cell gap, 2 mm vent plenums at both cap faces [S147],
strips checked for 15 A against table B [S76]."""

from cadbuildr.foundation import show
from cadbuildr.electronics.batteries import CellPack

pack = CellPack(
    cell="18650", series=4, parallel=2, gap=2.0, plenum=True, group_current=15.0
)
print(pack.size, pack.strip_grade, pack.vent_faces)
show(pack)
