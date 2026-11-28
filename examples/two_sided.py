"""Two-sided board: top and bottom parts at several rotations.

The placement-anchor check: every hole must sit under its body, and bottom-side
parts are flipped (land pattern mirrored) with the rotation still applied.
"""

from cadbuildr.foundation import show

from cadbuildr.electronics import (
    DIP,
    LED,
    PCB,
    SOIC,
    ElectrolyticCapacitor,
    PinHeader,
    Resistor,
    USBMicroB,
)


def two_sided() -> PCB:
    pcb = PCB(70, 50, color="green", name="TwoSided")
    # top side
    pcb.place(PinHeader(positions=6), "J1", -22, 18, rotation=0)
    pcb.place(PinHeader(positions=6), "J2", -30, -4, rotation=90)
    pcb.place(ElectrolyticCapacitor("100u"), "C1", 0, 14, rotation=45)
    pcb.place(DIP(8), "U1", 18, 12, rotation=270)
    pcb.place(USBMicroB(), "J3", 26, -18, rotation=180)
    # bottom side
    pcb.place(PinHeader(positions=5), "J4", -14, -16, side="bottom")
    pcb.place(Resistor("220"), "R1", 4, -6, rotation=30, side="bottom")
    pcb.place(SOIC(8), "U2", 6, -18, rotation=90, side="bottom")
    pcb.place(LED("red"), "D1", 28, 4, rotation=180, side="bottom")
    pcb.mounting_holes_rect(3, 3)
    return pcb


if __name__ == "__main__":
    show(two_sided())
