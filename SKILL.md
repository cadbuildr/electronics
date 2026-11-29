---
name: cadbuildr-electronics
description: PCBs on foundation anchors + interfaces — parametric components (resistors, caps, LEDs, headers/sockets, USB-A/Micro-B/C, HDMI, microSD, JST PH/XH/SH/GH, FPC, DF40, RJ45, barrel jacks, RF modules, DIP/SOIC/QFP, SOT/QFN/TO packages from catalog data) that carry their own footprint; PCB.place(part, ref, x, y, rotation, side) drills the board and seats the body from one anchor, top or bottom side. Ready boards from vendor drawings (Arduino Uno/Nano/Nano ESP32/Mega, Raspberry Pi 5/Zero 2 W/Pico W/CM4 + IO board, ESP32-S3 DevKitC-1, Nucleo-64, Teensy 4.1, Feather + wings, Pololu carriers / Tic / Jrk / QTR / ToF / IMU / regulators / power switches, STEMMA QT/Qwiic breakouts, OLED/TFT/LCD modules) expose ScrewHole mounting holes (mount_<n>) and ConnectorPort anchors (port_<ref>, display active areas); standoffs, stdlib screws and a generated enclosure tray connect to them. Pololu micro / 25D / 37D gearmotors, encoders, brackets, hubs, wheels and casters connect by Shaft/Bore; RomiChassis is assembled by joints.
---

# cadbuildr-electronics

Printed-circuit boards and the parts that go on them. **Never model a
resistor, header, IC package or a dev board by hand, and never compute pad,
hole or port positions yourself — place the part and the library does both;
connect hardware and enclosures to the board's interfaces.** Needs
`cadbuildr-foundation>=0.3.0` (library configurables, interfaces, `__checks__`,
compact geometry).

```python
from cadbuildr.foundation import show
from cadbuildr.electronics import (
    PCB, PinHeader, FemaleHeader, Resistor, ResistorSMD, LED, CeramicCapacitor,
    ElectrolyticCapacitor, Diode, ScrewTerminal, USBMicroB, USBTypeA, USBTypeC,
    HDMIConnector, MicroSDSocket, JSTConnector, RJ45, BarrelJack, DIP, SOIC, QFP,
    Crystal, TactileButton, SlideSwitch, Buzzer, Standoff,
    SOTPackage, QFNPackage, SmallOutlinePackage, TOPackage, ChipPackage, CatalogPart,
)

pcb = PCB(50, 30, thickness=1.6, color="blue")       # board centred on the origin
pcb.place(PinHeader(positions=6), ref="J1", x=-18, y=10)
pcb.place(Resistor("220"), ref="R1", x=0, y=0, rotation=90)
pcb.place(SOIC(8), ref="U1", x=10, y=-6, side="bottom")
pcb.place(SOTPackage("SOT-223"), ref="U2", x=-8, y=-8)  # LDO, IPC-7351 lands
pcb.place(USBTypeC(), ref="J2", x=0, y=15 - 3.65)     # mouth on the top edge
pcb.mounting_holes_rect(3, 3)                         # four M3 holes, 3 mm from the corners
show(pcb)
```

## Placement = one anchor, two effects

`pcb.place(component, ref, x, y, rotation=0, side="top")` (mm, degrees):

1. registers anchor **`place_<ref>`** on `pcb.board` at that pose;
2. paints the copper lands and drills every through-hole pad with
   foundation `Hole`s at anchors offset from it (a `PartModifier`);
3. joins the component's **`seat`** anchor to that same board anchor with
   a `RigidJoint` (held in the `Components` sub-assembly);
4. re-exports the component's connector port as **`port_<ref>`** on the PCB.

- `rotation` is counter-clockwise **seen from the top**, on both sides.
- `side="bottom"` flips the part over its own X axis onto the underside:
  the body hangs below the board and the land pattern is mirrored (local
  +Y lands at board −Y at `rotation=0`). Don't pre-mirror a footprint.
- `ref` must be unique per board and each component instance is placed once
  (else `PlacementError`) — build a new one per ref.
