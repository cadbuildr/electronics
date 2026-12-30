---
name: cadbuildr-electronics
description: "Covers PCBs, placed parts, ready boards, generated enclosures, cables, batteries and FPV parts in cadbuildr.electronics. Read before modelling any electronics."
---

# cadbuildr-electronics

Printed-circuit boards and the parts that go on them. **Never model a
resistor, header, IC package or a dev board by hand, and never compute pad,
hole or port positions yourself — place the part and the library does both;
connect hardware and enclosures to the board's interfaces.**

## Quick start

`pip install cadbuildr-electronics` (needs `cadbuildr-foundation>=0.3.0`).

Most used: `PCB` + `pcb.place(...)`, the components (`PinHeader`,
`FemaleHeader`, `Resistor`, `LED`, `CeramicCapacitor`, `USBTypeC`, `SOIC`,
`SOTPackage`, `CatalogPart`, `Standoff`, `RoundStandoff`), the ready boards in
`cadbuildr.electronics.boards` (`RaspberryPi`, `ArduinoUno`, `ESP32DevKit`…),
`BoardInEnclosure` / `PCBEnclosure` for a tray, and
`cadbuildr.electronics.enclosures.Enclosure` for a case around several parts.

```python
from cadbuildr.foundation import show
from cadbuildr.electronics import PCB, PinHeader, Resistor, SOIC, SOTPackage, USBTypeC

pcb = PCB(50, 30, thickness=1.6, color="blue")       # board centred on the origin
pcb.place(PinHeader(positions=6), ref="J1", x=-18, y=10)
pcb.place(Resistor("220"), ref="R1", x=0, y=0, rotation=90)
pcb.place(SOIC(8), ref="U1", x=10, y=-6, side="bottom")
pcb.place(SOTPackage("SOT-223"), ref="U2", x=-8, y=-8)  # LDO, IPC-7351 lands
pcb.place(USBTypeC(), ref="J2", x=0, y=15 - 3.65)     # mouth on the top edge
pcb.mounting_holes_rect(3, 3)                         # four M3 holes, 3 mm from the corners
show(pcb)
```

Other components in `cadbuildr.electronics`: `ResistorSMD`,
`ElectrolyticCapacitor`, `Diode`, `ScrewTerminal`, `USBMicroB`, `USBTypeA`,
`HDMIConnector`, `MicroSDSocket`, `JSTConnector`, `RJ45`, `BarrelJack`,
`DIP`, `QFP`, `Crystal`, `TactileButton`, `RotaryEncoder`, `SlideSwitch`, `Buzzer`,
`QFNPackage`, `SmallOutlinePackage`, `TOPackage`, `ChipPackage`.

Gotchas:

- Each `ref` is unique per board and each component instance is placed once
  (else `PlacementError`): build a new part per ref.
- `rotation` is counter-clockwise seen from the top, on both sides;
  `side="bottom"` mirrors the lands for you — don't pre-mirror a footprint.
- Mate standoffs, screws and cases to the board's interfaces (`mount_<n>`,
  `mount_<n>_under`, `port_<ref>`), never to coordinates you computed.
- Query anchors on the objects you built (`pcb.board`, the part), not on
  `assembly.components`.
- Errors (`ElectronicsError` and subclasses) name the fix: read the message.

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
from cadbuildr.vendors.raspberrypi import RaspberryPi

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

## Ready boards, modules and catalog

- `from cadbuildr.electronics.boards import ArduinoUno, ArduinoNano,
  ArduinoMega, RaspberryPi, RaspberryPiZero, RaspberryPiPico, ESP32DevKit,
  Feather, OledModule, CharacterLCD` — each is a `PCB` subclass with real
  outline / hole / connector positions (stylised population).
  `Feather(mcu="RP2040")`, `OledModule("0.96")`, `CharacterLCD("1602")`.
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

## Mounting holes

- `pcb.mounting_holes_rect(inset_x, inset_y, diameter=3.2)` — four holes
  from an `Anchor.linear_pattern` grid off the board's `top` anchor.
- `pcb.mounting_hole(x, y, diameter=3.2, screw=None)` — one hole + its two
  `ScrewHole` interfaces.
- `pcb.board.drill_operations(anchor, diameter)` — a bare through `Hole` at
  any anchor on a board face (no interface).

## Board trays (`PCBEnclosure`, `BoardInEnclosure`)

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

Maker boards live in one vendor package per maker, all on Hub-PyPI
(`https://hub.cadbuildr.com/pypi/cadbuildr/simple/`); install only the
makers a project uses (`cadbuildr-electronics[boards]` installs them all):

