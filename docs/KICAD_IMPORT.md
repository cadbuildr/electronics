# Importing existing boards (KiCad, whole-board STEP)

`cadbuildr.electronics.kicad` turns a board someone already designed into a
`PCB` assembly you can show, check and put in a `PCBEnclosure`, without
re-placing every part by hand.

```python
from cadbuildr.electronics.kicad import import_kicad_pcb, pcb_from_step
from cadbuildr.electronics import PCBEnclosure

pcb = import_kicad_pcb("board.kicad_pcb", model_dirs=["~/kicad-packages3D"])
print(pcb.report.summary())   # bodies, missing models, inferred ports
enclosure = PCBEnclosure(pcb)
```

Without a KiCad source (vendor modules, closed boards), `pcb_from_step` wraps
the vendor's whole-board STEP on a datum board. You give it the size, the
mounting holes and the ports, so the enclosure still gets bosses and cut-outs:

```python
from cadbuildr.electronics.kicad import StepPort

pico = pcb_from_step(
    "Pico-R3.step", width=21, height=51, thickness=1.0,
    rotate=(-90, 0, 0), offset=(-10.5, -25.5, -0.5),
    mounting_holes=[(sx * 5.7, sy * 23.5, 2.1) for sx in (-1, 1) for sy in (-1, 1)],
    ports=[StepPort("USB", "usb-micro-b", 0.0, 26.8, "+y", 8.0, 2.8)],
)
```

## What is read

| From the `.kicad_pcb` | Becomes |
|---|---|
| `Edge.Cuts`: lines, arcs (v5 centre/angle and v6+ three-point), circles, rects, polygons, beziers, also from footprints | Board outline (largest loop), inner loops cut through, small circles become holes |
| `general (thickness)` / stackup | Board thickness |
| Footprint `at`, side (`F.Cu`/`B.Cu`), reference | `PCB.place(ref, x, y, rotation, side)`. Bottom parts are flipped about X like hand-placed ones |
| Pads: round and oval drills, SMD lands | Drilled holes (orthogonal slots as rectangular cut-outs), copper lands if `show_pads=True` |
| `(model ...)` path + offset/rotate/scale | `ImportStep` of the resolved STEP, moved by KiCad's transform. One `ImportStep` node per file, shared |
| `kicad-embed://` models (KiCad 9+) | Decompressed from the board file (zstd: Python 3.14+, or the `kicad` extra) |
| Footprint lib-id / value / description | Connector ports (`usb-c`, `usb-micro-b`, `usb-mini-b`, `usb-a`, `rj45`, `barrel-jack`, `micro-sd`, wire-to-board) on the nearest board edge (≤ 3 mm) |
| `MountingHole*` footprints, `H<n>`/`MH<n>` refs, bare 1.9–6.5 mm holes in a pad ring | `mount_n` / `mount_n_under` anchors, so the enclosure gets bosses |
| `dnp` / `exclude_from_bom` attributes | Body skipped, holes still drilled |

Model paths resolve as KiCad does: `${VAR}`/`$(VAR)` (`KIPRJMOD` is the board
folder), `.wrl` swapped for `.step`, then each `model_dirs` entry is searched as
`<lib>.3dshapes/<file>`, then `<file>`, then the same name anywhere below it.

When no model resolves, the part is never silently dropped:

1. **catalog stand-in**: if a `Catalog` package has the same KiCad footprint
   and every pad matches within 0.35 mm, its body is used, painted
   `STANDIN_COLOR` (yellow) so it reads as a stand-in;
2. **box stand-in**: otherwise a yellow box over the fab/courtyard outline,
   at a height guessed from the footprint family;
3. either way it is listed in `pcb.report.missing_models`.

## Validation

Each board was exported with `kicad-cli` (KiCad 10) and compared with
`scripts/validate_kicad_import.py`: holes against the drill files, placement
against the position file, every imported STEP body vertex-by-vertex against
KiCad's own GLB export, ports against the connector meshes, and the outline
against the GLB board.

