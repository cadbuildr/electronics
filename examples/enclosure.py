"""A custom board in a generated 3D-printable tray, assembled with ``connect``.

The tray's bosses come from the board's mounting holes and its wall cutouts
from the connector ports; the loop-closing connects at the end fail loudly if
a connector or a hole ever moves away from its cutout / boss.

    python examples/enclosure.py
"""

from cadbuildr.foundation import Assembly, show
from cadbuildr.stdlib.fasteners.screws_and_bolts.din912_part import DIN912Screw

from cadbuildr.electronics import (
    PCB,
    BarrelJack,
    JSTConnector,
    PCBEnclosure,
    SOTPackage,
    ScrewTerminal,
    USBTypeC,
)


def build_board() -> PCB:
    pcb = PCB(60, 40, color="black", name="Power board")
    pcb.place(USBTypeC(), "J1", x=0, y=20 - 3.65)  # mouth on the top edge
    pcb.place(BarrelJack(), "J2", x=-25, y=0, rotation=-90)  # plug from the left
    pcb.place(ScrewTerminal(3), "J3", x=24, y=0, rotation=90)  # wires from the right
    pcb.place(SOTPackage("SOT-223"), "U1", x=0, y=0)  # LDO
    pcb.place(JSTConnector("PH", 4), "J4", x=0, y=-12)  # up-facing: no wall cutout
    pcb.mounting_holes_rect(3.5, 3.5)
    return pcb


def build() -> Assembly:
    pcb = build_board()
    tray = PCBEnclosure(pcb, wall=2.0, standoff=5.0, headroom=14.0)
    asm = Assembly()
    asm.ground(tray)
    asm.connect(pcb.interface("bottom"), tray.interface("pcb_seat"))
    for boss, hole in zip(tray.bosses, pcb.group("mount_under")):
        asm.connect(hole, tray.interface(boss))  # loop check
    for port, cutout in tray.cutouts.items():
        asm.connect(tray.interface(cutout), pcb.interface(port))  # loop check
    asm.connect_all(lambda: DIN912Screw("M3", 6, with_thread=False), pcb.group("mount"))
    assert asm.check() == [], asm.check()
    return asm


if __name__ == "__main__":
    show(build())
