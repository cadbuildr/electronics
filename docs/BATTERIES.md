# Batteries

`cadbuildr.electronics.batteries`: cells, holders, packs and pack checks.

## Batteries (`cadbuildr.electronics.batteries`)

Battery cells and pack internals. Every
number comes from the published sources and carries its source key; a
figure the map marks `unknown` raises `UnknownValueError` and names the input
that takes your datasheet value. Nothing is invented.

- **Cells** (`cells.py`): `CylindricalCell` (10440 to 4695, per-SKU datasheet
  max envelope and mass, flat / button / protected top for 18650),
  `PrismaticCell` (EVE LF280K / LF304 / MB31 / LF105, CATL CB310: envelope,
  pole centre distance, M6 female thread, compression and swelling forces),
  `PouchCell` (TTWWLL small cells, A123 and Kokam, +10 % end-of-life
  swelling), `CoinCell` (CR2032 / 2025 / 2016, LR44), `PrimaryCell` (AA, AAA,
  C, D, 9 V with IEC 60086 names), `SLABlock` (Yuasa NP7-12, CSB GP1272,
  Yuasa NP12-12, F1 / F2 tabs).
- **Designations** (`designation.py`): `parse("ICR19/66")`,
  `parse("ICP9/35/48")`, `parse("18650")`, `parse("503450")`. IEC figures
  are max envelopes; trade codes are nominal.
- **Pack internals** (`pack.py`, `interconnect.py`): `CellHolder` (square or
  honeycomb grid; `snug` +0.3 / `free` +1.0 printed or `commercial` -0.15
  fit; `gap=` >= 2 mm propagation, `mica=`), `CellPack` (`gap`, `mica`, 2 mm vent `plenum`, table-B strip check with
  `group_current`), `NickelStrip` + `strip_grade()` / `strip_layers()`
  (table B), `Busbar` (copper ampacity rows, slotted M6 clearance holes),
  `CompressionFixture` (LFP stack sized for the EOL swelling force, rod
  stress from the stdlib stress area).
- **Checks** (`checks.py`): `pack.check()` returns issues in the
  `assembly.check()` shape: Wh vs 100 Wh / 20 Wh per cell (IATA [S139]),
  strip current (table B) and `Busbar.check()` (ampacity), creepage >= 1.25 mm
  between opposite-polarity strips (IEC 60664-1 [S137]), cell gap >= 2 mm
  [S145], >= 2 mm free above the caps [S147], and inside an `Enclosure` its
  lead glands against the measured cable OD. The BMS board sits on a 1 mm
  insulating pad (`bms_pad`).
- **Back-compat**: `CELLS`, `POUCH_CELLS`, `CellPack` and the holder / BMS
  constants live here; `cadbuildr.electronics.enclosures` re-exports them.

```python
from cadbuildr.foundation import show
from cadbuildr.electronics.batteries import CylindricalCell, PrismaticCell, parse

cell = CylindricalCell(cell="21700")      # Molicel P45B, 21.55 x 70.15 max
lfp = PrismaticCell(model="EVE LF280K")   # poles 123.0 c-c, M6 female 6 deep
print(parse("ICR19/66"))
show(cell)
```

Runnable files in [`examples/batteries/`](../examples/batteries/).
