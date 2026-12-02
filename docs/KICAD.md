# KiCad → CADbuildr

Turn any `.kicad_pcb` into a populated foundation `PCB`, or into the Python
that builds it. No KiCad install needed; KiCad 4 to 10 files are read.

```bash
python -m cadbuildr.electronics.kicad list                      # open boards you can pull by name
python -m cadbuildr.electronics.kicad info  board.kicad_pcb -v  # what maps to library parts
python -m cadbuildr.electronics.kicad code  board.kicad_pcb -o board.py
python -m cadbuildr.electronics.kicad compare arduino-uno       # check a library board against KiCad
python scripts/render.py --kicad olimex-esp32-poe -o /tmp/poe.png
```

```python
from cadbuildr.foundation import show
from cadbuildr.electronics import PCBEnclosure
from cadbuildr.electronics.kicad import import_kicad_pcb, kicad_to_python

res = import_kicad_pcb("board.kicad_pcb")
print(res.report())                  # 56 footprints -> 29 library parts, 27 generic, 4 holes
show(res.pcb)                        # a normal PCB: ports, mount_<n>, checks, BOM
tray = PCBEnclosure(res.pcb)         # enclosure from its mounting holes and ports
open("board.py", "w").write(kicad_to_python(res))
```

## What the import does

1. Reads `Edge.Cuts` (lines, arcs, circles, rects, polygons, also inside
   footprints) and chains them into loops. The largest loop is the board
   outline, with true arcs. Other loops become cut-outs; screw-size circles
   become mounting holes.
2. Centres the board on its outline's bounding box (`res.origin` is where
   that was in KiCad). Converts to +Y up.
3. For each footprint:
   - **mounting hole** (`MountingHole_*`, or a lone screw-size NPTH) →
     `pcb.mounting_hole`, so `mount_<n>` / `mount_<n>_under` interfaces exist;
   - **library part** when a rule proposes one *and* its land pattern fits
     the KiCad pads (see below) → headers, USB-A/C/Micro-B, JST, RJ45,
     microSD, barrel jack, crystals, tactile switches, ESP32 modules, and
     every catalog package (chip R/C, SOIC, TSSOP, QFP, QFN, SOT, DIP, TO);
   - otherwise a **`KicadPart`**: the exact KiCad pads plus a stand-in body
     sized from the `*.Fab` outline. Height and colour come from the
     footprint name (`CP_Elec_6.3x7.7` becomes a 6.3 x 7.7 mm can).
     DNP parts and footprints as large as the board get pads only;
   - footprints with no pads (logos) are skipped.
4. **Holes always come from KiCad.** A mapped part keeps its 3D body and
   courtyard, but drills the KiCad pads (`with_pads`).

`pads="auto"` (default) paints every copper land up to 1200 pads, and only
through-hole lands above that. Pass `"all"`, `"holes"` or `"none"` to choose.

## Fitting: why a mapping can't move a hole

A rule only proposes a part. `fit()` lays the part's land pattern over the
KiCad pads at the four quarter turns from the footprint rotation, mirrored
for bottom-side parts. The part is accepted only if every through-hole pad
lands within 0.35 mm of a KiCad hole and at least 70% of all its pads land
on a KiCad pad (0.6 mm for SMD lands). A footprint named
`PinHeader_1x03_P2.54mm` with 2.0 mm pads stays generic.

The board transform was checked against real copper: on the Olimex and
Arduino boards, where the possible transforms disagree, track ends land on
the pads computed here (e.g. bottom side 14 vs 0 for the y-flipped
alternative).

## Adding a rule

```python
from cadbuildr.electronics.kicad import kicad_rule

@kicad_rule(r"^SW_Rotary_EC11", name="ec11")      # regex on footprint or 3D-model name
def ec11(fp, match):
    return RotaryEncoder()                          # any placeable part; None to pass
```

`first=True` puts it ahead of the built-in rules. The part still has to fit.

## Adding an open board

One entry in `OPEN_BOARDS` (`kicad/sources.py`): repo, commit, path, licence,
and optionally the library board it should match. Nothing is vendored:
`fetch_board` pulls that one file with git (depth 1, blob-less) into
`~/.cache/cadbuildr/kicad` (`$CADBUILDR_KICAD_CACHE`).

Current list: Arduino Uno / Uno SMD / Uno R4 Minima / Mega 2560 / Nano /
Leonardo / Micro (KiCad 8 re-creations, WTFPL), Olimex ESP32-POE (rev M2 and
the KiCad 5 rev L) and ESP32-EVB (Apache-2.0), Easyduino Uno / Nano / ESP32 /
ESP32-S3 / RP2040 / STM32 (CERN-OHL-P, KiCad 10).

## Generated code

`kicad_to_python` writes a standalone script: `PCB(...)` with the outline,
`mounting_hole` calls, library parts as their constructor calls wrapped in
`with_pads(...)`, and everything else as `KicadPart(...)`. It runs without
the `.kicad_pcb`. Re-importing and running the script gives the same holes
(tested to 1e-3 mm).

## Cross-checking library boards

`compare_boards(library_pcb, kicad_import)` aligns the two boards on their
mounting holes, then checks every header and connector hole of the library
board. The stylised population (MCU, caps, LEDs) is listed but not graded.

First run on the hand-modelled Arduinos:

| Board | Finding | Fix |
|---|---|---|
| `ArduinoUno` | shield headers 0.5 to 2.3 mm off the R3 grid; no ICSP; USB / jack centres 2.6 / 4.4 mm off | headers on the grid, `J-ICSP` added, USB y 11.43, jack (-29.0, -18.36) |
| `ArduinoMega` | headers up to 4.75 mm off (A8-15), 2x18 header 1.5 mm off | all on the grid, `J-ICSP` added, same left-end fix |
| `ArduinoMega` | plain rectangle | stepped right-end outline, like the Uno |
| `ArduinoNano` | header rows 15.0 mm apart instead of 15.24 (0.6") | rows at ±7.62 |

Header positions were confirmed against a second, independent source
(Alarm-Siren's `Arduino_*_Shield` footprints). Mounting holes and outlines
already matched to 0.00 mm. Still open: the Uno and Mega use a USB-A body
where the real board has USB-B; the Nano outline is 18 x 45 mm while the
KiCad layout is 17.78 x 43.18 mm; the re-creation's right-end chamfers sit
up to 1.27 mm away from the library / Alarm-Siren outline (kept as is).

## Limits

- 3D bodies come from the library or a box / cylinder; KiCad's STEP/WRL
  models are referenced (`fp.models`) but never loaded or committed.
- SMD lands are painted as round pads.
- Panelised boards with dozens of internal cut-outs are slow to compile:
  the Corne keyboard file (71 cut-outs, 344 holes) did not finish in 5
  minutes, so it is not in the registry.
- Pad rotations inside a footprint, zones, tracks and silkscreen are ignored.