| | RP2040 minimal (KiCad 7, one side) | Olimex ESP32-DevKit-LiPo D (KiCad 5, both sides), no model library | same, with KiCad library models |
|---|---|---|---|
| Footprints | 34 top | 45 top / 11 bottom | 45 / 11 |
| Holes matched | 91 / 91, worst 0.000 mm | 57 / 57, worst 0.0004 mm | 57 / 57 |
| Placement (pos file) | 34, worst 0.000 mm / 0.0° | 56, 0.000 mm / 0.0°, 0 side mismatches | same |
| STEP bodies vs KiCad GLB | 29 checked, worst 0.000 mm | 19, worst 0.000 mm | 41, worst 0.000 mm |
| Z datum vs KiCad | 0.005 mm | top 0.005 / bottom 0.085 mm | same |
| Outline | box 0.0 mm, area 2559.3 vs 2559.9 mm² | box 0.0 mm, 1297.5 vs 1297.9 mm² | same |
| USB port mouth / centre | 0.0 / 0.0 mm | 0.6 / 0.0 mm | same |
| USB height ours / KiCad | 2.60 / 2.85 mm | 2.60 / 2.71 mm | same |
| Body coverage | 29 STEP + 1 DNP skipped, 0 missing | 18 STEP + 22 catalog stand-ins, 0 bare | 40 STEP, 1 box stand-in (`LED_0603_Y.wrl` has no STEP) |
| Enclosure | 4 bosses + USB cut-out | USB cut-out (board has no mounting holes) | same |
| Import time | 0.11 s | 0.11 s | 0.15 s |

The remaining Z-datum difference is KiCad's own: its GLB board is 0.91 / 1.51 mm
thick (copper and mask excluded), ours uses the stackup thickness 1.0 / 1.6 mm.
The Olimex layout check flags `BAT1` off-board; the JST battery connector really
overhangs the edge in the design.

### Against the hand-onboarded Raspberry Pi Pico

`boards.RaspberryPiPico` was onboarded by hand: 110 lines of placement code
with simplified bodies. The official Pico has no KiCad source, only a STEP, so it
goes through `pcb_from_step`:

| | Hand-onboarded | `pcb_from_step` (official STEP) |
|---|---|---|
| Mounting holes | (±5.7, ±23.5) | (±5.7, ±23.5), identical |
| USB port position | (0, 26.8, 2.25) | (0, 26.8, 2.4) |
| Enclosure | 4 bosses + USB cut-out | 4 bosses + USB cut-out |
| Body | simplified parts | full vendor geometry (RP2040, flash, crystal, castellations, 3.73 mm max height) |
| Effort | ~110 lines, measured from the datasheet | one transform (rotate −90° about X, centre), a few minutes |

A KiCad board needs no code: only `import_kicad_pcb(path)`.

### Reproduce

```bash
docker run --rm -v $PWD:/w -w /w kicad/kicad:10.0 sh -c '
  kicad-cli pcb export pos --format csv --units mm --side both -o out/pos.csv board.kicad_pcb &&
  kicad-cli pcb export drill --format excellon --excellon-units mm --excellon-separate-th -o out/ board.kicad_pcb &&
  kicad-cli pcb export glb --subst-models -f -o out/board.glb board.kicad_pcb'
python scripts/validate_kicad_import.py board.kicad_pcb --kicad-out out --model-dir ~/kicad-packages3D --json report.json
```

Boards: [RP2040 minimal](https://datasheets.raspberrypi.com/rp2040/RPi-RP2040-PCB-KiCad.zip),
[Olimex ESP32-DevKit-LiPo](https://github.com/OLIMEX/ESP32-DevKit-LiPo),
[Pico R3 STEP](https://datasheets.raspberrypi.com/pico/Pico-R3-step.zip).

## Limitations

- Connector heights for the enclosure cut-out are estimated per connector kind
  (within 0.25 mm on the boards above). The STEP body itself is exact.
- Slanted oval drills are drilled round, with a warning. Orthogonal slots are
  rectangles, without rounded ends.
- Non-uniform model scale is averaged (Foundation's `Scale` is uniform).
- DNP parts get no body, but their holes are still drilled.
- Copper, silkscreen and traces are not imported; this is a mechanical model.
