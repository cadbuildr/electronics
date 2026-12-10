"""18650 cell tray: 4 x 5 pockets with 1 mm diametral clearance.

Each pocket is 18.6 + 1.0 mm across with a 45 deg lead-in and a push-out
hole in the floor; the cells stand 40 % deep so they lift out by hand.

Run: python cell_tray_18650.py  (or Play in the CADbuildr Prototype)
"""

from cadbuildr.foundation import show
from cadbuildr.electronics.enclosures import CellTray

tray = CellTray(cell="18650", columns=4, rows=5, clearance=1.0)
print(f"{tray.pockets} pockets of {tray.pocket_d:.1f} mm, tray {tray.size}")
show(tray)
