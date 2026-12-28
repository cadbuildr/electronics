# Boards and components

How `PCB.place` works, the parts it ships, board interfaces and imports.

## How the dual-action works

```
pcb.place(part, "R1", x, y, rotation, side)
  └─▶ board anchor  place_R1  (x, y, θ on the top or bottom face)
        ├─▶ PartModifier: pad anchors = place_R1.offset(pad) → copper lands + Hole drills
        └─▶ RigidJoint(place_R1 → part.seat), in Components   → the 3D body
```

One placement pose drives both the drills and the body, as one foundation
`Connection`, so holes always line up — at any rotation, on either side
(bottom-side parts are flipped over their X axis, which mirrors the land
pattern).

- **`Footprint` / `Pad`** (`footprint.py`) — the single source of truth for a
  part's pads, in the part's own frame. `seat_anchor(part)` gives any part
  its `seat` anchor.
- **`ElectronicComponent`** — base class for parts; subclasses build geometry
  and implement `footprint()`. Any `Part` can instead be decorated with
  `@footprint(...)`.
- **`PCBBoard`** (`board.py`) — the FR-4 slab with `top` / `bottom` anchors;
  `add_placement_anchor`, `footprint_operations`, `drill_operations`, `drill`.
- **`PCB`** (`pcb.py`) — the `Assembly` template that wires the two together
  and exposes `place`, `from_placements`, `mounting_holes_rect` and `bom`.

Rendered with CADbuildr from [`examples/two_sided.py`](../examples/two_sided.py) (iso · top · bottom). The bottom view is mirrored, as seen from below:

![two-sided board: top and bottom parts at several rotations](gallery/two_sided.png)

![view sequence](gallery/two_sided_views.gif)

## What's in the box

| Family | Parts |
|--------|-------|
| Passives | `Resistor` (E12 values), `ResistorSMD`, `CeramicCapacitor`, `ElectrolyticCapacitor` (standard cans), `ChipPackage` (0402–2512 R/C, SOD-123, SMA) |
| Semiconductors | `LED`, `Diode` (DO-35/DO-41/DO-201AD), `SOTPackage` (SOT-23-3/5/6, SOT-223), `TOPackage` (TO-92, TO-220 with heatsink `ScrewHole`) |
| ICs | `DIP`, `SOIC`, `QFP`, `DualInlinePackage`, `SmallOutlinePackage` (SOIC/TSSOP/MSOP/SSOP), `QuadFlatPackage`, `QFNPackage` (QFN/DFN + EP), `CatalogPart` (by MPN) |
| Connectors | `PinHeader`, `FemaleHeader`, `ScrewTerminal`, `USBTypeA`, `USBMicroB`, `USBTypeC`, `HDMIConnector`, `MicroSDSocket`, `JSTConnector` (PH/XH/SH), `RJ45`, `BarrelJack` |
| Electromechanical | `Crystal`, `TactileButton` (6x6 / 6x6x4.3 low plunger / 12x12), `RotaryEncoder` (EN11), `SlideSwitch`, `Buzzer` |
| Displays | `DisplayPanel` (0.96"/1.3" OLED, 1602/2004 LCD) |
| Battery power (`power.py`) | `PowerConnector` (XT30/60/90 bodies; Anderson PP/SB ratings, outline unknown), `Fuse` (MINI, MIDI, MEGA, Class T, 5x20, 6.3x32), `BMSBoard` (Daly, JK), `balance_header(s)` = JST XH S + 1, `connector_for(A)`, `ring_terminal(awg, stud)`; figures from the published sources |
| Hardware | `Standoff` (hex M2/M2.5/M3, F-F / M-F), `RoundStandoff` (M2/M2.5/M3, any diameter) |
| Boards | `ArduinoUno`, `ArduinoNano`, `ArduinoMega`, `RaspberryPi`, `RaspberryPiZero`, `RaspberryPiPico`, `ESP32DevKit`, `Feather` |
| Modules | `OledModule`, `CharacterLCD` |
| Board trays | `PCBEnclosure` (tray from mounts + ports), `BoardInEnclosure` (full cases: `enclosures` below) |
| Showcase | `MacroKeypad` |

## Interfaces: connect hardware and enclosures to a board

