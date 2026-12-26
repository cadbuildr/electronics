# Agent Guide for `cadbuildr-electronics`

Electronics as code for CADbuildr: PCB components and a footprint-driven board framework, reference dev boards; battery cells, holders, busbars and packs (cadbuildr.electronics.batteries); enclosures generated around their contents (cadbuildr.electronics.enclosures); routed cables and wire harnesses (cadbuildr.electronics.cables); PC/104 boards and stacks (cadbuildr.electronics.pc104)

## Working in This Library

- Read [`SKILL.md`](SKILL.md) first for domain conventions, coordinate frames, mating interfaces, and usage recipes.
- **Package modules**: `cadbuildr/batteries/`, `cadbuildr/electronics/`, `cadbuildr/enclosures/`.
- **Shared interfaces & reuse**: Expose vendor-neutral base classes, anchor coordinate frames (`+Z` outward face normal), and typed `Interface` / `@mate_rule` contracts so `vendor-*` catalogs and downstream CAD projects can subclass or mate parts without duplicating geometry. Reuse fasteners, bearings, bolt circles, and catalog primitives from `cadbuildr-stdlib`.
- **Part registration**: Register public parts with `@part(...)` so the CADbuildr Hub catalog indexes categories, parameters, and examples.
- **Documentation & hygiene**: Describe what the library provides and how to use it in the present tense. Never write changelog, migration, or genealogy notes or internal platform tooling references into descriptions, READMEs, skills, or docstrings.
- **Verification**: Run `uv run pytest` (or `python -m unittest`) and verify example `show()` views build cleanly without geometric interference before pushing or tagging a release.

## Package rules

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
- `cables`: a plug kind is the same string as the `ConnectorPort.kind` it mates (one vocabulary);
  route through waypoints, never hand-place cable geometry; every check is a named `CBL-*`
  finding, and harness errors are `CableError` subclasses.
- Sub-library items use `cadbuildr.electronics._library.part` / `assembly` (explicit
  `electronics.<sub>:<Class>` ids), never the foundation decorators directly.
