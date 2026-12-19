# Agent Guide for `cadbuildr-electronics`

Electronics as code for CADbuildr: PCB components and a footprint-driven board framework, reference dev boards; battery cells, holders, busbars and packs (cadbuildr.electronics.batteries); enclosures generated around their contents (cadbuildr.electronics.enclosures); routed cables and wire harnesses (cadbuildr.electronics.cables); PC/104 boards and stacks (cadbuildr.electronics.pc104)

## Working in This Library

- Read [`SKILL.md`](SKILL.md) first for domain conventions, coordinate frames, mating interfaces, and usage recipes.
- **Package modules**: `cadbuildr/batteries/`, `cadbuildr/electronics/`, `cadbuildr/enclosures/`.
- **Shared interfaces & reuse**: Expose vendor-neutral base classes, anchor coordinate frames (`+Z` outward face normal), and typed `Interface` / `@mate_rule` contracts so `vendor-*` catalogs and downstream CAD projects can subclass or mate parts without duplicating geometry. Reuse fasteners, bearings, bolt circles, and catalog primitives from `cadbuildr-stdlib`.
- **Part registration**: Register public parts with `@part(...)` so the CADbuildr Hub catalog indexes categories, parameters, and examples.
- **Documentation & hygiene**: Describe what the library provides and how to use it in the present tense. Never write changelog/migration history (`"used to be"`, `"formerly"`) or internal platform tooling references into descriptions, READMEs, skills, or docstrings.
- **Verification**: Run `uv run pytest` (or `python -m unittest`) and verify example `show()` views build cleanly without geometric interference before pushing or tagging a release.