- Declarative form: `PCB.from_placements(w, h, [Placement(part, "R1", x, y,
  rotation=90, side="bottom"), ...])`.
- `pcb.bom()` lists ref / component / footprint / pose / side / value /
  package; `pcb.bom_table()` groups them with quantities.

## Interfaces every board exposes (stable names)

| Interface on the `PCB` | Type | Group | Use |
|---|---|---|---|
| `mount_<n>` (n = 1, 2, … in drilling order) | `ScrewHole(size, depth=thickness, drilled=True)`, +Z up | `mount` | a screw head lands on it |
| `mount_<n>_under` | same, +Z down (underside) | `mount_under` | a standoff / boss face lands on it |
| `top`, `bottom` | `PlaneFace` | — | sit the board flat on a shelf / seat |
| `port_<ref>` (or `port_<ref>_<anchor>` for multi-port parts) | `ConnectorPort(kind, width, height)`, +Z out of the mouth, +X along the width | `ports` | enclosure cutouts, cables |

`size` comes from the hole (3.2 → `M3`, 2.75 → `M2.5`, 2.2 → `M2`, or pass
`screw=`). Port kinds: `usb-a`, `usb-micro-b`, `usb-c`, `hdmi-<size>`,
`microsd`, `rj45`, `barrel-5.5x2.1`, `screw-terminal`, `jst-<series>-<n>`,
`slide-switch`, `button-<size>` (actuator, +Z up), `buzzer`,
`display-<size>` (screen, +Z up). `pcb.port("J1")`, `pcb.ports`,
`pcb.group("mount")`, `pcb.board.mounts`.

```python
from cadbuildr.foundation import Assembly
from cadbuildr.stdlib.fasteners.screws_and_bolts.din912_part import DIN912Screw
from cadbuildr.electronics import Standoff
from cadbuildr.electronics.boards import RaspberryPi

pi = RaspberryPi()
asm = Assembly()
asm.ground(pi)
asm.connect_all(lambda: Standoff("M2.5", 11, "male-female"), pi.group("mount_under"), own="top")
asm.connect_all(lambda: DIN912Screw("M2.5", 6, with_thread=False), pi.group("mount"))
assert asm.check() == []
```

Part-level anchors: every component has `seat`; connectors `port`;
`PinHeader` / `FemaleHeader` `mate` (`HeaderPins` <-> `HeaderSocket`, same
rows/positions/pitch: plug a socket onto a header); `TactileButton`
`actuator`; `DisplayPanel` `screen`; TO-220 `tab_hole` (`ScrewHole` M3,
group `heatsink`); `Standoff` `top` (`NutSeat`), `bottom` (`NutSeat`, or
`ScrewHead` for male-female). Query anchors on the objects you built
(`pcb.board`, the part), not on `assembly.components`.

## Enclosures

```python
from cadbuildr.electronics import PCBEnclosure, BoardInEnclosure

box = BoardInEnclosure(board="RaspberryPiZero")   # tray + board + screws, by connect
assert box.check() == []                           # every boss/cutout loop-checked
tray = PCBEnclosure(my_pcb, wall=2, standoff=5, headroom=15)  # any PCB
```

The tray (z = 0 outside of the floor) has `pcb_seat` (`PlaneFace`; connect
the board's `bottom`), `boss_<n>` (`NutSeat`, group `bosses`, one per
`mount_<n>_under`) and `cutout_<ref>` (`PanelCutout`, group `cutouts`, one per
sideways `port_<ref>` within `reach` of a wall). `PanelCutout` <->
`ConnectorPort` is a slider along the port axis: connecting them as a loop
checks the opening is centred on the connector. Up-facing ports (headers,
JST, buttons, displays) need a lid (not generated yet).

## Mounting holes

- `pcb.mounting_holes_rect(inset_x, inset_y, diameter=3.2)` — four holes
  from an `Anchor.linear_pattern` grid off the board's `top` anchor.
- `pcb.mounting_hole(x, y, diameter=3.2, screw=None)` — one hole + its two
  `ScrewHole` interfaces.
