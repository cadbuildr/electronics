"""A two-wheel robot base: an ESP32-S3 DevKitC-1 and a TB6612FNG carrier
on a 100 x 80 mm plate, two 100:1 micro metal gearmotors with 60 x 8 mm wheels
under it and a ball caster at the back.

The boards are placed on the plate with ``PCB.place`` (the plate is a
``PCB``: its drills follow the modules' pins); the drive parts hang under
the plate, grounded at their mounting positions.
"""

from cadbuildr.foundation import Assembly, show

from cadbuildr.electronics import PCB, BallCaster, FemaleHeader, GearmotorWheel


def build() -> Assembly:
    plate = PCB(100, 80, thickness=2.0, color="black", name="Robot plate",
                corner_radius=8.0)
    # sockets for the motor-driver carrier (2 x 8, rows 0.5" apart)
    for ref, x in (("J-DRV1", -6.35), ("J-DRV2", 6.35)):
        plate.place(FemaleHeader(positions=8), ref, x=25.0 + x, y=0.0, rotation=90)
    for x, y in ((-42, -32), (42, -32), (-42, 32), (42, 32)):
        plate.mounting_hole(x, y, diameter=3.2)

    robot = Assembly()
    robot.ground(plate)
    for i, sx in enumerate((-1, 1)):
        drive = GearmotorWheel("100:1", "60x8")
        # under the plate, shaft pointing out of the side
        robot.ground(drive, at=[sx * 30.0, 15.0, 0.0], rot_deg=[180.0, 0.0, -90.0 * sx])
    robot.ground(BallCaster('1/2"'), at=[0.0, -30.0, 0.0])
    return robot


if __name__ == "__main__":
    show(build())
