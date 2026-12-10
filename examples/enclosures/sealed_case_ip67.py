"""IP67 printed case: ISO 3601 1.5 mm cord groove, M16 gland (6 mm cable), M12 membrane vent.

Run: python sealed_case_ip67.py  (or Play in the CADbuildr Prototype)
"""

from cadbuildr.foundation import show
from cadbuildr.electronics.boards import ESP32DevKit
from cadbuildr.electronics.enclosures import Enclosure, PrintedShell

case = Enclosure(
    contents=[ESP32DevKit()],
    style=PrintedShell(gasket=1.5, wall=4.0),
    glands=[("+x", "M16", 6.0)],
    membrane_vents=[("-x", "M12")],
    ip="IP67",
    min_inner=(80, 60, 40),
)
print([(i["severity"], i["code"]) for i in case.check() if i["severity"] != "info"])
show(case)