```python
from cadbuildr.foundation import Assembly
from cadbuildr.stdlib.fasteners.screws_and_bolts.din912_part import DIN912Screw
from cadbuildr.electronics import Standoff, BoardInEnclosure
from cadbuildr.vendors.raspberrypi import RaspberryPi

pi = RaspberryPi()
asm = Assembly()
asm.ground(pi)
asm.connect_all(lambda: Standoff("M2.5", 11, "male-female"), pi.group("mount_under"), own="top")
asm.connect_all(lambda: DIN912Screw("M2.5", 6, with_thread=False), pi.group("mount"))
assert asm.check() == []

box = BoardInEnclosure(board="ArduinoUno")   # tray bosses + USB / barrel cutouts, loop-checked
```

| Interface on a `PCB` | Type | Group |
|---|---|---|
| `mount_<n>` / `mount_<n>_under` | `ScrewHole(size, depth, drilled=True)` (+Z up / down) | `mount` / `mount_under` |
| `top` / `bottom` | `PlaneFace` | — |
| `port_<ref>` | `ConnectorPort(kind, width, height)`, +Z out of the mouth | `ports` |

`ConnectorPort` / `PanelCutout` and `HeaderPins` / `HeaderSocket` (with their mate rules) live in
`cadbuildr.electronics.interfaces`. Examples: [`examples/enclosure.py`](../examples/enclosure.py),
[`examples/pi_on_standoffs.py`](../examples/pi_on_standoffs.py).

## Import existing boards (KiCad, STEP)

Onboard a board that already exists instead of re-placing it by hand:

```python
from cadbuildr.electronics.kicad import import_kicad_pcb

pcb = import_kicad_pcb("board.kicad_pcb", model_dirs=["~/kicad-packages3D"])
print(pcb.report.summary())   # STEP bodies, stand-ins, missing models, ports
enclosure = PCBEnclosure(pcb)
```

It reads the outline and cut-outs, thickness, holes and slots, references,
top and bottom placement, and each footprint's 3D model (`ImportStep` with
KiCad's offset/rotation/scale, embedded models included). Parts without a
model get a catalog stand-in or a box, painted yellow and listed in
`report.missing_models`. Mounting holes and USB/RJ45/barrel connectors are
inferred, so `PCBEnclosure` gets bosses and cut-outs. Boards with only a
vendor STEP go through `pcb_from_step`. KiCad 5 to 10 files are supported.
Embedded models need zstd (`pip install cadbuildr-electronics[kicad]` below
Python 3.14).

Checked against KiCad's own exports on three open boards (holes, placement
and model bodies match to 0.001 mm): see
[docs/KICAD_IMPORT.md](KICAD_IMPORT.md).

## Scaling to catalog size

Writing a class per part doesn't scale; Digi-Key's ~18 M part numbers collapse
onto ~15 k footprints and a few dozen **package families**, because geometry is
a pure function of `Package/Case + Mounting + pins + pitch`, never the
electrical value. So there's a **data-driven catalog layer** (`catalog/`,
`families/`, `data/`):

```
 K family generators  ◀──  M packages (data)  ◀──  N parts (data)
   families/                data/packages.json       data/parts.csv
```

```python
from cadbuildr.electronics import Catalog, PCB
cat = Catalog.load()
pcb = PCB(40, 30)
pcb.place(cat.build_part("ATMEGA328P-AU"), "U1", 0, 0)  # MPN → TQFP-32, generated
pcb.place(cat.build_part("NE555P"),        "U2", 12, -8)  # MPN → DIP-8, generated

# ingest a Digi-Key Package/Case string straight to geometry:
cat.resolve_package_case("0805 (2012 Metric)", mounting="Surface Mount")  # → R_0805
```

Adding a part is one CSV row; a new package is one JSON row; a new family is one
generator class. Land patterns are generated to **IPC-7351B**. Full design in
[`docs/SCALING.md`](SCALING.md). Generated parts on a board:

![generated parts](gallery/catalog_generated.png)

## Library manifest

```bash
python -m cadbuildr.foundation.library manifest cadbuildr.electronics
```

lists every item (toolbar tab *Electronics*: Boards, Modules, Passives, Semiconductors, ICs,
Connectors, Electromechanical, Displays, Hardware, Enclosures, PCB, Catalog, Showcase) with its
inputs, configurations (package / value tables become named configurations), anchors and
interfaces.

For the standard names (KiCad / JEDEC / IPC), canonical dimensions, and
authoritative + license-clean 3D-model sources behind each part, see
[`docs/COMPONENT_REFERENCE.md`](COMPONENT_REFERENCE.md).
