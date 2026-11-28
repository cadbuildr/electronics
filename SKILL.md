---
name: cadbuildr-electronics
description: PCBs on foundation anchors + interfaces — parametric components (resistors, caps, LEDs, headers/sockets, USB-A/Micro-B/C, HDMI, microSD, JST, RJ45, DIP/SOIC/QFP, SOT/QFN/TO packages from catalog data) that carry their own footprint; PCB.place(part, ref, x, y, rotation, side) drills the board and seats the body from one anchor, top or bottom side. Ready boards (Arduino Uno/Nano/Mega, Raspberry Pi/Zero/Pico, ESP32, Feather, OLED/LCD modules) expose ScrewHole mounting holes (mount_<n>) and ConnectorPort anchors (port_<ref>); standoffs, stdlib screws and a generated enclosure tray connect to them.
---

# cadbuildr-electronics

Printed-circuit boards and the parts that go on them. **Never model a
resistor, header, IC package or a dev board by hand, and never compute pad,
hole or port positions yourself — place the part and the library does both;
connect hardware and enclosures to the board's interfaces.** Needs
`cadbuildr-foundation>=0.2.21` (library configurables, interfaces).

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
