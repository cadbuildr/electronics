# Enclosures

`cadbuildr.electronics.enclosures`: cases generated around their contents.

## Enclosures (`cadbuildr.electronics.enclosures`)

Enclosures generated around what goes inside. `Enclosure(contents=[...],
style=...)` reads each content item's bounding box, seat, mounting holes and
connector / panel openings, and builds a case in a manufacturing style:

| Style | Parts | Closes with |
|---|---|---|
| `PrintedShell` (`"printed"`) | tray with bosses, lid with locating lip | 4 corner screws into pillars, or snap bumps |
| `SheetMetalShell` (`"sheet_metal"`) | U base (floor + side walls + end flanges), U lid | screws through the lid ends into the flanges |
| `FlatPackBox` (`"flatpack"`) | six laser-cut plates with tabs and slots | press-fit / glue |
| `ExtrudedBox` (`"extruded"`) | aluminium tube with card guides, two end panels | 4 screws per end panel |
| `RackShell` (`"rack"`) | 19" / 10" rack tray + EIA-310 front panel + cover, fewest units | rack screws |

Bosses / spacers go under every `ScrewHole` of group `mount_under`, cutouts on
the wall each `ConnectorPort` faces, windows over every `PanelFeature` (LEDs,
buttons, displays) — and each one is **loop-checked** with `assembly.connect`,
so a moved connector or hole fails loudly (`LoopMismatch`) instead of
leaving a misaligned cutout.

```python
from cadbuildr.foundation import show
from cadbuildr.electronics.boards import ESP32DevKit
from cadbuildr.electronics.enclosures import Enclosure, PrintedShell, BatteryHolder

case = Enclosure(
    contents=[ESP32DevKit(), BatteryHolder(cell="AA", count=2)],
    style=PrintedShell(vents="hex", closure="screws"),
    glands=[("+x", "M12")],
)
assert [i for i in case.check() if i["severity"] != "info"] == []
show(case)
```

The library configurable `BoardEnclosure(board=..., style=...)` does the same
for one ready board, with every option as a widget: change `board` and the
case re-fits.

Hardware parts with interfaces: `CableGland` (Lapp SKINTOP ST-M clamp ranges,
ISO 261 / DIN 40430 threads, hex flange with O-ring groove, dome nut;
`GlandSeat` <-> `GlandHole`; `gland_for(cable_od)`), `MembraneVent` (Gore
PolyVent M12; `VentSeat` <-> `VentHole`),
`PanelMountPart` (rocker / toggle switch, panel USB-C, IEC C14 inlet, DC jack,
pot; real cut-out shapes), `Spacer`, `HeatSetInsert`, `ButtonCap`,
`BatteryHolder`, `DisplayModule` + `WindowPane`, `SensorBreakout`, `DinRail`
(EN 60715), `DinHousing` (EN 43880 modular), `RackPanel` (EIA-310).

Battery packs: `CellPack(cell, series, parallel)` (cells upright in printed
holder brackets, nickel strips, 5 mm balancer board) is a content item, so
`Enclosure(contents=[CellPack("26650", 4, 4)], style=PrintedShell(gasket=1.5,
wall=4.0), glands=[...], membrane_vents=[("-x", "M12")], ip="IP67")` is a
sealed pack case. The rim groove is the stdlib face gland for a stocked ISO
3601 cord; `ip=` refuses vent openings for IP6X / IPX7 and requires the gasket
and a membrane vent; a snap lid over a gasket is a `check()` warning because
the hooks are not checked against the cord load.
`CellTray` (pockets with diametral clearance), `PouchCell` (IEC 61960-3) and
`CellTestFixture` (two-plate compression fixture with a thermocouple groove)
complete the set; runnable files in [`examples/enclosures/`](../examples/enclosures/).

Contents can be stacks: `Stack(base, layer, gap=11)` / `PiHatStack()` put
HATs on spacers and re-export every layer's ports. `case.bom()` lists the
shell parts (with process) and hardware. `WeatherStation` is the end-to-end
showcase.

```bash
python -m cadbuildr.foundation.library manifest cadbuildr.electronics.enclosures
echo '{"item": "electronics.enclosures:BoardEnclosure", "inputs": {"board": "RaspberryPi"}}' | python -m cadbuildr.foundation.library eval
```
