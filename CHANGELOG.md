# Changelog

All notable changes to this project are documented in this file.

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