- `pcb.board.drill_operations(anchor, diameter)` — a bare through `Hole` at
  any anchor on a board face (no interface).

## Custom parts

Subclass `ElectronicComponent` (a foundation `Part`) and implement
`footprint()`; call `self.add_port(kind, width, height, position, outward)`
for a connector mouth and `self.add_seat()` at the end. Or decorate any
`Part`:

```python
from cadbuildr.electronics import Footprint, Pad, footprint, grid_pads, two_pad

@footprint(Footprint("CONN_2", pads=two_pad(5.0, drill=1.0)))
class MyConnector(Part):
    ...
```

`Pad(x, y, drill=0.8)` is through-hole (drilled); `drill=0` is an SMD land
(painted only). Pad coordinates are in the part's own frame, origin at the
part reference point, +Z out of the board. Build the body with its leads
going down from z = 0 (the board face); set `seat_offset_z` if the origin
sits above the face.

## Ready boards, modules and catalog

- `from cadbuildr.electronics.boards import ...` — each is a `PCB` subclass
  whose outline / holes / connector positions come from the vendor drawing
  (URL in the module docstring; guesses listed under `Estimated:`):
  - Arduino: `ArduinoUno`, `ArduinoNano`, `ArduinoNanoESP32`, `ArduinoMega`;
  - Raspberry Pi: `RaspberryPi`, `RaspberryPi5`, `RaspberryPiZero`,
    `RaspberryPiZero2W`, `RaspberryPiPico(variant="Pico"|"Pico W",
    headers=True)` (castellated: `pico.board.castellations`),
    `ComputeModule4`, `CM4IOBoard(with_module=True)`;
  - `ESP32DevKit`, `ESP32S3DevKitC1`, `Nucleo64`, `Teensy41(headers=True)`;
  - Adafruit / SparkFun: `Feather(mcu=...)`, `FeatherWing("OLED 128x32" |
    "TFT 2.4")`, `StemmaQTBreakout(sensor)`, `QwiicBreakout(sensor, size)`
    (sensors: BME280, LSM6DSOX, VL53L1X, SHT40);
  - Pololu: `StepperDriverCarrier("A4988" | "A4988 Black" | "DRV8825")`,
    `MotorDriverCarrier("TB6612FNG" | "DRV8833")`,
    `SingleMotorDriver("DRV8874" | "DRV8876" | "DRV8876 QFN" | "MAX14870")`,
    `TB67H420FTGCarrier(terminal_blocks=False)`,
    `TicStepperController("T825" | "T500" | "36v4", terminal_blocks=False)`,
    `JrkG2("21v3" | "18v19" | "24v13" | "18v27" | "24v21", terminal_blocks=False)`
    (`port_J-USB` Micro-B; `port_J-PWR` / `port_J-MOT` with terminal blocks),
    `VoltageRegulator("S7V8F5" | "S9V11F5" | "D24V10F5" | "D24V25F5" |
    "D24V50F5" | "D36V28F5" | "U3V40F5")`,
    `PowerSwitch("Mini LV" | "Mini SV" | "Big MP" | "Big HP")` (`port_SW1`),
    `QTRSensorArray("QTR-8A" | "QTR-8RC" | "QTR-MD-08A" | "QTR-MD-08RC")`
    (`port_U1..U8`, kind `reflectance`), `ToFSensorCarrier("VL53L0X" |
    "VL53L1X")` (`port_U1`, kind `optical`), `IMUCarrier("LSM6DS33" |
    "MinIMU-9 v5" | "AltIMU-10 v5")`, `MicroGearmotorEncoder("pins" | "jst")`
    — outlines, rows and #2 / M2 holes from Pololu's drill files, header rows
    on the underside (pins down);
  - displays: `OledModule("0.96" | "1.3")`, `TFTModule("2.8")`,
    `CharacterLCD("1602" | "2004")`.
- Port names to cut an enclosure to: `port_J-USB`, `port_J-PWR`,
  `port_J-HDMI0`, `port_J-ETH`, `port_J-QT1`... (`sorted(board.ports)`); a
  display's `port_DS1` is its active area (kind `display-<panel>`).
