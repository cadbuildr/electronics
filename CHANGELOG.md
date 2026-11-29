# Changelog

All notable changes to this project are documented in this file.

## 0.3.0 - 2026-11-29

Pololu wave 2, from Pololu's dimension drawings and drill files (cited per
module; estimates listed under `Estimated:` in the docstrings).

- Motor drivers and controllers (`boards.pololu_drivers`):
  `SingleMotorDriver` (DRV8874 / DRV8876 / DRV8876 QFN / MAX14870),
  `TB67H420FTGCarrier`, `TicStepperController` (T825 / T500 / 36v4), `JrkG2`
  (21v3 / 18v19 / 24v13 / 18v27 / 24v21): outlines, header rows, #2 holes,
  power pads, `port_J-USB`, optional terminal blocks (`port_J-PWR` /
  `port_J-MOT`).
- Sensors (`boards.pololu_sensors`): `QTRSensorArray` (QTR-8A / 8RC,
  QTR-MD-08A / 08RC; one `reflectance` port per sensor), `ToFSensorCarrier`
  (VL53L0X / VL53L1X), `IMUCarrier` (LSM6DS33, MinIMU-9 v5, AltIMU-10 v5),
  `MicroGearmotorEncoder` (#3081 / #4760) and `EncoderMagnetDisc`.
- Power: `VoltageRegulator` gains S9V11F5, D24V10F5, D36V28F5 and U3V40F5;
  `PowerSwitch` (Mini LV / SV, Big MP / HP pushbutton switches).
- Drive (`drive_metal`): `Gearmotor25D` / `Gearmotor37D` with the gearbox
  length per ratio and encoder versions, `MetalGearmotorBracket` (25D / 37D
  L-brackets), `UniversalMountingHub` (4 / 5 / 6 mm, M3 / #4-40),
  `ScooterWheelAdapter` (4 / 6 mm), `MiniPlasticGearmotor`,
  `MetalGearmotorWheel` and `MicroGearmotorWithEncoder`, all by joints.
  `PololuWheel` 60–90 mm wheels get their hub-hole pattern and a `hub_mount`
  anchor (hub diameter now 6.6 mm per the drawing); `MicroMetalGearmotor`
  gets `rear` and, with the back shaft, `back_shaft_end` anchors.
- Robots (`robots`): `RomiChassis` (base plate with its six-AA holder, mini
  plastic gearmotors, 70 x 8 wheels, 1" caster), `ThreePiPlusEnvelope`.
- `BoardInEnclosure` accepts `TicStepperController` and `JrkG2`.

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