| Package | Import | Boards |
| :--- | :--- | :--- |
| `cadbuildr-vendor-raspberrypi` | `cadbuildr.vendors.raspberrypi` | `RaspberryPi`, `RaspberryPi5`, `RaspberryPiZero`, `RaspberryPiZero2W`, `RaspberryPiPico`, `ComputeModule4`, `CM4IOBoard` |
| `cadbuildr-vendor-orangepi` | `cadbuildr.vendors.orangepi` | `OrangePi5Pro` |
| `cadbuildr-vendor-espressif` | `cadbuildr.vendors.espressif` | `ESP32DevKit`, `ESP32S3DevKitC1` |
| `cadbuildr-vendor-arduino` | `cadbuildr.vendors.arduino` | `ArduinoUno`, `ArduinoNano`, `ArduinoMega`, `ArduinoNanoESP32` |
| `cadbuildr-vendor-pjrc` | `cadbuildr.vendors.pjrc` | `Teensy41` |
| `cadbuildr-vendor-st` | `cadbuildr.vendors.st` | `Nucleo64` |
| `cadbuildr-vendor-adafruit` | `cadbuildr.vendors.adafruit` | `Feather`, `FeatherWing`, `StemmaQTBreakout`, `BNO055Breakout` |
| `cadbuildr-vendor-sparkfun` | `cadbuildr.vendors.sparkfun` | `QwiicBreakout` |
| `cadbuildr-vendor-waveshare` | `cadbuildr.vendors.waveshare` | `BusServoAdapter` |
| `cadbuildr-vendor-pololu[electronics]` | `cadbuildr.vendors.pololu.boards` | `StepperDriverCarrier`, `MotorDriverCarrier`, `VoltageRegulator` |

Each is a `PCB` subclass with real outline / hole / connector positions
(stylised population) and the interfaces above, so enclosures, trays and
harnesses take any of them. Core keeps the building blocks a board is made
from (`cadbuildr.electronics.components`, including `SensorChip`, `Chip`,
`PowerInductor`, `FeetechBusSocket`, `qwiic_pair` in `module_parts`) and the
generic display modules: `OledModule("0.96")`, `CharacterLCD("1602")`,
`TFTModule`. A new maker's boards go in a new `vendor-<maker>` package,
never in core. `from cadbuildr.electronics.boards import RaspberryPi5`
still resolves (with a `DeprecationWarning`) when the maker package is
installed.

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

## Bought robot parts (purchase-ready)

Each one carries purchase data: `part.__bom__()` gives the MPN, a US vendor
link, the USD list price (checked 2026-12-09; `None` where no US listing was
found) and the mass, and `cadbuildr.bom.build_bom` turns it into one line.

```python
from cadbuildr.electronics import (MicroSwitch, PanelSlideSwitch, FrameSlideSwitch, UBEC, USBCCharger, AudioAmplifier, I2SMicrophone, Speaker,
    PowerLED, AcrylicDisc, LEDReflector, DCBarrelPlug, DCBarrelSocket, USBCable, MicroSDCard)
from cadbuildr.electronics.batteries import WiredCellHolder
from cadbuildr.vendors.adafruit import BNO055Breakout     # cadbuildr-vendor-adafruit
from cadbuildr.vendors.waveshare import BusServoAdapter   # cadbuildr-vendor-waveshare

MicroSwitch("SS-10", actuator="hinge-lever")  # mount_1/2 (M2), actuator, operate, term_*
FrameSlideSwitch()                           # "front" face, "terminals" (wire pair)
BNO055Breakout("Adafruit 4646")              # 4 x mount_n, "imu" face, STEMMA QT ports
BusServoAdapter()                            # port_J-USB, port_J-DC, port_J-SERVO1/2
I2SMicrophone()                              # "sound" acoustic port on the underside
WiredCellHolder()                            # 2 x 18650 series, mount_1/2 (M3), leads
```

Write a new bought part's line with `Purchase(...)` + `bom_of(...)`
(`cadbuildr.electronics.purchase`). Boards bought as one item return
`explode=False`, so the BOM shows one line, not their chips.

## Cables and harnesses (`cadbuildr.electronics.cables`)

Routed cables between device ports, with cut lengths and wiring tables.
Items have ids `electronics.cables:<Class>`.

```python
from cadbuildr.electronics.cables import End, Harness, ServiceLoop, Via

bus = Harness("WH-110 HARNESS, SERVO BUS")       # PN prefix = first word
bus.run(
    "BUS-1", "servo-3c-awg24",                    # section: SECTIONS key or custom_round(...)
    start=End(servo1_port, label="SERVO-1", link="base"),
    end=End(servo2_port, label="SERVO-2", link="arm"),
    via=[Via((-41, 5, 50), link="base"),          # waypoints; every corner is filleted
         ServiceLoop(75, toward=(0, 0, 1)),       # extra length over a moving joint
         Via((-1, -5, 50), link="arm")],
)
bus.build(assembly)          # "<PN> CABLE ASSY, <run>" sub-assemblies: swept body + plugs
bus.findings()               # CBL-001 bend < min radius, CBL-003 longer than stock,
                             # CBL-004 crosses links w/o ServiceLoop, CBL-005 FFC bent the hard way,
                             # CBL-006 bare end or route that misses its connector,
                             # CBL-007 over two wires in a contact, CBL-008 tie with no cable in it
                             # (006 to 008 with Harness(..., strict=True): use it for a new harness)
bus.write("out/")            # cables.csv, connectors.csv, cut_list.csv
bus["BUS-1"].cut_length      # (route + terminations) x slack, rounded up to 5 mm
```

