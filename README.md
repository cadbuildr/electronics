# cadbuildr.electronics

## Summary

3D models of common PCB components (passives, LEDs, headers and sockets, USB-A/Micro-B/C,
HDMI, microSD, JST, RJ45, ICs in DIP/SOIC/QFP/QFN/SOT/TO packages, switches, displays) plus a
footprint-driven framework: one `place(...)` call drills the land pattern into the board and
seats the 3D body, so holes and bodies can never drift apart. Ready boards (Arduino, Raspberry
Pi, ESP32, Feather, display modules) expose their mounting holes as `ScrewHole` interfaces and
their connectors as `ConnectorPort` anchors, so standoffs, stdlib screws and the generated
enclosure tray `connect` to them. Every item is a library configurable (manifest + widgets).

Two sub-libraries live in the same package (0.3.0 merged `cadbuildr-batteries` and
`cadbuildr-enclosures` in, see [`CHANGELOG.md`](CHANGELOG.md)):

- [`cadbuildr.electronics.batteries`](#batteries-cadbuildrelectronicsbatteries): sourced battery
  cells, holders, strips, busbars, cell packs, compression fixtures and pack checks.
- [`cadbuildr.electronics.enclosures`](#enclosures-cadbuildrelectronicsenclosures): cases
  generated around their contents (printed, sheet metal, flat-pack, extruded, rack).
- `cadbuildr.electronics.fpv`: FPV drone electronics from real SKUs (FC/ESC stack with
  capacitor and XT60 pigtail, 19 mm camera, VTX + lollipop antenna, ELRS receiver, 6S LiPo);
  ids `electronics.fpv:<Class>`.

Their items have the ids `electronics.batteries:<Class>` and `electronics.enclosures:<Class>`.
`import cadbuildr.batteries` / `import cadbuildr.enclosures` still work for one release (same
modules, DeprecationWarning).

## Tags

cad, python, pcb, electronics, footprint, assembly, battery, cells, li-ion, lifepo4, 18650, 21700, iec-61960, enclosure, case, 3d-printing, sheet-metal, laser-cut, library

## Status

yellow

## Guidelines

- A component owns its footprint: define pads once in `footprint()`, never on the board.
- Dimensions are millimetres; through-hole pads use `drill > 0`, SMD lands `drill == 0`.
- The board is the only thing that drills holes (via `PCB.place` / `mounting_hole`).
- Build bodies from `Sketch` + `Extrusion` helpers in `_solids.py` to keep DAGs kernel-agnostic.
- Place with anchors and joints (`place_<ref>` on the board, `seat` on the part); never hand-build transforms.
- Every public part / board / module is a `@part` / `@assembly` with typed inputs (`OneOf` tables
  from `constants.py` or `data/packages.json`, `Num` with bounds) and a docstring `Args:` section.
- Interface names are a contract other libraries build on (enclosures, robotics): `mount_<n>` /
  `mount_<n>_under` (`ScrewHole`), `top` / `bottom` (`PlaneFace`), `port_<ref>` (`ConnectorPort`).
  Add, never rename.
- Bad input raises a named `ElectronicsError` subclass whose message names the fix.
- Agent/user-facing usage lives in [`SKILL.md`](SKILL.md), one section per sub-library.
- Reference boards (`boards/`) are recognisable approximations, not pin-accurate clones.
- `batteries`: every table row carries `src` keys that resolve in `sources.SOURCES`
  (published datasheets and standards); `unknown` is `None` here and raises
  `UnknownValueError`, never a guess. Size pockets from the datasheet **max** envelope.
- `enclosures`: never ask for coordinates; read contents through interfaces (`bottom`,
  `mount_under` `ScrewHole`s, `ConnectorPort`, `PanelFeature`) and loop-check every generated
  feature with `connect`. Styles are strategies (`Style.prepare` / `Style.build`) that only
  read the `Fit`. Fail with `FitError` / `ContentsError` naming what does not fit.
- Sub-library items use `cadbuildr.electronics._library.part` / `assembly` (explicit
  `electronics.<sub>:<Class>` ids), never the foundation decorators directly.

## Install / develop

```bash
pip install cadbuildr-electronics      # from PyPI
# or, working from a clone:
uv sync --all-extras --dev
uv run --no-sync pytest -q
```

## Quick start

```python
from cadbuildr.foundation import show
from cadbuildr.electronics import PCB, PinHeader, Resistor, LED

pcb = PCB(50, 24, color="blue")
pcb.place(PinHeader(positions=2), ref="J1", x=-20, y=0)   # drills board + seats body
pcb.place(Resistor("220"),        ref="R1", x=-2,  y=0)
pcb.place(LED("red"),             ref="D1", x=18,  y=0)
show(pcb)
```

Declarative form (the "standard format" of components + placements):

```python
from cadbuildr.electronics import PCB, Placement, Resistor, LED, PinHeader

PCB.from_placements(50, 24, [
    Placement(PinHeader(positions=2), "J1", -20, 0),
    Placement(Resistor("220"),        "R1",  -2, 0),
    Placement(LED("red"),             "D1",  18, 0, rotation=0),
])
```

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
[`docs/SCALING.md`](docs/SCALING.md). Generated parts on a board:

![generated parts](docs/gallery/catalog_generated.png)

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

Rendered with CADbuildr from [`examples/two_sided.py`](examples/two_sided.py) (iso · top · bottom). The bottom view is mirrored, as seen from below:

![two-sided board: top and bottom parts at several rotations](docs/gallery/two_sided.png)

![view sequence](docs/gallery/two_sided_views.gif)

## What's in the box

| Family | Parts |
|--------|-------|
| Passives | `Resistor` (E12 values), `ResistorSMD`, `CeramicCapacitor`, `ElectrolyticCapacitor` (standard cans), `ChipPackage` (0402–2512 R/C, SOD-123, SMA) |
| Semiconductors | `LED`, `Diode` (DO-35/DO-41/DO-201AD), `SOTPackage` (SOT-23-3/5/6, SOT-223), `TOPackage` (TO-92, TO-220 with heatsink `ScrewHole`) |
| ICs | `DIP`, `SOIC`, `QFP`, `DualInlinePackage`, `SmallOutlinePackage` (SOIC/TSSOP/MSOP/SSOP), `QuadFlatPackage`, `QFNPackage` (QFN/DFN + EP), `CatalogPart` (by MPN) |
| Connectors | `PinHeader`, `FemaleHeader`, `ScrewTerminal`, `USBTypeA`, `USBMicroB`, `USBTypeC`, `HDMIConnector`, `MicroSDSocket`, `JSTConnector` (PH/XH/SH), `RJ45`, `BarrelJack` |
| Electromechanical | `Crystal`, `TactileButton` (6x6 / 12x12), `SlideSwitch`, `Buzzer` |
| Displays | `DisplayPanel` (0.96"/1.3" OLED, 1602/2004 LCD) |
| Battery power (`power.py`) | `PowerConnector` (XT30/60/90 bodies; Anderson PP/SB ratings, outline unknown), `Fuse` (MINI, MIDI, MEGA, Class T, 5x20, 6.3x32), `BMSBoard` (Daly, JK), `balance_header(s)` = JST XH S + 1, `connector_for(A)`, `ring_terminal(awg, stud)`; figures from the published sources |
| Hardware | `Standoff` (M2/M2.5/M3, F-F / M-F) |
| Boards | `ArduinoUno`, `ArduinoNano`, `ArduinoMega`, `RaspberryPi`, `RaspberryPiZero`, `RaspberryPiPico`, `ESP32DevKit`, `Feather` |
| Modules | `OledModule`, `CharacterLCD` |
| Board trays | `PCBEnclosure` (tray from mounts + ports), `BoardInEnclosure` (full cases: `enclosures` below) |
| Showcase | `MacroKeypad` |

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
[docs/KICAD_IMPORT.md](docs/KICAD_IMPORT.md).

## Interfaces: connect hardware and enclosures to a board

```python
from cadbuildr.foundation import Assembly
from cadbuildr.stdlib.fasteners.screws_and_bolts.din912_part import DIN912Screw
from cadbuildr.electronics import Standoff, BoardInEnclosure
from cadbuildr.electronics.boards import RaspberryPi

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
`cadbuildr.electronics.interfaces`. Examples: [`examples/enclosure.py`](examples/enclosure.py),
[`examples/pi_on_standoffs.py`](examples/pi_on_standoffs.py).

## Batteries (`cadbuildr.electronics.batteries`)

Battery cells and pack internals. Every
number comes from the published sources and carries its source key; a
figure the map marks `unknown` raises `UnknownValueError` and names the input
that takes your datasheet value. Nothing is invented.

- **Cells** (`cells.py`): `CylindricalCell` (10440 to 4695, per-SKU datasheet
  max envelope and mass, flat / button / protected top for 18650),
  `PrismaticCell` (EVE LF280K / LF304 / MB31 / LF105, CATL CB310: envelope,
  pole centre distance, M6 female thread, compression and swelling forces),
  `PouchCell` (TTWWLL small cells, A123 and Kokam, +10 % end-of-life
  swelling), `CoinCell` (CR2032 / 2025 / 2016, LR44), `PrimaryCell` (AA, AAA,
  C, D, 9 V with IEC 60086 names), `SLABlock` (Yuasa NP7-12, CSB GP1272,
  Yuasa NP12-12, F1 / F2 tabs).
- **Designations** (`designation.py`): `parse("ICR19/66")`,
  `parse("ICP9/35/48")`, `parse("18650")`, `parse("503450")`. IEC figures
  are max envelopes; trade codes are nominal.
- **Pack internals** (`pack.py`, `interconnect.py`): `CellHolder` (square or
  honeycomb grid; `snug` +0.3 / `free` +1.0 printed or `commercial` -0.15
  fit; `gap=` >= 2 mm propagation, `mica=`), `CellPack` (`gap`, `mica`, 2 mm vent `plenum`, table-B strip check with
  `group_current`), `NickelStrip` + `strip_grade()` / `strip_layers()`
  (table B), `Busbar` (copper ampacity rows, slotted M6 clearance holes),
  `CompressionFixture` (LFP stack sized for the EOL swelling force, rod
  stress from the stdlib stress area).
- **Checks** (`checks.py`): `pack.check()` returns issues in the
  `assembly.check()` shape: Wh vs 100 Wh / 20 Wh per cell (IATA [S139]),
  strip current (table B) and `Busbar.check()` (ampacity), creepage >= 1.25 mm
  between opposite-polarity strips (IEC 60664-1 [S137]), cell gap >= 2 mm
  [S145], >= 2 mm free above the caps [S147], and inside an `Enclosure` its
  lead glands against the measured cable OD. The BMS board sits on a 1 mm
  insulating pad (`bms_pad`).
- **Back-compat**: `CELLS`, `POUCH_CELLS`, `CellPack` and the holder / BMS
  constants live here; `cadbuildr.electronics.enclosures` re-exports them.

```python
from cadbuildr.foundation import show
from cadbuildr.electronics.batteries import CylindricalCell, PrismaticCell, parse

cell = CylindricalCell(cell="21700")      # Molicel P45B, 21.55 x 70.15 max
lfp = PrismaticCell(model="EVE LF280K")   # poles 123.0 c-c, M6 female 6 deep
print(parse("ICR19/66"))
show(cell)
```

Runnable files in [`examples/batteries/`](examples/batteries/).

## Enclosures (`cadbuildr.electronics.enclosures`)

Enclosures generated around what goes inside. `Enclosure(contents=[...],
style=...)` reads each content item's bounding box, seat, mounting holes and
connector / panel openings, and builds a case in a manufacturing style:

| Style | Parts | Closes with |
|---|---|---|
| `PrintedShell` (`"printed"`) | tray with bosses, lid with locating lip | 4 corner screws into pillars, or snap bumps |
| `SheetMetalShell` (`"sheet_metal"`) | U base (floor + side walls + end flanges), U lid | screws through the lid ends into the flanges |
| `FlatPackBox` (`"flatpack"`) | six laser-cut plates with tabs and slots | press-fit / glue |
| `ExtrudedBox` (`"extruded"`) | aluminium tube with card guides, two end panels | 4 screws per end panel |
| `RackShell` (`"rack"`) | 19" / 10" rack tray + EIA-310 front panel + cover, fewest units | rack screws |

Bosses / spacers go under every `ScrewHole` of group `mount_under`, cutouts on
the wall each `ConnectorPort` faces, windows over every `PanelFeature` (LEDs,
buttons, displays) — and each one is **loop-checked** with `assembly.connect`,
so a moved connector or hole fails loudly (`LoopMismatch`) instead of
leaving a misaligned cutout.

```python
from cadbuildr.foundation import show
from cadbuildr.electronics.boards import ESP32DevKit
from cadbuildr.electronics.enclosures import Enclosure, PrintedShell, BatteryHolder

case = Enclosure(
    contents=[ESP32DevKit(), BatteryHolder(cell="AA", count=2)],
    style=PrintedShell(vents="hex", closure="screws"),
    glands=[("+x", "M12")],
)
assert [i for i in case.check() if i["severity"] != "info"] == []
show(case)
```

The library configurable `BoardEnclosure(board=..., style=...)` does the same
for one ready board, with every option as a widget: change `board` and the
case re-fits.

Hardware parts with interfaces: `CableGland` (Lapp SKINTOP ST-M clamp ranges,
ISO 261 / DIN 40430 threads, hex flange with O-ring groove, dome nut;
`GlandSeat` <-> `GlandHole`; `gland_for(cable_od)`), `MembraneVent` (Gore
PolyVent M12; `VentSeat` <-> `VentHole`),
`PanelMountPart` (rocker / toggle switch, panel USB-C, IEC C14 inlet, DC jack,
pot; real cut-out shapes), `Spacer`, `HeatSetInsert`, `ButtonCap`,
`BatteryHolder`, `DisplayModule` + `WindowPane`, `SensorBreakout`, `DinRail`
(EN 60715), `DinHousing` (EN 43880 modular), `RackPanel` (EIA-310).

Battery packs: `CellPack(cell, series, parallel)` (cells upright in printed
holder brackets, nickel strips, 5 mm balancer board) is a content item, so
`Enclosure(contents=[CellPack("26650", 4, 4)], style=PrintedShell(gasket=1.5,
wall=4.0), glands=[...], membrane_vents=[("-x", "M12")], ip="IP67")` is a
sealed pack case. The rim groove is the stdlib face gland for a stocked ISO
3601 cord; `ip=` refuses vent openings for IP6X / IPX7 and requires the gasket
and a membrane vent; a snap lid over a gasket is a `check()` warning because
the hooks are not checked against the cord load.
`CellTray` (pockets with diametral clearance), `PouchCell` (IEC 61960-3) and
`CellTestFixture` (two-plate compression fixture with a thermocouple groove)
complete the set; runnable files in [`examples/enclosures/`](examples/enclosures/).

Contents can be stacks: `Stack(base, layer, gap=11)` / `PiHatStack()` put
HATs on spacers and re-export every layer's ports. `case.bom()` lists the
shell parts (with process) and hardware. `WeatherStation` is the end-to-end
showcase.

```bash
python -m cadbuildr.foundation.library manifest cadbuildr.electronics.enclosures
echo '{"item": "electronics.enclosures:BoardEnclosure", "inputs": {"board": "RaspberryPi"}}' | python -m cadbuildr.foundation.library eval
```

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
[`docs/COMPONENT_REFERENCE.md`](docs/COMPONENT_REFERENCE.md).

## Visual verification

The library is checked by actually *rendering* it. `scripts/render.py` sends a
part's DAG to a local **kernel-api** (the same replicad/OpenCascade kernel the
web viewer uses — no GPU, no display, no cloud auth) and rasterizes the colored
mesh to a PNG. Full setup in
[`docs/VISUAL_VERIFICATION.md`](docs/VISUAL_VERIFICATION.md):

```bash
# kernel-api running locally on :8087 (see the doc), then:
python scripts/render.py --target arduino -o /tmp/arduino.png
python scripts/render.py --gallery        -o /tmp/pcb_gallery
```

Checked-in reference renders (regenerate any time):

![component gallery](docs/gallery/components.png)

| Arduino Uno | Raspberry Pi |
|---|---|
| ![Arduino](docs/gallery/arduino_uno.png) | ![Raspberry Pi](docs/gallery/raspberry_pi.png) |

## Dependencies

### Upstream

- cadbuildr-foundation
- cadbuildr-stdlib (DIN 912 screws, thread stress areas and clearance holes)

## GitHub Pages demo (Vite + R3F)

A static browser demo (`kernel-api` + Pyodide) lives in `github-io/`. It builds
PCB examples in-browser and renders them via
[`@cadbuildr/sdk-react`](https://www.npmjs.com/package/@cadbuildr/sdk-react):

```bash
uv build                                   # produce the wheel for micropip
cd github-io && npm install && npm run dev # http://localhost:3008
```

See `github-io/README.md` for auth, the wheel pipeline, and the GitHub Pages
deploy workflow.
