"""Sealed (IP67 intent) 4S4P 26650 battery pack case.

16 x 26650 cells (4 in series, 4 in parallel) in printed holder brackets
(2 mm cell gap, 2 mm vent plenum at both cap faces) with nickel strips and a
balancer board on an insulating pad, in a printed case sealed by a
1.5 mm ISO 3601 cord in a stdlib face gland (20 % squeeze, 70 % fill: groove
2.1 x 1.2 mm, so the wall must be >= 3.7 mm).

* The lid is screwed down: snap hooks are sized by strain only and nothing
  shows they hold the cord's squeeze, so ``closure="snap"``
  over a gasket is a ``check()`` warning.
* ``ip="IP67"`` forbids vent openings and requires the gasket and a membrane
  vent: a Gore PolyVent M12 (12.2 mm hole, 450 ml/min [S112]) equalises the
  pressure of the sealed case (UN 38.3 T1 altitude, ~0.9 bar).
* Two M16 ST-M glands (clamp 4.5-10 mm [S110]) take the AWG7 main leads and
  an M12 the balance lead. The silicone AWG7 OD is unknown in the sources
  (10 AWG is already 5.0-5.5 mm [S96]): measure your lead and set
  ``MAIN_LEAD_OD`` so ``check()`` holds it against the clamp range.

Run: python battery_pack_4s4p_26650.py  (or Play in the CADbuildr Prototype)
"""

from cadbuildr.foundation import show
from cadbuildr.electronics.enclosures import CellPack, Enclosure, PrintedShell

SEAL_CORD = 1.5  # ISO 3601-1 cross-section
WALL = 4.0  # >= 3.7 mm for the 1.5 mm cord groove; 10 x 0.4 mm lines
MAIN_LEAD_GLAND = "M16"
BALANCE_LEAD_GLAND = "M12"
MAIN_LEAD_OD = None  # measured OD of your AWG7 lead, mm (unknown in the sources)
BALANCE_LEAD_OD = None  # measured OD of the balance lead, mm

# 2 mm cell gap (propagation [S145]) and 2 mm vent room at both cap faces
# [S147]; capacity_ah= from your cell datasheet enables the 100 Wh check.
pack = CellPack(cell="26650", series=4, parallel=4, bms=True, gap=2.0, plenum=True)
case = Enclosure(
    contents=[pack],
    style=PrintedShell(
        closure="screws", gasket=SEAL_CORD, wall=WALL, corner_radius=6.0
    ),
    glands=[
        ("+x", MAIN_LEAD_GLAND, MAIN_LEAD_OD),
        ("+x", MAIN_LEAD_GLAND, MAIN_LEAD_OD),
        ("-x", BALANCE_LEAD_GLAND, BALANCE_LEAD_OD),
    ],
    membrane_vents=[("-x", "M12")],
    ip="IP67",
    name="pack_4s4p_26650",
)
issues = case.check()  # case + pack checks
assert [i for i in issues if i["severity"] == "error"] == []
for i in issues:
    if i["severity"] != "info":
        print(f"{i['severity']}: {i['message']}")
print(case.summary())
print(f"{pack.series}S{pack.parallel}P {pack.cell}: {pack.voltage:g} V nominal")
show(case)
