"""A Raspberry Pi on M2.5 brass standoffs with screws, by interfaces only.

    python examples/pi_on_standoffs.py
"""

from cadbuildr.foundation import Assembly, show
from cadbuildr.stdlib.fasteners.screws_and_bolts.din912_part import DIN912Screw

from cadbuildr.electronics import Standoff
from cadbuildr.vendors.raspberrypi import RaspberryPi


def build() -> Assembly:
    pi = RaspberryPi()
    asm = Assembly()
    asm.ground(pi)
    # A standoff's ``top`` (NutSeat) lands on each underside ScrewHole ...
    asm.connect_all(
        lambda: Standoff("M2.5", 11, "male-female"), pi.group("mount_under"), own="top"
    )
    # ... and a screw head on each top-face ScrewHole.
    asm.connect_all(
        lambda: DIN912Screw("M2.5", 6, with_thread=False), pi.group("mount")
    )
    assert asm.check() == [], asm.check()
    return asm


if __name__ == "__main__":
    show(build())