- Connectors: `JSTConnector(series="PH"|"XH"|"SH"|"GH", positions,
  entry="top"|"side")` (circuit range per series is checked),
  `USBTypeC(mount="top"|"mid")` (mid mount cuts a board slot and needs a
  1.6 mm board), `USBTypeA(levels=1|2)`, `BarrelJack(pin="2.1"|"2.5")`,
  `FPCConnector(positions, pitch)`, `BoardToBoardConnector(100,
  "receptacle"|"header")` (Hirose DF40, 1.5 mm stack), `RFModule(model)`.
- A module rides on stacking connectors by setting a class-level
  `seat_offset_z` (see `ComputeModule4`): `carrier.place(ComputeModule4(),
  "U-CM4", x, y)`.
- Outlines: `PCB(w, h, corner_radius=3)` or `outline=rounded_rect(w, h, r)`
  / `(x, y, bulge)` vertices give true arcs; `pcb.castellated_row(edge,
  count, pitch, start)` adds half holes.
- Pololu drive parts (`cadbuildr.electronics.drive`): `MicroMetalGearmotor
  (ratio, back_shaft)` (`shaft` / `shaft_end` / `base`), `GearmotorBracket`
  (`mount_1` / `mount_2` M2 `ScrewHole`s), `PololuWheel(size)` (`bore`),
  `BallCaster(ball)` (`top`, `mount_<n>`), `GearmotorWheel(ratio, wheel,
  bracket)` assembled by joints: `asm.connect(wheel.interface("bore"),
  motor.interface("shaft_end"))`.
- Pololu 25D / 37D (`cadbuildr.electronics.drive_metal`):
  `Gearmotor25D(ratio, encoder)` / `Gearmotor37D(ratio, encoder)` (gearbox
  face at y = 0, shaft +Y; `front`, `shaft`, `shaft_end`, `rear`,
  `mount_<n>` M3; `.length` = the product name's L; the 37D shaft is 7 mm
  above the gearbox axis), `MetalGearmotorBracket("25D" | "37D")` (`motor`
  takes the motor's `front`; base `mount_<n>`), `UniversalMountingHub(4 | 5
  | 6, "M3" | "#4-40")` (`bore` takes `shaft_end`, `flange` takes a wheel's
  `hub_mount`), `ScooterWheelAdapter(4 | 6)`, `MiniPlasticGearmotor()`,
  `MetalGearmotorWheel(motor, ratio, wheel, encoder)` (60 / 70 mm wheels
  on 25D + 4 mm hub, 80 / 90 mm on 37D + 6 mm hub, else `ElectronicsError`),
  `MicroGearmotorWithEncoder(ratio, connector)`.
- Robots (`cadbuildr.electronics.robots`): `RomiChassis(batteries)`
  (ground at z = 0, +Y forward; `top` PlaneFace for a control board),
  `ThreePiPlusEnvelope()` (keep-out, 97 x 96 x 36.1 mm).
- Checks: `pcb.check()` includes `layout.off_board` (error),
  `layout.collision` (warning) and `layout.board_thickness` (error) from
  `PCB.__checks__`.
- `MacroKeypad(rows, cols)` — a worked keypad board.
- Package families (inputs are `OneOf` tables of `data/packages.json`):
  `ChipPackage("C_0603")`, `SmallOutlinePackage("TSSOP-20")`,
  `QuadFlatPackage("LQFP-48")`, `QFNPackage("QFN-32_5x5")`,
  `DualInlinePackage("DIP-8")`, `SOTPackage("SOT-23-5")`,
  `TOPackage("TO-220-3")`; by MPN: `CatalogPart("AMS1117-3.3")` or
  `Catalog.load().build_part("NE555P")` (see `docs/SCALING.md`).
- Errors: `ElectronicsError` (a `ValueError`) and its subclasses
  `PlacementError`, `FootprintError`, `UnknownPackage`, `UnknownPart`,
  `EnclosureError` — read the message, it names the fix.
