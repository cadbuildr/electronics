# Cables and harnesses

`cadbuildr.electronics.cables` and `harness.py`: routed cables with cut lengths, wiring tables and checks.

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
- **Along a hinge axis.** Put two neighbouring `Via(point, link=..., axial=True)` on the axis of a
  joint, one on each link: the cable twists there, keeps its length at every angle and needs no
  `ServiceLoop`. A flat cable is drawn as a tube of its `Section.rolled` size between them.
- **Makers' plugs.** `register_plug(PlugSpec(kind, ..., fits=("<port kind>",)))` adds a cable end.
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

Crimp contacts become BOM lines when `cadbuildr-bom` is installed
(`pip install "cadbuildr-electronics[bom]"`); without it they are still
listed by `bom_rows()`.

### Wire by wire

`Harness(name, wires=True)` draws every cable made of loose wires as separate wires that land on the pins of
detailed plugs. Loose wires slide past each other, so the bend radius is that of one wire. Without it, a cable is
one round body, which is lighter to show. `wired(section)` does the same for one section. The ready-made leads
(`feetech-5264-lead`, `sg90-lead`, `stemma-qt`) are always drawn wire by wire.

### Ties, sleeves and given routes

A real harness is tied down and sleeved. `Tie(point, along, diameter, link, wall)` puts a cable tie
round the cables at a point; `wall` is the way to the surface, and adds an adhesive mount under it.
`Laid(pieces)` replaces `via` with a route of your own: a piece with one
link lies still on it, a piece with two hangs free between them. `sleeve_for(diameter)` picks the
braided sleeve that closes on a bundle. Sizes come from the vendors' data sheets; the source file
marks the few that are estimates (`est.`).

### On a robot

How a harness maker lays cables, for bundles up to about 13 mm. Numbers are from
[NASA-STD-8739.4A](https://nepp.nasa.gov/files/27631/nstd87394a.pdf) unless another source is named. They are for
aerospace harnesses, so a hobby robot can be looser.

| Rule | Value |
|---|---|
| Inside bend radius of a finished harness (AWG 10 or smaller, no coax) | 10 x its diameter is best, 3 x is the least |
| Tie spacing, bundle up to 6.4 mm | 19 mm at most |
| Tie spacing, bundle up to 12.7 mm | 38 mm at most |
| First tie behind a connector | 25 to 50 mm |
| Breakout | a tie right before and right after it |
| Wires at a connector | slack, never pulled |

- Every wire ends in its real connector, a soldered joint under heat shrink, a ferrule or a splice. A wire that stops
  on a bare pin is never finished work.
- Tie each lead to both links of a joint, so one short free span moves. Cross close to the joint's axis.
- A tie on a robot arm holds the cable without crushing it, and the cable keeps its natural curve
  ([Robotiq](https://blog.robotiq.com/how-to-do-a-proper-cable-management)).
- Three or more cables over one joint, or a handful of thin wires going the same way, go in one `BraidedSleeve`
  (`bus.run(..., braid=True)`, members with `inside=(name,)`), tied at both mouths.
- Use the slots and windows the design has for its cables. Everything else runs along a wall, not through open space.
- Pick the shortest stock length that reaches in every pose. Spare length is folded and tied, not left hanging.

## Wiring harnesses (`harness.py`)

Cables and connectors as real CAD for robots and products:

- connector housings with datasheet envelopes and `mate`/`wire` anchors: JST EH/PH/SH, XT30, PicoBlade, Dupont, FFC ends, USB.
- `Segment` runs from `End` to `End` through link-tagged `Via`s, with `ServiceLoop`/`SlackLoop` at joints. Corners are filleted to the cable's bend radius, then swept: one `Sweep(Circle|Rectangle, Spline3D)` per line or arc piece.
- `Harness.parts(link)` splits each cable where the link changes, so every half moves with its own link.
- `Harness` reports the cut list (±5 mm), the BOM (housings, crimps, wire by gauge/colour) and the mass.
- Checks: HRN-001 bend radius, HRN-002 clash with parts, HRN-003 joint stretch or missing loop, HRN-004 current vs ampacity/contact rating, HRN-005 unverified data. `harness_checks(h, robot, meshes, net)` returns them as plain dicts; the mesh checks need the `harness-checks` extra.
