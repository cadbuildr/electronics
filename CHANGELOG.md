# Changelog

All notable changes to `cadbuildr-electronics` are listed here. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions
follow [Semantic Versioning](https://semver.org/).

## [0.3.0] - 2026-12-09

`cadbuildr-batteries` and `cadbuildr-enclosures` (both 0.1.0, never published
on PyPI) merge into `cadbuildr-electronics`, following the CADbuildr library taxonomy.

### Added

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
