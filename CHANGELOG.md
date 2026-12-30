# Changelog

All notable changes to `cadbuildr-electronics` are listed here. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions
follow [Semantic Versioning](https://semver.org/).

## [0.7.11] - 2026-12-30

### Added

- `GearmotorWheel` and `BoardInEnclosure` show a `base` face, so `connect`
  mounts them on a chassis; `GearmotorWheel` also shows its two screw holes.

### Changed

- A wrong model, style or layout is refused with the closest valid values and
  the whole list (`cadbuildr-stdlib` 0.6.7).
- `PCB.place` seats a part on its copper lands (0.035 mm above the board)
  instead of inside them, so a board has no overlapping parts.
- Every part and assembly docstring has a runnable example, its frame and its
  interface names, and every input a description with its unit.

### Fixed

- `GearmotorWheel`: wheels wider than the shaft (42x19, 90x10) stand clear of
  the gearbox.
- The skill imports `BNO055Breakout` and `BusServoAdapter` from their maker
  packages.

## [0.7.10] - 2026-12-28

### Added

- `CableTie(diameter, stretch=...)`: a loop longer one way than the other, for a
  flat bundle or the slots of a printed saddle.

## [0.7.9] - 2026-12-28

### Added

- `RotaryEncoder`: the 11 mm TT Electronics EN11 encoder, top adjust, with or
  without a push switch, plain or threaded bushing, 12 to 30 mm shafts.
- `TactileButton("6x6x4.3")`: the 6 mm button with the low, 4.3 mm plunger.

### Changed

- The `boards` extra accepts `cadbuildr-vendor-adafruit` 0.6.

## [0.7.8] - 2026-12-27

### Added

- `Harness.housing(name, "dupont-2x20", port)`: one housing shared by all the
  cables on a pin header. `housing.end(pins)` lands each wire in its own cavity.
- `End(finish=...)`: `solder`, `ferrule`, `splice` or `attached`. The joint, its
  heat shrink or the ferrule is drawn and counted in the BOM (`SolderJoint`,
  `Ferrule`). `End(pins=..., pitch=...)` lands soldered wires on the pads you name.
- `Harness(..., strict=True)` checks that every cable can be made as drawn.
  `findings()` then also reports, as errors, a bare wire end or a route that stops
  away from its connector (CBL-006), more than two wires in one contact (CBL-007) and
  a cable tie that holds nothing (CBL-008). Use it for a new harness. It is off by
  default.
- Tight bends on `Laid` routes are reported (CBL-001, as a warning).
- `Harness.facets = 6` draws each wire with flat sides, for about a tenth of the
  triangles. Use it for a model shown on a web page.
- Two-row Dupont plugs, `dupont-2x<n>`.

### Changed

- BOM: braided sleeve has its own lines, and crimps are counted per pin in use.

### Fixed

- `build_bom` failed on a harness with ties, mounts or sleeves: their maker is now
  given in the BOM's `extra` field.
- `Harness.posed()` left out the cable ties and their mounts.
- An end on a screw terminal port was listed as `solder`. It is a `ferrule`, and it is
  drawn and counted. An end on a solder pad port gets its joint and heat shrink.

## [0.7.7] - 2026-12-27

### Added

- `Harness(..., wires=True)` draws multi-wire cables wire by wire, flat side by
  side or twisted, each wire landing on its own pin of a detailed plug. Without
  it every cable keeps its look, size and bend radius. `wired(section)` gives
  the same for one section.
- Ready-made leads, always drawn wire by wire: `feetech-5264-lead`, `sg90-lead`,
  `stemma-qt`. They come with their plugs and count as one BOM line.
- What holds a harness together, as bought parts: `CableTie` and `TieMount`
  (Panduit PLT1M, ABM1M), `BraidedSleeve` (Techflex Flexo PET, sized by
  `sleeve_for`) and `HeatShrink`. `Tie` puts one on a harness.
- `Laid` gives a run a route of your own, as points on each link, in place of
  `via`. `Run.inside` passes a run through a sleeved bundle.
- `plug(kind, detail=True)` and `CablePlug(kind, detail=True)` give the detailed
  plug where there is one (Molex 5264 for `feetech-3p`).

### Changed

- `Harness.part_names()` also lists wires and sleeves, when a harness has them.

Nothing to migrate: a harness that uses none of this builds the same parts,
names, lengths and BOM lines as with 0.7.6.

## [0.7.6]

### Added

- `MicroSwitch("D2F-01")`: the Omron D2F ultra subminiature switch, 12.8 x 5.8 x 6.5 mm.

### Changed

- Cables: the body of a cable has about a fifth of the triangles. Its curve gets points by
  the bend (`spine_points`) and stays within about 0.1 mm of the route. Lengths, bend radii
  and every check are measured on the route, which is the same.

## [0.7.5]

### Added

- Cables: elbow plugs (`PlugSpec.elbow`), whose cable leaves along the port's +Y, and
  `barrel-5.5x2.1-elbow`, which goes into a `barrel-5.5x2.1` socket.

## [0.7.4]

### Added

- `RoundStandoff`: round M2, M2.5 and M3 spacers, threaded through.
- Cables: the `audio-3.5` plug for `AudioJack`, and the sections `trrs-cable` and
  `silicone-1c-awg28`.

## [0.7.3] - 2026-12-27

### Added

- `Via(..., axial=True)`: a cable that crosses a joint along its axis, twisting
  instead of taking a service loop. A flat cable is rolled into a tube there
  (`Section.rolled`).
- `register_plug()` for makers' own cable ends.
- `usb-micro-b-solder`: the bare solder type micro-USB plug.
- `FrameSlideSwitch`: C&K SS-12D1305-G miniature slide switch.

### Fixed

- `HDMIConnector("standard")`: the opening is 14 mm wide, so a type A plug goes in.

## [0.7.2] - 2026-12-27

### Added

- Cables: the JST EH family (`jst-eh-3`, the plug of DYNAMIXEL X servos), jumper wires
  (`jumper-1c` to `jumper-3c`) with their pin ends (`dupont-m-<n>`), which also go into
  2.5 mm pitch sockets, and `dc-power-cable`.
- `Section.fitted`: a cable sold with its plugs on; the plugs are drawn and give no order lines.
- `StepDownModule`: the EPLZON EP-JY-DC5 board, 63 x 27 mm, to 5 V.

## [0.7.1] - 2026-12-26

### Changed

- Connectors, diodes, ICs, modules, passives and miscellaneous components have
  more detailed bodies and leads.
- The `boards` extra takes `cadbuildr-vendor-raspberrypi`, `-sparkfun` and
  `-waveshare` 0.2 and `cadbuildr-vendor-adafruit` 0.4.

### Added

- `examples/kicad_import.py`: a KiCad board as a CADbuildr PCB.

## [0.7.0] - 2026-12-19

### Changed

- Maker boards are one vendor package per maker on Hub-PyPI:
  `cadbuildr-vendor-raspberrypi`, `-orangepi`, `-espressif`, `-arduino`,
  `-pjrc`, `-st`, `-adafruit`, `-sparkfun`, `-waveshare`, and the Pololu
  carriers in `cadbuildr-vendor-pololu[electronics]`. Import them from
  `cadbuildr.vendors.<maker>`; the `boards` extra installs them all.
  `cadbuildr.electronics.boards.<Board>` resolves to the vendor class with a
  `DeprecationWarning` until 0.8, and raises an `ImportError` naming the
  package when it is not installed.
- `BOARDS`, the enclosure showcases, stacks and demo projects list the
  boards of the installed maker packages.

### Added

- `cadbuildr.electronics.components.module_parts`: `SensorChip`, `SENSORS`,
  `Chip`, `PowerInductor`, `FeetechBusSocket`, `qwiic_pair()`, the parts
  breakout and module boards are built from.

### Deprecated

- `enclosures.FuseRack` and `enclosures.SLABatteryBox` (removed in 0.8):
  build the case from `Enclosure` around a `FuseBlock` or `SLABlock`s.

### Fixed

- A moved `Enclosure` moves its shell: the base, lid, panes and every other
  part built on `features.plane()` follow the enclosure instead of staying at
  the world origin. `plane()` takes the part as its first argument and hangs
  the sketch off that part's frame.

## [0.6.2] - 2026-12-19

### Fixed

- `FuseBlock` adds its body once (a BOM counted it twice).
- `cadbuildr.electronics.fuses` imports on its own (no circular import
  through `enclosures`).

## [0.6.1] - 2026-12-19

### Changed

- Printed-shell heat-set insert holes and bosses come from
  `cadbuildr.stdlib.standards.inserts` (the table `cadbuildr-fabrication`
  prints from): M3 hole 4.0 mm, boss = insert OD + 2 x minimum wall (7.8 mm).

## [0.6.0] - 2026-12-19

### Added

- `boards.OrangePi5Pro`: Orange Pi 5 Pro (89 x 56 mm, RK3588S) with USB-C,
  two HDMI, audio, Ethernet and two USB stacks as `port_<ref>` interfaces;
  hole pattern and connector positions estimated (documented in the module).
- `components.AudioJack`: 3.5 mm TRRS jack with an `audio-3.5` port.
- `cadbuildr.electronics.fuses`: ISO 8820-3 `BladeFuse` (mini / regular /
  maxi, colour code), `FuseBlock` (N-way block with the fuses plugged in),
  `FuseSocket` <-> `FuseBlades` interfaces and mate rule.
- `enclosures.FuseRack` and `enclosures.SLABatteryBox` configurables.
- `PrintedShell(slot="2020" | "3030" | "4040")`: T-slot mounting tabs
  (`ScrewHole` group `slot`), re-exported by `Enclosure`.
- `BoardEnclosure(mount=..., bosses=...)`; `RaspberryPi5`, `OrangePi5Pro`
  and `ESP32S3DevKitC1` in `BOARDS`.
- `Enclosure(arrange="grid", columns=n)` / `compute_fit(..., columns=n)`.

## [0.5.0] - 2026-12-13

### Added

- Bought parts with purchase data: `Purchase` and `bom_of` give a part an
  orderable BOM line (manufacturer, MPN, vendor link, unit price, mass)
  through `__bom__()`, without depending on `cadbuildr-bom`.
- Switches: `MicroSwitch` (Omron SS limit switches), `PanelSlideSwitch`.
- Cable ends and media: `DCBarrelPlug`, `DCBarrelSocket`, `USBPlug`,
  `USBCable`, `MicroSDCard`.
- Power modules: `UBEC` (5 V switching BEC), `USBCCharger` (USB-C 2S Li-ion
  charger board).
- Audio: `Speaker`, `AudioAmplifier` (MAX98357A I2S, PAM8302),
  `I2SMicrophone`.
- Lighting: `PowerLED` (1 W emitter), `AcrylicDisc`, `LEDReflector`.
- Robot boards: `BNO055Breakout` (IMU), `BusServoAdapter` (Feetech serial
  bus servos).
- `cadbuildr.electronics.batteries.WiredCellHolder`: the open 2 x 18650 tray
  with spring contacts and leads.
- `cadbuildr.electronics.fpv`: FPV drone electronics from real SKUs (FC/ESC
  stack, micro camera, VTX and antenna, ELRS receiver, LiPo pack); ids
  `electronics.fpv:<Class>`.
- `cadbuildr.electronics.pc104`: PC/104 boards and stacks, previously part of
  another CADbuildr package; PC/104 is a general board standard. `PC104Board`, `PC104Stack`, `PC104Pcb`, `StackHeader`,
  `ComponentBlock`, the `BOARD` / `HEADER` specs (PC/104 v2.4 outline and
  holes, CubeSat Kit H1/H2 stack-through headers), and the catalog building
  blocks `compose_board` / `daughter_holes`. Library ids are now
  `electronics.pc104:<Class>` (were `space:<Class>`).

### Changed

- Requires `cadbuildr-foundation>=0.4.1,<0.5.0` and
  `cadbuildr-stdlib>=0.6.1,<0.7.0`; the `bom` extra needs
  `cadbuildr-bom>=0.3.0,<0.4.0`.
- README cut to install, example and an overview; the reference sections
  moved to `docs/PCB.md`, `docs/BATTERIES.md`, `docs/CABLES.md`,
  `docs/ENCLOSURES.md` and `docs/DEVELOPING.md`.

## [0.4.0]

### Added

- `cadbuildr.electronics.harness`: wiring harnesses as real CAD. Connector
  housings (JST EH/PH/SH/ZHR, XT30, PicoBlade, Dupont, FFC, USB) with `mate` /
  `wire` anchors; `Segment`s from `End` to `End` through link-tagged `Via`s,
  with service and slack loops at joints, filleted to the bend radius and swept;
  cut list, BOM and mass; `harness_checks` HRN-001…009 (bend radius, clashes,
  joint stretch, current and thermal, envelopes, kernel-valid sweeps). The
  mesh-based checks need the `harness-checks` extra (trimesh, libigl, scipy).
- `cadbuildr.electronics.power`: a power network model (`Source`, `Rated`,
  `Rail`, `Load`, `PowerNetwork`, `AWG_AMPACITY`) and `power_budget`
  (PWR-001…006), next to the existing power connectors, fuses and BMS boards.
- `cadbuildr.electronics.modules`: generic electronics modules (`ModulePart`)
  with keep-out footprints.

`cadbuildr.electronics.cables` is unchanged.

## [0.3.2]

The `v0.3.0` tag on github.com/cadbuildr/electronics predates
`cadbuildr.electronics.cables`. 0.3.2 is the first release here that ships
it; the entries below cover both.

### Packaging

- New extra `bom` (`cadbuildr-bom`): harness crimp contacts as BOM lines.

## [0.3.0]

`cadbuildr-batteries` and `cadbuildr-enclosures` (both 0.1.0, never published
on PyPI) merge into `cadbuildr-electronics`, following the CADbuildr library taxonomy.

### Added

- Bought robot parts (the Open Duck Mini v2 purchase list), each with
  datasheet geometry, mounting holes, connector anchors and purchase data
  (MPN, US vendor link, USD list price, mass) through `__bom__`:
  `MicroSwitch` (Omron SS-10 / SS-5, pin or hinge lever), `PanelSlideSwitch`,
  `DCBarrelPlug`, `DCBarrelSocket`, `USBPlug`, `USBCable`, `MicroSDCard`,
  `UBEC`, `USBCCharger`, `Speaker`, `AudioAmplifier` (MAX98357A / PAM8302),
  `I2SMicrophone` (SPH0645), `PowerLED`, `AcrylicDisc`, `LEDReflector`,
  `BNO055Breakout` (Adafruit 2472 / 4646), `BusServoAdapter` (Waveshare),
  `batteries.WiredCellHolder` (2 x 18650 with leads).
- `Purchase` / `bom_of`: one way to write a bought part's BOM line.
- Cable-facing port kinds: `feetech-3p` (`FeetechBusSocket` on the bus servo
  adapter) and `xt30` / `xt60` / ... on `PowerConnector` (`port` anchor).
- Molicel INR18650-P30B cell [S150], 2S BMS rows (`HX-2S-JH20`,
  `2S 20A (Open Duck)`), and purchase data on `CylindricalCell`, `BMSBoard`,
  `PowerConnector("XT30")`, `RaspberryPiZero2W` and `HeatSetInsert`.

- `cadbuildr.electronics.batteries` (was `cadbuildr.batteries`): sourced cell
  catalogue (cylindrical, prismatic LFP, pouch, coin, primary, SLA), IEC 61960
  designations, `CellHolder`, `CellPack`, `NickelStrip`, `Busbar`,
  `CompressionFixture` and the pack checks.
- `cadbuildr.electronics.enclosures` (was `cadbuildr.enclosures`): `Enclosure`
  and `BoardEnclosure` with printed, sheet-metal, flat-pack, extruded and rack
  styles, glands, membrane vents, DIN / rack hardware, stacks and displays.
- Library entry points `electronics.batteries` and `electronics.enclosures`.
- `cadbuildr.electronics.kicad`: `import_kicad_pcb` turns a `.kicad_pcb`
  (KiCad 5 to 10) into a `PCB` with real STEP bodies, catalog or box
  stand-ins for missing models, inferred ports and mounting holes, and an
  `ImportReport`. `pcb_from_step` wraps a whole-board vendor STEP.
  `scripts/validate_kicad_import.py` checks an import against KiCad exports.
- `PCBBoard.cut_outline` and the `kicad` extra (zstandard, Python < 3.14).
- `cadbuildr.electronics.cables`: routed cables and wire harnesses.
  - `Harness` / `Run` route between `ConnectorPort`s through `Via` waypoints
    and `ServiceLoop`s; every corner is filleted.
  - Sections: round (AWG, conductors, OD) and flat (FFC), bulk or in stock
    lengths, with an optional sleeve.
  - `CablePlug` covers JST PH/XH/SH/GH, Dupont, Feetech 3-pin, XT30/60,
    USB, barrel and FFC, and mates `ConnectorPort` by kind.
  - Cut lengths, cables/connectors/cut-list CSVs and BOM rows.
  - Checks CBL-001..005: bend radius, reach over joint range, stock length,
    missing service loop, FFC hard-way bend.
  - `cadbuildr.motion` hooks: `link_parts`, `flexible`, `collide_part`,
    `sources`, `reach`, `posed`.
  - Library entry point `electronics.cables`; demo
    `examples/servo_bus_harness.py`.

### Changed

- Item ids of the moved items: `batteries:<Class>` is now
  `electronics.batteries:<Class>` and `enclosures:<Class>` is now
  `electronics.enclosures:<Class>` (for example
  `electronics.enclosures:BoardEnclosure`). The ids are set explicitly, so they
  are the same in an installed wheel, a source tree and a web-archive load.
  Items of `cadbuildr.electronics` itself keep their `electronics:<Class>` ids.
- `BatteryError` and `cadbuildr.electronics.enclosures.EnclosureError` now
  derive from `ElectronicsError` (still `ValueError`s); the enclosures error
  is a subclass of the board-tray `cadbuildr.electronics.EnclosureError`.
- `get_manifest("cadbuildr.electronics")` now also lists the batteries and
  enclosures items.

### Deprecated

- `import cadbuildr.batteries` / `import cadbuildr.enclosures` (and their
  sub-modules) resolve to the new modules, the same module objects, with a
  DeprecationWarning. Removed in the next release.

## [0.2.0] and earlier

Published on PyPI before this changelog was started; see the git history of
this repository.
