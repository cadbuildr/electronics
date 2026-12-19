# cadbuildr-electronics

PCBs, electronic components, batteries, cables and enclosures as Python CAD,
built on [`cadbuildr-foundation`](https://github.com/cadbuildr/foundation).

![component gallery](docs/gallery/components.png)

## Install

```bash
pip install cadbuildr-electronics
pip install "cadbuildr-electronics[bom]"    # harness crimps as BOM lines
pip install "cadbuildr-electronics[kicad]"  # KiCad 9+ embedded 3D models
```

Until a release reaches PyPI, install it from its tag:
`pip install "cadbuildr-electronics @ git+https://github.com/cadbuildr/electronics@v0.5.0"`.

## Example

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

One `place(...)` call drills the land pattern into the board and seats the 3D
body from the same pose, so holes and bodies never drift apart, at any rotation
and on either side.

## What's included

- **Components and boards** (`cadbuildr.electronics`): passives, LEDs,
  diodes, ICs in DIP/SOIC/QFP/QFN/SOT/TO packages, headers, USB, HDMI,
  microSD, JST, RJ45, switches, displays; the `PCB` board framework whose
  mounting holes are `ScrewHole` interfaces and whose connectors are
  `ConnectorPort` anchors; KiCad and STEP board import; a data-driven
  catalog that builds a part from its MPN. Maker boards (Raspberry Pi,
  Orange Pi, Espressif, Arduino, PJRC, ST, Adafruit, SparkFun, Waveshare,
  Pololu) are one `cadbuildr-vendor-<maker>` package each on Hub-PyPI;
  `cadbuildr-electronics[boards]` installs them all.
  Guide: [docs/PCB.md](docs/PCB.md).
- **Batteries** (`cadbuildr.electronics.batteries`): cylindrical, prismatic,
  pouch, coin and primary cells from datasheets, holders, nickel strips,
  busbars, packs and pack checks. Guide: [docs/BATTERIES.md](docs/BATTERIES.md).
- **Cables and harnesses** (`cadbuildr.electronics.cables`): routed cables
  between ports with plugs, service loops over moving joints, cut lengths,
  wiring tables and bend/ampacity checks. Guide: [docs/CABLES.md](docs/CABLES.md).
- **Enclosures** (`cadbuildr.electronics.enclosures`): cases generated around
  their contents in printed, sheet-metal, flat-pack, extruded and rack styles,
  with glands, vents and panel parts. Guide: [docs/ENCLOSURES.md](docs/ENCLOSURES.md).
- **PC/104** (`cadbuildr.electronics.pc104`): PC/104 boards and stacks (v2.4
  outline and holes, stack-through headers, boards on M3 tie rods), e.g.
  `PC104Stack([PC104Board(label="EPS"), PC104Board(label="OBC")])`.
- **FPV** (`cadbuildr.electronics.fpv`): drone electronics from real SKUs
  (FC/ESC stack, camera, VTX, receiver, LiPo).

Every item is a configurable library item; list them with
`python -m cadbuildr.foundation.library manifest cadbuildr.electronics`.
`import cadbuildr.batteries` and `import cadbuildr.enclosures` still work for
one release, with a DeprecationWarning.

## Links

- Source and issues: <https://github.com/cadbuildr/electronics>
- Changelog: [CHANGELOG.md](CHANGELOG.md)
- Agent guide: [SKILL.md](SKILL.md)
- Developing, rendering and the browser demo: [docs/DEVELOPING.md](docs/DEVELOPING.md)

## Sources

Standard names (KiCad, JEDEC, IPC-7351B), dimensions and the license-clean 3D
model sources behind each part: [docs/COMPONENT_REFERENCE.md](docs/COMPONENT_REFERENCE.md).
Battery figures carry their source keys in the code.
