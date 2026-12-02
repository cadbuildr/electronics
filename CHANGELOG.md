# Changelog

All notable changes to this project are documented in this file.

## Unreleased

- KiCad import (`cadbuildr.electronics.kicad`): any `.kicad_pcb` (KiCad 4 to
  10) becomes a populated `PCB` with a true-arc outline, cut-outs, mounting
  holes as `mount_<n>` interfaces, library parts where their land pattern
  fits the KiCad pads, and `KicadPart` bodies elsewhere. Holes always come
  from KiCad. `kicad_to_python` writes the board as a standalone foundation
  script. CLI: `python -m cadbuildr.electronics.kicad list|info|code|compare`.
- `kicad_rule` to map your own footprints; `OPEN_BOARDS` registry of 16
  pinned open-hardware boards (Arduino re-creations, Olimex, Easyduino), fetched on demand, never vendored.
- `compare_boards`: checks a library board's mounting holes and header /
  connector holes against a KiCad layout.
- Fixed from that check: `ArduinoUno` and `ArduinoMega` shield headers now
  sit on the R3 0.1" grid (were 0.5 to 4.75 mm off), both gain `J-ICSP`,
  USB and barrel jack moved to their real centre lines (y 11.43 / -18.36);
  `ArduinoNano` header rows 15.24 mm apart (were 15.0); `ArduinoMega` gets
  its stepped right-end outline.
- `PCBBoard.add_cutout(outline)` for internal slots and windows.
- `scripts/render.py --kicad <file|name>`; the renderer strips `LibraryRef`
  metadata before compiling, as the viewer does.

## 0.2.0 - 2026-11-28

Sync of the Nov-27 refactor from the CADbuildr monorepo.

- Requires `cadbuildr-foundation>=0.3.0,<0.4.0` (checks, `owner_of`, joints and
  interfaces) and `cadbuildr-stdlib>=0.5.0,<0.6.0`.
- Placement is anchor + joint based: `PCB.place` adds a `place_<ref>` board
  anchor, a footprint `PartModifier` and a `RigidJoint` to the part's `seat`;
  bottom-side parts mirror their land pattern.
- Every public part / board / module is a typed `@part` / `@assembly` with
  presets; `cadbuildr.libraries` entry point and manifest.
- Interfaces: board `ScrewHole` mounts (`mount_<n>`, `mount_<n>_under`),
  `PlaneFace` faces, `ConnectorPort` ports (`port_<ref>`), `HeaderPins` /
  `HeaderSocket`, standoff `NutSeat` / `ScrewHead`.
- New components: `FemaleHeader`, `USBTypeC`, `HDMIConnector`, `MicroSDSocket`,
  `JSTConnector`, `SlideSwitch`, `Buzzer`, 12x12 `TactileButton`, displays.
- New package families: SOT, QFN/DFN (`nolead`), TO-92 / TO-220, plus more
  catalog rows.
- New boards: `ArduinoMega`, `RaspberryPiZero`, `Feather`, `OledModule`,
  `CharacterLCD`; `PCBEnclosure` tray and `BoardInEnclosure`; `MacroKeypad`.
- Named errors (`ElectronicsError` family).
- `SKILL.md` for agents.

Boards and vendor catalogues (outline, holes and connector positions from
the vendors' mechanical drawings, cited per module):

- Raspberry Pi 5, Zero 2 W, Pico / Pico W (castellated pins), Compute
  Module 4 on the CM4 IO board (DF40 stack).
- ESP32-S3-DevKitC-1, Arduino Nano ESP32, STM32 Nucleo-64, Teensy 4.1.
- Pololu: A4988 / DRV8825 stepper carriers, TB6612FNG / DRV8833 motor
  drivers, S7V8F5 / D24V25F5 / D24V50F5 regulators, micro metal gearmotor,
  bracket, wheels 32x7 .. 90x10, 3/8" and 1/2" ball casters,
  `GearmotorWheel`.
- Adafruit / SparkFun: FeatherWing (OLED 128x32, TFT 2.4"), STEMMA QT and
  Qwiic sensor breakouts; Feather with arc corners.
- 2.8" ILI9341 TFT module; display panels export their real active area.
- Connectors: JST PH / XH / SH / GH top and side entry with hollow
  housings; USB-C top / mid mount (Type-C spec shell, board slot); dual
  stacked USB-A; barrel jack 5.5 x 2.1 / 2.5 with open bore; WR-PHD header
  and socket geometry; FPC, Hirose DF40, RF modules, SMD trimmer.
- Board outlines with true arcs (`rounded_rect`, `CompactPolygon`),
  `PCB(corner_radius=...)`, castellations, footprint board slots.
- `PCB.__checks__`: off-board parts, collisions, mid-mount board thickness.
- CI workflow (`.github/workflows/python.yml`).

## 0.1.1 - 2026-07-16

- Pin `cadbuildr-stdlib>=0.1.0,<0.2.0`.

## 0.1.0 - 2026-06-26

- Initial public release of `cadbuildr.electronics`.
- 3D PCB component library (resistors, capacitors, LEDs, pin headers, USB /
  Ethernet connectors, DIP / SOIC / QFP ICs, crystals, buttons) with a
  footprint-driven `PCB` assembly that drills the board and seats parts in one
  call.
- Reference boards built from the library: Arduino Uno (genuine R3 edge-cut
  outline), Arduino Nano, Raspberry Pi, Raspberry Pi Pico, ESP32 DevKitC —
  reviewed against real layouts and verified collision-free
  (`scripts/check_collisions.py`).
- Components live in a `components` sub-assembly so the viewer can show a bare,
  drilled board and reveal the population via the assembly tree.
- `github-io/` interactive demo (Pyodide + `@cadbuildr/sdk-react`) with a
  GitHub Pages deploy workflow.
