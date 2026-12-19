"""Raspberry Pi case — 3D-printed shell derived from the board.

Bosses sit under the Pi's mounting holes, every USB / Ethernet / HDMI port
gets its wall cutout, the lid carries hex vents and screws close it. Nothing
is positioned by hand: the case is read off the board's interfaces.
"""

from cadbuildr.vendors.raspberrypi import RaspberryPi
from cadbuildr.electronics.enclosures import Enclosure, PrintedShell
from cadbuildr.foundation import show

case = Enclosure(
    contents=[RaspberryPi()],
    style=PrintedShell(vents="hex", closure="screws"),
)
assert [i for i in case.check() if i["severity"] != "info"] == []
print(case.summary())
show(case)