- **Ends.** `End(target, connector="auto", label, link, lead)`. `target` is a
  `ConnectorPort` (`pcb.port("J1")`, any part's `port_<ref>`), a `HeaderPins`
  (gets a `dupont-<n>` plug), an anchor, or a `(point, direction[, x_axis])`
  tuple. `connector="auto"` takes the port's kind. A different kind raises
  `MateError`. **Every end is finished**: `connector=None` needs a `finish`, or
  `Harness(..., strict=True)` reports it (CBL-006): `"solder"` (joint under heat shrink), `"ferrule"` (for a
  screw terminal), `"splice"` (joined wires under heat shrink) or `"attached"`
  (the lead comes out of the device as sold). Pads and screw terminals fill it in.
- **Several cables on one pin header** share one housing:
  `gpio = bus.housing("PI", "dupont-2x20", port)`, then `end=gpio.end((9, 1, 3, 5))`,
  one pin per wire. Each wire is drawn into its own cavity, and the BOM gets one
  housing and one crimp per pin in use. A crimp takes two wires at most (CBL-007).
- **Plug kinds** are the same strings as `ConnectorPort.kind`: `jst-ph-<n>`,
  `jst-xh-<n>`, `jst-sh-<n>`, `jst-gh-<n>`, `dupont-<n>`, `feetech-3p` (STS
  bus servo, Molex 5264-03), `xt30`, `xt60`, `usb-c`, `usb-micro-b`,
  `usb-a`, `barrel-5.5x2.1` (`-elbow` for the angled plug),
  `barrel-5.5x2.5` and `ffc-<pins>-<pitch>`
  (e.g. `ffc-15-1.0` and `ffc-22-0.5` for Pi cameras; a board-side `fpc-15` /
  `fpc-22` port gets the same plug). `wire-pair`, `solder-pads` and
  `screw-terminal` ports take bare wire, no plug. `CablePlugFace`
  mates `ConnectorPort` (rigid, same kind).
- **Folds.** `Via(point, fold=True)` marks a deliberate crease in a flat cable, e.g. a 45° fold
  that turns a camera FFC 90° in its own plane. CBL-005 skips that corner, and `cables.csv`
  counts the folds.
- **Sections.** Round sections carry AWG, conductors and OD. Flat FFC
  sections carry width and thickness. Some are bought in bulk (cut list,
  metres to buy), others as ready-made assemblies in stock lengths (USB, FFC).
  `sleeve=("PET braid", 0.5)` adds a sheath. The minimum bend radius is
  3×OD when static and 6×OD when moving (10/30× for FFC).
- **BOM.** Cable bodies and plugs carry `__bom__`: bulk cable is
  `procurement="stock"` with a `cut_length`, plugs are bought by housing
  PN, and crimps are added as `add_bom_line` rows. `bom_rows()` /
  `sources()` feed `cadbuildr.motion` `project.bom_lines`.
- **Robots** (`cadbuildr.motion`). A run whose ends sit on different
  `link`s splits in the middle of its service loop:
  - `link_parts("arm")` goes in `Link.make` (each half rides its link).
  - `flexible()` returns globs for `RomSpec.flexible`.
  - `collide_part` is the `export_mjcf` filter.
  - `reach(robot)` (CBL-002) sweeps the joints between the run's links and
    fails if the taut path at any pose is longer than the routed cable.
  - `posed(robot, pose)` draws each run as one cable at a pose, with the
    loop re-formed to the same length.

- **Lay it like a real harness.** Plug into the device's real port. Tie each
  lead to both links of a joint, close to the axis, and run the rest along a
  wall. Three or more cables over one joint go in one sleeve
  (`braid=True`). Use the design's own slots, and the shortest stock length
  that reaches in every pose. Spacing and bend radii: `docs/CABLES.md`,
  "On a robot".

Runnable demo: `examples/servo_bus_harness.py`. Two STS3215 servos are
daisy-chained across a ±90° joint. A battery feeds a switch, which feeds a
barrel jack.

## Enclosures generated around their contents (`cadbuildr.electronics.enclosures`)

Was `cadbuildr-enclosures` (`import cadbuildr.enclosures` still works for one
release, with a DeprecationWarning). Items have ids
`electronics.enclosures:<Class>`.

A case is **derived from its contents, never drawn**. Do not compute cutout
positions, boss positions or box sizes yourself: hand the contents to
`Enclosure` and pick a manufacturing style. For one board on a
tray, the smaller `PCBEnclosure` / `BoardInEnclosure` above is enough.

```python
from cadbuildr.foundation import show
from cadbuildr.vendors.espressif import ESP32DevKit  # any board from a maker package
from cadbuildr.electronics.enclosures import Enclosure, PrintedShell, BatteryHolder

case = Enclosure(
    contents=[ESP32DevKit(), BatteryHolder(cell="AA", count=2)],   # laid out in a row along X
    style=PrintedShell(vents="hex", closure="screws"),
    glands=[("+x", "M12")],          # or ("auto", "M12"): the wall with the fewest openings
)
assert [i for i in case.check() if i["severity"] != "info"] == []
print(case.summary())                # inner / outer size, bosses, openings, notes
show(case)
```

One ready board with every option as a widget (the configurable the viewer lists):

```python
from cadbuildr.electronics.enclosures import BoardEnclosure
show(BoardEnclosure(board="RaspberryPi", style="sheet_metal"))
# style: printed | sheet_metal | flatpack | extruded
# printed only: closure="snap", vents="slots", ears=True, din=True, gasket=True; any: gland="M16"
```

### What is read from the contents

| Content interface | Enclosure feature |
|---|---|
| `bottom` (`PlaneFace`, +Z down) | seat plane; leads below it raise the standoff |
| `ScrewHole` group `mount_under` (+ `mount` on top) | boss / spacer under it (`NutSeat`), DIN 912 screw into it |
| `ConnectorPort(kind, width, height)` (+Z out of the mouth) | `PanelCutout` in the wall it faces |
| `PanelFeature(kind, width, height)` (LED / button / display, +Z up) | `PanelWindow` in the lid; a `ButtonCap` over a tact switch |

Electronics ready boards get these automatically. Your own part works too:
give it the interfaces (a part without `bottom` rests on its lowest face):

```python
from cadbuildr.foundation import Part, make_anchor
from cadbuildr.foundation.interfaces import PlaneFace, ScrewHole
from cadbuildr.electronics.enclosures.interfaces import ConnectorPort

class Sensor(Part):
    def __init__(self):
        ...  # geometry
        a = self.add_anchor(make_anchor("port_usb", (20, 0, 5), z_axis=(1, 0, 0), x_axis=(0, -1, 0)))
        self.add_interface(ConnectorPort(kind="usb-c", width=9.0, height=3.2), a)
        self.add_interface(ScrewHole(size="M3", depth=1.6),
                           self.add_anchor(make_anchor("mount_1_under", (10, 8, 0), z_down=True)),
                           group="mount_under")
```

### Styles

| Style | Key options | Notes |
|---|---|---|
| `PrintedShell` | `wall`, `floor`, `corner_radius`, `lid`, `closure` (`screws`/`snap`), `bosses` (`self_tap`/`insert`/`tapped`), `screw`, `vents`, `side_vents`, `gasket` (cord mm), `ears`, `din`, `slot` (`2020`/`3030`/`4040` T-slot tabs), `label` | corner pillars grow the cavity only as much as needed |
| `SheetMetalShell` | `wall` (sheet), `flange`, `screw`, `bend_radius`, `k_factor`, `vents` | bent U base + U lid (real inner radius, flat blanks), PEM clinch nuts, spacers or snap-in edge supports |
| `FlatPackBox` | `wall` (sheet), `tab`, `kerf`, `fit`, `vents` | six plates, tab-and-slot (slots drawn kerf-tight, +fit across the sheet) |
| `ExtrudedBox` | `series` (`auto`, `1455D`, `1455F`, `1455J`, `1455N`), `length`, `carrier` | board in the card guides, or on a carrier plate; ±X ports go through the end panels |

Enclosure options: `clearance`, `standoff`, `headroom`, `gap`, `arrange`
(`row`/`column`/`grid` with `columns=`), `rotate=[0, 90]`, `min_inner=(x, y, h)` (empty box),
`screws`, `glands` (`(wall, thread[, cable_od])`), `membrane_vents`
(`(wall, "M12")`), `degassing_vent` (`(wall, model, hole)`), `ip` (`"IP54"`,
`"IP67"`...).

### Sealing and venting

```python
from cadbuildr.electronics.enclosures import Enclosure, PrintedShell, gland_for

gland_for(6.5)        # "M12": smallest Lapp ST-M whose clamp range holds a 6.5 mm cable
Enclosure(contents=[...],
          style=PrintedShell(gasket=1.5, wall=4.0),       # ISO 3601 cord, stdlib face gland
          glands=[("+x", "M16", 7.2)],                    # measured cable OD -> check()
          membrane_vents=[("-x", "M12")],                 # Gore PolyVent M12, 12.2 mm hole
          ip="IP67")
```

- `gasket=` takes a stocked ISO 3601-1 cross-section (1.0 ... 7.0 mm); the
  groove is `stdlib.seals.gland(cord, "face")` at 20 % squeeze / 70 % fill,
  so the wall must be >= groove + 1.6 mm (1.5 mm cord: 3.7 mm).
- Glands are Lapp SKINTOP ST-M (M12 3.5-7, M16 4.5-10, M20 7-13, M25 10-17 mm
  clamp) and PG7 ... PG16 (PG is withdrawn: prefer metric). Pick with
  `gland_for(measured_od)`, never from the wire gauge. The M25 wall hole and
  the PG13.5 / PG16 body and pitch are unknown and raise `UnknownValueError`.
- `ip=`: IP6X / IPX7 / IPX8 refuse vent patterns and need a gasket plus a
  membrane vent; IPX5 / IPX6 need a gasket. `closure="snap"` over a gasket is
  a `check()` warning (the hooks are not checked against the cord load):
  close sealed cases with screws.

### Mounting the case

`Enclosure` re-exports `din` (`DinClip`), `rim`, the ear `ScrewHole`s
(group `wall`) and the T-slot tab `ScrewHole`s (group `slot`, anchors
`slot_pos` / `slot_neg`, both screw slots on one line so both screws go into
T-nuts in the same profile slot) on the assembly. `BoardEnclosure(mount=...)`
picks one in a word: `none`, `wall`, `din`, `2020`, `3030`, `4040`:

```python
from cadbuildr.foundation import Assembly
from cadbuildr.electronics.enclosures import BoardEnclosure, DinRail
asm = Assembly()
rail = DinRail(length=200); asm.ground(rail)
asm.connect(BoardEnclosure(board="ArduinoUno", din=True).interface("din"), rail.interface("front"), dx=-40)
```

### Blade fuses and fuse blocks

```python
from cadbuildr.foundation import Assembly
from cadbuildr.electronics.fuses import FuseBlock, BladeFuse
from cadbuildr.vendors.littelfuse import LittelfuseBladeFuse   # maker part numbers

block = FuseBlock(ways=6, size="regular", ratings=[0])          # empty ways
asm = Assembly()
asm.add_component(block)
asm.connect(LittelfuseBladeFuse("ATO", 10).interface("blades"), block.body.interface("socket_1"))
```

- `FuseBlock(ways, size, ratings)` is an N-way ISO 8820-3 blade fuse block
  (common feed stud, 6.3 mm Faston outputs). `ratings` plugs generic ISO
  `BladeFuse`s into the ways; 0 leaves a way empty for a maker's fuse.
  `FuseSocket` <-> `FuseBlades` refuses a fuse of another size.
- Each way exports a `PanelFeature` kind `fuse`, so an `Enclosure` around
  the block gets a lid window over every fuse: pull and swap fuses with the
  lid on.
- `cadbuildr.electronics.enclosures.FuseRack` / `SLABatteryBox` are
  deprecated (they leave in 0.8): build the case from `Enclosure` around the
  block or the `SLABlock`s.

### Hardware

`CableGland(thread)` (M12-M32, PG7-PG16; `seat` `GlandSeat`), `MembraneVent(size)` (Gore PolyVent M12; `seat` `VentSeat`), `Spacer(size, length)`,
`HeatSetInsert(size)`, `ButtonCap(diameter, reach, lid)`, `BatteryHolder(cell, count)`,
`DinRail(profile, length)`, `RackPanel(units, width)` (EIA-310 slots, `ScrewHole` group `rack`).

### Stacks, displays, panel parts, rack, DIN, BOM (more recipes)

```python
from cadbuildr.electronics.enclosures import (
    Enclosure, PrintedShell, RackShell, PiHatStack, Stack, DisplayModule,
    DinHousing, DinRail, WeatherStation,
)
from cadbuildr.vendors.arduino import ArduinoUno
from cadbuildr.vendors.espressif import ESP32DevKit
from cadbuildr.vendors.raspberrypi import RaspberryPi

# A HAT on 11 mm spacers is ONE content: cutouts at both boards' ports.
Enclosure(contents=[PiHatStack()], style=PrintedShell())
# Your own stack: hole patterns must match (ContentsError otherwise).
# Stack(RaspberryPi(), my_hat, gap=11)

# A display module: window = viewing area, pane pocketed under it (WindowPane).
Enclosure(contents=[ESP32DevKit(), DisplayModule("OLED 1.3in SH1106")], style=PrintedShell(pane=1.0))

# Panel-mount parts cut to their real shapes (C14 keyed outline, USB-C stadium...).
Enclosure(contents=[ArduinoUno()], style=PrintedShell(),
          panel_parts=[("+x", "iec-c14"), ("auto", "rocker-kcd1"), ("auto", "usb-c-panel")], headroom=12)
# kinds: rocker-kcd1, toggle-mts, usb-c-panel, iec-c14, dc-jack-panel, pot-16mm

# 19-inch rack chassis: fewest units, contents turned so ports face the front panel.
rack = Enclosure(contents=[RaspberryPi(), ArduinoUno()], style=RackShell(width="19in"))
rack.group("rack")       # EIA-310 ear slots, re-exported

# Modular DIN housing (EN 43880 step profile) on a rail.
from cadbuildr.foundation import Assembly
asm = Assembly(); rail = DinRail(length=200); asm.ground(rail)
asm.connect(DinHousing(modules=2).interface("din"), rail.interface("front"))

# Grouped BOM of any case (shell parts with process, screws, inserts, glands...).
rack.bom()

# The showcase: ESP32 + BME280 + 18650, louvres, gland, toggle switch, label.
WeatherStation(board="ESP32DevKit", sensor="BME280", cell="18650")
```

Battery packs (cells: `hardware.CELLS` AAA..26650, `POUCH_CELLS` IEC 61960-3):

```python
from cadbuildr.electronics.enclosures import CellPack, CellTray, CellTestFixture, PouchCell

# 4S4P 26650 pack (holders, nickel strips, 5 mm balancer board) in a SEALED
# case: screwed lid + 1.5 mm ISO 3601 cord in the rim groove (wall >= 3.7 mm),
# IP67 intent, M12 membrane vent. Pass the measured lead ODs to the glands.
Enclosure(contents=[CellPack(cell="26650", series=4, parallel=4)],
          style=PrintedShell(closure="screws", gasket=1.5, wall=4.0),
          glands=[("+x", "M16", MAIN_OD), ("+x", "M16", MAIN_OD), ("-x", "M12", BAL_OD)],
          membrane_vents=[("-x", "M12")], ip="IP67")
CellTray(cell="18650", columns=4, rows=5, clearance=1.0)    # diametral clearance, lead-in, push-out holes
CellTestFixture(length=260, height=100, thickness=60)        # 2 plates, 4 x M8, type K thermocouple groove
```

Runnable examples: `examples/enclosures/battery_pack_4s4p_26650.py`,
`examples/enclosures/cell_tray_18650.py`, `examples/enclosures/cell_test_fixture.py`.

`SheetMetalShell(bend_radius=..., k_factor=...)` models every bend with its
inner radius and reports flat blanks in `case.checks`.

### When it fails (read the message, do not work around it)

- `FitError` — the contents do not fit the style: wall too thin for the gasket,
  no extruded series wide / long / tall enough (the message lists each series'
  reason), no room for a gland, rotation not a multiple of 90.
- `LoopMismatch` — a cutout / boss no longer lines up with its port / hole
  (you changed a content after generating its case: regenerate).
- `IncompatibleInterfaces` — a cutout smaller than the port, a gland thread
  shorter than the wall.
- `case.checks` lists openings no wall reaches (too far inside) and styles that
  do not use mounting holes (extruded card guides).

## PC/104 boards and stacks (`cadbuildr.electronics.pc104`)

```python
from cadbuildr.electronics.pc104 import BOARD, HEADER, PC104Board, PC104Stack

eps = PC104Board(top_height=11, label="EPS", pn="SPC-1101")    # components block 11 mm tall
obc = PC104Board(top_height=0, label="OBC carrier", carry=[(module, (0, -8))])
stack = PC104Stack([eps, obc])        # bottom-up on four M3 tie rods + spacers
```

- `BOARD`: PC/104 v2.4 outline 3.550 x 3.775 in, the four (asymmetric)
  mounting holes, 0.600 in stack pitch, component height limits.
  `HEADER`: CubeSat Kit H1/H2 stack-through headers (2 x 26, 2.54 mm).
- Board frame: centre on Z, bottom face z = 0, +Z component side, headers
  along the +Y edge. Interfaces `h1_socket`/`h2_socket` (top) and
  `h1_pins`/`h2_pins` (bottom) mate board to board; anchors `bottom`, `top`.
- `carry=[(module, (x, y))]`: daughter modules on M2 x 9 standoffs instead
  of the component block. `compose_board` / `daughter_holes` are the blocks
  catalog templates use to build vendor boards.
- `APPROXIMATED` lists what is drawn without a published value (header
  position and body, component block, tie-rod clamping).

## FPV drone electronics (`cadbuildr.electronics.fpv`)

Real SKUs with published sizes (`fpv.SOURCES`); `*_EST` keys are drawn values, named so.

```python
from cadbuildr.electronics.fpv import (
    FlightStack, MicroCamera, VideoTransmitter, LollipopAntenna,
    Receiver, RxAntennaTube, LipoPack,
)
stack = FlightStack("speedybee-f405-v4-55a", pigtail_run=60, pigtail_rise=20)
pack = LipoPack("tattu-r-line-v3-6s-1300")   # V4 / V6 too (LIPOS)
```

- `FlightStack`: 30.5 mm FC over 4-in-1 ESC, MCU / gyro / MOSFETs / pads /
  JST-SH / USB-C, grommets, nylon nuts, low-ESR capacitor on the battery
  pads, XT60 pigtail sized by `pigtail_run` / `pigtail_rise`. Interfaces
  `bottom` (on a frame's stack plate) and `xt60`.
- `MicroCamera` (19 mm, `side_left` / `side_right` on side plates),
  `VideoTransmitter` (`back`), `LollipopAntenna` (`mount` on a printed
  mount), `Receiver` (`back`), `RxAntennaTube` (`base` on an arm).
- `LipoPack`: wrap, label, cell edges, main leads to an XT60 (`xt60`,
  mates the stack's), balance lead + JST-XH, `bottom`. `pack.lead_end`
  says where the XT60 hangs (pack frame), for sizing the pigtail.

## Batteries (`cadbuildr.electronics.batteries`)

Was `cadbuildr-batteries` (`import cadbuildr.batteries` still works for one
release, with a DeprecationWarning). Items have ids
`electronics.batteries:<Class>`.

Use it whenever a model contains a battery cell or a pack. Every number
comes from the published sources
(source keys `[Sn]` in the
docstrings). A figure the sources do not give raises `UnknownValueError`:
pass it from your datasheet, never guess it. The case comes from
`cadbuildr.electronics.enclosures`.

```python
from cadbuildr.foundation import show
from cadbuildr.electronics.batteries import CellPack
from cadbuildr.electronics.enclosures import Enclosure, PrintedShell, gland_for

pack = CellPack(cell="26650", series=4, parallel=4, gap=2.0, plenum=True,
                group_current=20, cell_voltage=3.2, capacity_ah=CAPACITY_AH)
case = Enclosure(contents=[pack],
                 style=PrintedShell(closure="screws", gasket=1.5, wall=4.0),
                 glands=[("+x", gland_for(LEAD_OD), LEAD_OD)],
                 membrane_vents=[("-x", "M12")], ip="IP67")
print([i for i in case.check() if i["severity"] != "info"])   # [] = backed design
show(case)
```

`CAPACITY_AH` and `LEAD_OD` are yours: the catalogue has no capacities and a
wire gauge is not a cable OD.

### The design guide (12 steps)

#### 1. Parse the prompt into a pack spec

- Chemistry and cell (SKU or size), S, P, target V, Ah and Wh.
- Continuous and peak current, IP target, connector, wire AWG, mounting.
- Anything missing gets a **named default** and you say so in the answer
  (`cell="18650"`, `ip="IP54"`, `connector=connector_for(current)`).

#### 2. Pick cells from the catalogue, never from the name

```python
from cadbuildr.electronics.batteries import CylindricalCell, PrismaticCell, PouchCell, cylindrical_envelope, parse

cylindrical_envelope("21700")                 # (21.55, 70.15): Molicel P45B max [S19][S20]
CylindricalCell(cell="18650", top="protected")  # Samsung 35E + 4.5 mm protected top
PrismaticCell(model="EVE LF304").spec.preload   # (3000.0, 7000.0) N
PouchCell(model="503450", end_of_life=True)     # +10 % thickness [S44]
parse("ICR19/66")                               # IEC 61960: max 19 x 66
```

- Size pockets from the datasheet **max** envelope and the top style
  (flat / button / protected: +0 / +2 / +4.5 mm).
- Pack energy is `S x P x V x Ah`. `pack.check()` warns above **100 Wh**
  per battery and **20 Wh** per cell (IATA small-battery limits [S139]):
  above them the pack ships as PI 965 Section IA (UN3480, <= 30 % SOC).

#### 3. Layout

- S along X, P along Y (`CellPack`, `CellHolder`).
- **Square** grid: simple strips and printed holders; the default for
  P <= 4. **Honeycomb** (`grid="honeycomb"`, rows `pitch x sqrt(3)/2`): about
  13 % smaller footprint, zig-zag strips; use it when the footprint is the
  constraint.
- Pitch = D_max + fit + web. Cell gap **>= 2 mm** (`gap=2.0`) for
  propagation; **3 mm + mica** (`gap=3.0, mica=True`) for high energy
  [S145]. The legacy 1.9 mm gap is a `check()` warning.
- Polarity alternates per series group, so the positive caps vent **both
  up and down**: choose the vent side and the BMS side (`vent_faces`).

#### 4. Interconnect

```python
from cadbuildr.electronics.batteries import strip_grade, strip_layers, Busbar, busbar_for

strip_grade(7.5)          # "acceptable" per 0.2 x 7 strip (table B [S76])
strip_layers(20)          # 3 stacked 0.2 x 7 strips
busbar_for(250)           # "1/8 x 1" (270 A [S77])
Busbar(model="EVE LF280K", bar="1/8 x 1", current=200)   # holes from pole c-c, slotted
```

- Size strips from **table B**, never table A. Above about 10-15 A per group
  stack layers or move to copper / busbars.
- Busbar holes come from the pole c-c (123.0 mm LF280K) plus the gap,
  slotted for tolerance and swelling; torque <= 6-8 N.m [S33][S35].
- Creepage **>= 1.25 mm** across plastic between opposite-polarity strips
  and busbars for packs up to 63 V (IEC 60664-1 PD2 group III [S137]);
  `pack.check()` measures it (4.0 mm above 63 V, the 400 V row).

#### 5. BMS and sensing

```python
from cadbuildr.electronics import BMSBoard, balance_header
BMSBoard(model="Daly 4S LFP 60A")    # 80 x 61 x 16 outline [S84]
balance_header(4)                    # JST XH, S + 1 = 5 pins, 14.9 mm wide [S81]
```

- Board outline by S and current; balance header = **XH S + 1**.
- The board sits on a 1 mm insulating pad over the strips (`CellPack`
  draws `bms_pad`). Thermistors at the block centre
  (`holder.thermistor_centre`) and beside the FETs [S125].
- Short, equal balance leads.

#### 6. Power path

```python
from cadbuildr.electronics import PowerConnector, connector_for, Fuse, ring_terminal
from cadbuildr.stdlib.standards.wire import wire_for, ampacity

connector_for(40)            # "XT90": XT60 is 30 A continuous [S86]..[S89]
Fuse(name="MIDI")            # fuse close to pack +
ring_terminal(10, "1/4in")   # ring by AWG and imperial stud (metric unknown)
wire_for(40, ambient=35)     # 10 AWG: ampacity with the 0.82 derating [S95]
```

- Main fuse close to the pack + terminal (MIDI / MEGA / Class T by current).
- Connector vs wire by current; Anderson outlines are unknown (they raise).

#### 7. Enclosure

- Pass the pack as `contents` of `Enclosure`; the style follows the
  process (`PrintedShell`, `SheetMetalShell`...).
- Sealed: the wall must be >= groove + 1.6 mm (1.5 mm ISO 3601 cord: 3.7 mm).
- Glands from the **measured cable OD** against the clamp range:
  `gland_for(od)` and `glands=[(wall, thread, od)]` (Lapp ST-M [S110]).
  `pack.check()` reports each lead gland against its OD.
- The IP target decides vents: slots / hex / round only up to IP4X /
  IP5X-with-filter; **IP6X / IPX7 need a membrane vent**
  (`membrane_vents=[("-x", "M12")]`, Gore PolyVent [S112]) and no openings
  (`ip="IP67"` enforces it). Put a degassing vent at the vent plenum
  (`degassing_vent=(wall, "Gore MultiVent", hole_from_datasheet)`).

#### 8. Thermal vs sealing

- Sealed means conduction only: cells or BMS FETs against the wall through
  a gap pad, or an aluminium base / heat-sink lid.
- The closure must hold the gasket squeeze: close sealed cases with
  **screws**. A snap lid over a gasket is a `check()` warning (load data
  unknown).

#### 9. Mechanical

- Retain both cell ends (cups >= 10 mm [S148]) against shock and vibration
  (UN 38.3 T3 / T4 [S131]).
- Strain-relieve every lead (glands or clamp bosses); no load on solder or
  weld joints.
- Prismatic: `CompressionFixture` sized to the preload and the end-of-life
  swelling force (LF304 30 kN, MB31 50 kN [S35][S37]).
- Pouch: +10 % thickness with compliant foam (`end_of_life=True`).

#### 10. Labelling and service

- A flat label area of at least 100 x 70 mm for rating, chemistry, Wh and
  polarity [S142]; polarity marks next to the terminals.
- Access to the balance connector and the fuse without opening the cell block.

#### 11. Verify

- `pack.check()` and `case.check()` show **no warnings** (infos are notes:
  read them, they name what was not checked).
- Screenshot in the Prototype (iso plus an orthographic front / top / side)
  and describe each image before judging it.
- Report V, Ah, Wh, mass (sum of cell masses + an estimate) and the IP
  claim, with what backs it (gasket, membrane vent, screwed lid, cable ODs).

#### 12. Never

- Size from nominal names (`18650` is not 18 x 65: the 35E is 18.55 x 65.25).
- Cover vent caps with solid strips: keep >= 2 mm free (`plenum=True` [S147]).
- Claim IP67 with slot vents (or with a snap lid over the gasket).
- Invent connector, fuse, gland or vent outlines: use the library parts, and
  pass datasheet values where they raise `UnknownValueError`.

### pack.check()

`CellPack.check()` returns issues in the `assembly.check()` shape
(`{severity, code, interfaces, components, delta, message, fix}`):

| code | severity | rule |
|---|---|---|
| `battery.energy` / `battery.cell_energy` | warning above 100 Wh / 20 Wh per cell; info when V or Ah unknown | [S139] |
| `battery.strip_current` | error above table B acceptable; info otherwise or when `group_current` is unset | [S76] |
| `battery.creepage` | error below 1.25 mm (4.0 mm above 63 V) between strips of different groups on a face | [S137] |
| `battery.cell_gap` | warning below 2 mm | [S145] |
| `battery.vent_clearance` | warning below 2 mm free above the caps | [S147] |
| `battery.gland_cable_od` | error outside the clamp range; info (warning for IPX5+) without an OD | [S110] |

`Busbar.check()` reports `battery.busbar_current` against the copper
ampacity [S77] (over-current already raises at construction).

### Pack internals

```python
from cadbuildr.electronics.batteries import CellHolder, CellPack, CompressionFixture

CellHolder(cell="18650", columns=4, rows=3, grid="honeycomb", gap=2.0)
CellPack(cell="18650", series=4, parallel=2, gap=2.0, plenum=True, group_current=15)
CompressionFixture(model="EVE LF304", cells=4, rod="M10").rod_stress   # MPa at 30 kN EOL
```

Runnable examples: `examples/batteries/pack_4s2p_plenum.py`,
`examples/batteries/busbar_lf280k.py`, `examples/batteries/compression_lf304.py`,
and the sealed 4S4P 26650 case in
`examples/enclosures/battery_pack_4s4p_26650.py`.
