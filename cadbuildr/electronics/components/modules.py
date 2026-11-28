"""On-board sub-components the ready boards are built from: shielded RF
modules, FPC (flat flex) connectors, fine-pitch board-to-board connectors
and SMD trimmers.
"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation.library import Num, OneOf, part

from .._solids import add_box, add_box_y
from ..constants import COLORS
from ..errors import FootprintError
from ..footprint import ElectronicComponent, Footprint, Pad

MODULE_PCB = "#1f5f3a"

# model -> module PCB (w, l, t), shield can (w, l, h, y offset of its centre
# from the module centre), antenna strip length at the +Y end, pads per side.
RF_MODULES: dict[str, dict] = {
    # Espressif ESP32-S3-WROOM-1 datasheet, "Physical dimensions":
    # https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf
    "ESP32-S3-WROOM-1": dict(w=18.0, l=25.5, t=0.8, can=(15.8, 17.6, 2.3), ant=6.3,
                             pads=(14, 12, 14), pitch=1.27),
    # Espressif ESP32-WROOM-32E datasheet, same 18 x 25.5 x 3.1 mm outline:
    # https://www.espressif.com/sites/default/files/documentation/esp32-wroom-32e_esp32-wroom-32ue_datasheet_en.pdf
    "ESP32-WROOM-32E": dict(w=18.0, l=25.5, t=0.8, can=(15.8, 17.6, 2.3), ant=6.3,
                            pads=(14, 10, 14), pitch=1.27),
    # u-blox NORA-W10 data sheet (UBX-21036702), 10.4 x 14.3 x 1.8 mm:
    # https://www.u-blox.com/en/docs/UBX-21036702
    "NORA-W106": dict(w=10.4, l=14.3, t=0.6, can=(9.6, 9.8, 1.2), ant=3.8,
                      pads=(0, 0, 0), pitch=0.8),
}


@part(
    category="Modules/RF",
    name="RF module (shielded)",
    standard="ESP32-S3-WROOM-1 / ESP32-WROOM-32E / u-blox NORA-W106",
)
class RFModule(ElectronicComponent):
    """A shielded Wi-Fi / BLE module soldered flat on its carrier: module PCB,
    metal shield can, PCB antenna area at the +Y end, castellated SMD lands
    along the left, bottom and right edges.

    Outline per the module datasheets (URLs in ``RF_MODULES``): 18 x 25.5 x
    3.1 mm for the WROOM modules, 10.4 x 14.3 x 1.8 mm for NORA-W106.

    Estimated: can size and offset, antenna strip length, NORA-W106 land
    grid (an LGA, modelled by a single courtyard without lands).

    The ``antenna`` anchor (+Z up, over the antenna area) marks the keep-out
    an enclosure should keep free of metal.

    Args:
        model: the module.
    """

    MODELS: ClassVar[dict] = RF_MODULES

    def __init__(self, model: OneOf[RF_MODULES] = "ESP32-S3-WROOM-1"):
        super().__init__()
        if model not in self.MODELS:
            raise FootprintError(f"Unknown RF module {model!r}; pick {list(self.MODELS)}")
        m = self.MODELS[model]
        self.model = model
        w, l, t = m["w"], m["l"], m["t"]
        cw, cl, ch = m["can"]
        self._w, self._l = w, l
        # can sits at the -Y end, the antenna strip at +Y
        can_cy = -l / 2.0 + 0.6 + cl / 2.0
        add_box(self, cw, cl, ch, cy=can_cy, z0=t)
        self.paint(COLORS.metal_shell)
        add_box(self, w, l, t, z0=0.0)
        self.paint(MODULE_PCB)
        self.height = t + ch
        left, bottom, right = m["pads"]
        p = m["pitch"]
        pads: list[Pad] = []
        n = 1
        y_top = l / 2.0 - m["ant"] - 0.9
        for i in range(left):
            pads.append(Pad(-w / 2.0 + 0.45, y_top - i * p, pad_diameter=0.9, name=str(n)))
            n += 1
        for i in range(bottom):
            pads.append(Pad((-(bottom - 1) / 2.0 + i) * p, -l / 2.0 + 0.45, pad_diameter=0.9,
                            name=str(n)))
            n += 1
        for i in range(right):
            pads.append(Pad(w / 2.0 - 0.45, y_top - (right - 1 - i) * p, pad_diameter=0.9,
                            name=str(n)))
            n += 1
        self._pads = pads
        from cadbuildr.foundation import make_anchor

        self.add_anchor(
            make_anchor("antenna", (0.0, l / 2.0 - m["ant"] / 2.0, t))
        )
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name=f"RF_{self.model}", pads=self._pads, courtyard=(self._w + 0.5, self._l + 0.5)
        )


@part(
    category="Connectors/FPC",
    name="FPC connector",
    standard="0.5 / 1.0 mm pitch flip-lock FPC (MIPI CSI / DSI, PCIe FPC)",
    configurations={
        "22-pin 0.5 mm (Pi 5 / Zero camera)": dict(positions=22, pitch=0.5),
        "15-pin 1.0 mm (Pi 4 camera)": dict(positions=15, pitch=1.0),
        "16-pin 0.5 mm (Pi 5 PCIe)": dict(positions=16, pitch=0.5),
    },
)
class FPCConnector(ElectronicComponent):
    """Flip-lock FPC / FFC connector, cable entering from local -Y
    (``port``: kind ``fpc-<n>``).

    Estimated: body width ``(n - 1) * pitch + 4.6`` mm, 4.2 mm deep, 1.6 mm
    tall (typical of 0.5 mm pitch back-flip parts such as Hirose
    FH12 / Molex 503480), the cable slot 0.3 mm tall.

    Args:
        positions: contact count.
        pitch: contact pitch.
    """

    def __init__(
        self,
        positions: Num(min=4, max=60, step=1, unit=None, integer=True) = 22,
        pitch: OneOf[[0.5, 1.0]] = 0.5,
    ):
        super().__init__()
        n = int(positions)
        if n < 4:
            raise FootprintError(f"FPC connectors start at 4 contacts, got {n}")
        self.positions, self.pitch = n, pitch
        w, d, h = (n - 1) * pitch + 4.6, 4.2, 1.6
        self._w, self._d = w, d
        add_box(self, w, d, h, z0=0.0)
        # cable slot in the -Y face (the housing is open there)
        add_box_y(self, (n - 1) * pitch + 1.2, 0.3, -d / 2.0 - 0.01, d / 2.0 - 1.0,
                  cz=0.8, cut=True)
        self.paint(COLORS.plastic_black)
        xs = [(-(n - 1) / 2.0 + i) * pitch for i in range(n)]
        self._pads = [Pad(x, d / 2.0 + 0.4, pad_diameter=min(0.3, pitch * 0.6), name=str(i + 1))
                      for i, x in enumerate(xs)]
        self._pads += [Pad(sx * (w / 2.0 - 0.6), -0.8, pad_diameter=1.2, name=f"MP{k}")
                       for k, sx in enumerate((-1, 1), 1)]
        self.add_port(f"fpc-{n}", w - 2.0, 1.0, (0.0, -d / 2.0, 0.8), (0.0, -1.0, 0.0))
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name=f"FPC_{self.positions}P_{self.pitch:g}",
                         pads=self._pads, courtyard=(self._w + 0.4, self._d + 1.4))


@part(
    category="Connectors/Board-to-board",
    name="Board-to-board connector (Hirose DF40)",
    standard="Hirose DF40 0.4 mm pitch, 1.5 mm mated height",
    configurations={
        "100-pin receptacle (CM4 carrier)": dict(positions=100, gender="receptacle"),
        "100-pin header (CM4 module)": dict(positions=100, gender="header"),
    },
)
class BoardToBoardConnector(ElectronicComponent):
    """Hirose DF40 fine-pitch mezzanine connector (two rows, 0.4 mm pitch):
    ``receptacle`` on the carrier (DF40C-xxDS-0.4V), ``header`` on the
    module (DF40C-xxDP-0.4V). A pair mates at 1.5 mm (Hirose DF40 catalogue,
    https://www.hirose.com/product/document?clcode=CL0684-4026-0-51&productname=DF40C-100DS-0.4V(51)&series=DF40&documenttype=2DDrawing&lang=en&documentid=0000992445);
    the receptacle is 0.9 mm and the header 0.6 mm of it (Estimated split).

    Estimated: body length ``positions / 2 * 0.4 + 2.6`` mm, width 3.3 mm
    (receptacle) / 2.4 mm (header).

    Args:
        positions: contact count (even).
        gender: ``receptacle`` (carrier side) or ``header`` (module side).
    """

    GENDERS: ClassVar[dict] = {"receptacle": (3.3, 0.9), "header": (2.4, 0.6)}

    def __init__(
        self,
        positions: Num(min=10, max=140, step=2, unit=None, integer=True) = 100,
        gender: OneOf[GENDERS] = "receptacle",
    ):
        super().__init__()
        n = int(positions)
        if n % 2 or n < 10:
            raise FootprintError(f"DF40 needs an even contact count >= 10, got {n}")
        if gender not in self.GENDERS:
            raise FootprintError(f"Unknown DF40 gender {gender!r}; pick {list(self.GENDERS)}")
        self.positions, self.gender = n, gender
        width, height = self.GENDERS[gender]
        length = n / 2 * 0.4 + 2.6
        self._l, self._w, self.height = length, width, height
        add_box(self, length, width, height, z0=0.0)
        if gender == "receptacle":  # the mating cavity
            add_box(self, length - 1.6, width - 1.2, height * 0.7, z0=height * 0.3 + 0.01,
                    cut=True)
        self.paint("#e8e4d8")
        per_row = n // 2
        xs = [(-(per_row - 1) / 2.0 + i) * 0.4 for i in range(per_row)]
        self._pads = [Pad(x, sy * (width / 2.0 + 0.3), pad_diameter=0.23,
                          name=str(2 * i + (1 if sy < 0 else 2)))
                      for i, x in enumerate(xs) for sy in (-1, 1)]
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name=f"DF40_{self.positions}{self.gender[0].upper()}",
                         pads=self._pads, courtyard=(self._l + 0.4, self._w + 1.2))


@part(
    category="Passives/Trimmers",
    name="SMD trimmer potentiometer",
    standard="3 mm SMD trimmer (Bourns TC33 style)",
)
class Trimmer(ElectronicComponent):
    """Single-turn 3 mm SMD trimmer with a cross-slot rotor (+Z), the
    current-limit pot of stepper driver carriers.

    Estimated: body 3.8 x 3.6 x 1.0 mm, rotor 2.6 mm, after the Bourns TC33
    drawing (https://www.bourns.com/docs/Product-Datasheets/TC33.pdf).

    Args:
        value: nominal resistance (BOM only).
    """

    def __init__(self, value: str = "10k"):
        super().__init__()
        self.value = value
        from .._solids import add_cylinder_z

        add_box(self, 3.8, 3.6, 0.6, z0=0.0)
        add_cylinder_z(self, 1.3, 0.4, z0=0.6)
        add_box(self, 1.8, 0.4, 0.25, z0=0.76, cut=True)
        add_box(self, 0.4, 1.8, 0.25, z0=0.76, cut=True)
        self.paint("#f0f0f0")
        self._pads = [Pad(-1.0, -1.45, pad_diameter=1.0, name="1"),
                      Pad(1.0, -1.45, pad_diameter=1.0, name="3"),
                      Pad(0.0, 1.45, pad_diameter=1.4, name="2")]
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name="TRIM_3MM_SMD", pads=self._pads, courtyard=(4.2, 4.6))


__all__ = ["RFModule", "FPCConnector", "BoardToBoardConnector", "Trimmer", "RF_MODULES"]
