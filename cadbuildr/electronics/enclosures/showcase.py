"""Showcase: an outdoor weather-station node, generated end to end.

ESP32 DevKitC + an environmental sensor breakout + a battery holder, in a
printed case with louvred side vents (airflow over the sensor), wall-mount
ears, an M12 gland for the solar / power cable, a power switch and a label —
all derived from the contents; ``check()`` proves every boss, cutout,
window, gland and switch lines up.
"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation import Part, make_anchor
from cadbuildr.foundation.interfaces import PlaneFace, ScrewHole
from cadbuildr.foundation.library import OneOf
from cadbuildr.electronics._library import (
    assembly,
    part,
)  # ids electronics.enclosures:<Class>

from .enclosure import Enclosure
from .errors import EnclosureError
from .features import box, cylinders
from .hardware import CELLS, BatteryHolder
from .styles.printed import PrintedShell

# breakout: pcb (w, h), sensor can (w, h, height), mounting hole (x, y, size).
# Sensor packages: BME280 2.5 x 2.5 x 0.93 (Bosch datasheet), SHT31 2.5 x 2.5
# x 0.9 (Sensirion). Estimated: breakout PCB sizes and hole positions.
SENSORS: dict = {
    "BME280": dict(pcb=(13.0, 10.5), can=(2.5, 2.5, 0.93), hole=(0.0, 3.0, "M2")),
    "SHT31": dict(pcb=(18.0, 13.0), can=(2.5, 2.5, 0.9), hole=(0.0, 4.0, "M2")),
    "BME680": dict(pcb=(18.0, 15.0), can=(3.0, 3.0, 0.93), hole=(-6.0, 4.5, "M2")),
}


@part(
    category="Sensors",
    name="Sensor breakout",
    standard="I2C environmental sensor module",
)
class SensorBreakout(Part):
    """A small sensor breakout (PCB, sensor, 4-pin header) with one mounting hole.

    Example::

        from cadbuildr.electronics.enclosures import SensorBreakout

        SensorBreakout(model="BME280")

    Interfaces (default inputs, mm): ``bottom`` PlaneFace at (0, 0, 0), facing
    -Z; ``mount_1`` ScrewHole at (0, 3, 1.6), facing +Z; ``mount_1_under``
    ScrewHole at (0, 3, 0), facing -Z.

    Args:
        model: sensor module.
    """

    MODELS: ClassVar[dict] = SENSORS

    def __init__(self, model: OneOf[SENSORS] = "BME280"):
        if model not in self.MODELS:
            raise EnclosureError(f"Unknown sensor {model!r}; pick {list(self.MODELS)}")
        d = self.MODELS[model]
        w, h = d["pcb"]
        cw, ch, cz = d["can"]
        hx, hy, size = d["hole"]
        self.model = model
        box(self, (-w / 2, -h / 2, 0.0), (w / 2, h / 2, 1.6))
        cylinders(self, [(hx, hy)], 1.1, -0.01, 1.61, cut=True)
        box(self, (-cw / 2, -h / 2 + 1.0, 1.59), (cw / 2, -h / 2 + 1.0 + ch, 1.6 + cz))
        box(self, (-5.1, -h / 2 - 0.2, 1.59), (5.1, -h / 2 + 2.3, 1.6 + 8.5))  # header
        self.paint("#5b2a86")
        self.add_interface(
            PlaneFace(name="bottom"),
            self.add_anchor(make_anchor("bottom", z_down=True)),
        )
        self.add_interface(
            ScrewHole(size=size, depth=1.6),
            self.add_anchor(make_anchor("mount_1", (hx, hy, 1.6))),
            group="mount",
        )
        self.add_interface(
            ScrewHole(size=size, depth=1.6),
            self.add_anchor(make_anchor("mount_1_under", (hx, hy, 0.0), z_down=True)),
            group="mount_under",
        )

    def bom_line(self) -> dict:
        return {"item": f"{self.model} sensor breakout", "category": "Electronics"}


def _boards():
    from cadbuildr.electronics.boards._moved import installed

    return installed(("ESP32DevKit", "RaspberryPiPico", "ArduinoNano"))


STATION_BOARDS = _boards()


@assembly(
    category="Showcases",
    name="Weather station node",
    standard="ESP32 + sensor + battery in a printed outdoor case",
    configurations={
        "ESP32 + BME280 + 18650": dict(),
        "Pico + SHT31 + 2xAA": dict(
            board="RaspberryPiPico", sensor="SHT31", cell="AA", cells=2
        ),
    },
)
class WeatherStation(Enclosure):
    """An outdoor weather-station node in a generated printed case.

    Example::

        from cadbuildr.electronics.enclosures import WeatherStation

        WeatherStation()

    Interfaces (default inputs, mm): ``ear_pos`` ScrewHole at (76.12, 0, 3),
    facing +Z; ``ear_neg`` ScrewHole at (-76.12, 0, 3), facing +Z; ``rim``
    PlaneFace at (0, 0, 32.4), facing +Z.

    Args:
        board: the controller board.
        sensor: environmental sensor breakout.
        cell: battery cell type.
        cells: number of cells.
        vents: side-vent pattern over the sensor.
        label: any text on the lid, for example ``"WX-1"``.
    """

    BOARDS: ClassVar[dict] = STATION_BOARDS

    def __init__(
        self,
        board: OneOf[STATION_BOARDS] = "ESP32DevKit",
        sensor: OneOf[SENSORS] = "BME280",
        cell: OneOf[CELLS] = "18650",
        cells: OneOf[[1, 2, 3, 4]] = 1,
        vents: OneOf[["slots", "hex", "round"]] = "slots",
        label: str = "WX-1",
    ):
        if board not in self.BOARDS:
            raise EnclosureError(f"Unknown board {board!r}; pick {list(self.BOARDS)}")
        contents = [
            self.BOARDS[board](),
            SensorBreakout(model=sensor),
            BatteryHolder(cell=cell, count=int(cells)),
        ]
        super().__init__(
            contents=contents,
            style=PrintedShell(
                vents="none", side_vents=False, ears=True, label=label, bosses="insert"
            ),
            headroom=6,
            glands=[("+x", "M12")],
            panel_parts=[("-x", "toggle-mts")],
            name="weather_station",
        )
        self._side_louvres(vents)

    def _side_louvres(self, pattern: str) -> None:
        """Louvred vents in the ±Y walls along the sensor (the case's airflow path)."""
        from .features import vent_cut
        from .styles.base import local_box
        from .styles.printed import wall_frame

        fit, t = self.fit, float(self.style.wall)
        sensor = next(
            p for p in fit.placed if isinstance(p.info.component, SensorBreakout)
        )
        lo, hi = sensor.lo_hi
        for wall in ("+y", "-y"):
            band = (fit.floor + 2.0, fit.ceiling - 2.0)
            c, n, u, v, _ = wall_frame(wall, fit, t, band)
            c = c.copy()
            c[0] = (lo[0] + hi[0]) / 2.0
            keep = [local_box(o, c, u, v, 1.0) for o in fit.on(wall)]
            vent_cut(
                self.base,
                c,
                n,
                u,
                (hi[0] - lo[0]) + 12.0,
                band[1] - band[0],
                t,
                pattern=pattern,
                size=2.0,
                keepouts=keep,
            )


__all__ = ["SENSORS", "STATION_BOARDS", "SensorBreakout", "WeatherStation"]
