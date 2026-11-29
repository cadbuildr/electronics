"""Pololu carrier boards: stepper drivers, DC motor drivers and voltage
regulators. Each is a ``PCB`` with its header rows on the underside (pins
down, into a breadboard or a ``FemaleHeader`` socket — the headers' ``mate``
``HeaderPins`` interfaces face down) and the parts on top.

Sizes from the Pololu product "Specs" tabs:

* A4988 carrier (https://www.pololu.com/product/1182) and its Black
  Edition (/product/2128), DRV8825 (/product/2133): 0.6" x 0.8"
  (15.24 x 20.32 mm), 2 x 8 pins on 0.1", rows 0.5" apart;
* TB6612FNG dual motor driver (/product/713): 0.6" x 0.8"; DRV8833
  (/product/2130): 0.5" x 0.8";
* S7V8F5 step-up/step-down (/product/2123): 0.45" x 0.65" x 0.1";
  D24V25F5 (/product/2850): 0.7" x 0.7" x 0.35", two 0.086" holes for #2 /
  M2 screws; D24V50F5 (/product/2851): 0.7" x 0.8" x 0.35".

Wave 2 regulators, from the dimension drawings and drill files (inches,
origin lower-left):

* S9V11F5 (/product/2836): 0.3" x 0.45", 1.02 mm board, 1 x 3 row at
  0.05" (/file/0J1272/pololu-5v-step-up-step-down-voltage-regulator-s9v11f5-dimensions.pdf,
  drill /file/0J1271/reg20a-drill.dxf);
* D24V10F5 (/product/2831): 0.5" x 0.7", 1.02 mm board, 1 x 5 row, 2.8 mm
  overall (/file/0J1662/d24v10fx-step-down-voltage-regulator-dimensions.pdf,
  drill /file/0J1027/reg17a01-drill.dxf);
* D36V28F5 (/product/3782): 0.7" x 0.8" x 0.345", 1.57 mm board, 1 x 5
  row from x = 0.25" plus a pad at (0.25, 0.15), two 0.086" holes for M2 /
  #2 at (0.085, 0.085) and (0.615, 0.715)
  (/file/0J1659/d36v28fx-step-down-voltage-regulators-dimensions.pdf,
  drill /file/0J1658/reg24g-drill.dxf);
* U3V40F5 (/product/4012): 0.6" x 0.6" x 0.22", 1.02 mm board, 1 x 6 row
  (/file/0J1844/step-up-voltage-regulator-u3v40fx-dimensions.pdf, drill
  /file/0J1846/reg28a-drill.dxf).

Estimated: chip and trimmer positions, the DRV8833 header rows (2 x 8, 0.4"
apart), regulator header rows (one row along the bottom edge), the D24V
mounting-hole positions (0.1" in from the top corners) and the inductor
blocks that give the D24V / D36V / U3V boards their overall height (sized
so the module height matches the drawing).
"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation.library import OneOf, assembly

from .._solids import add_box
from ._pololu import build_carrier, row
from ..components import PinHeader, Trimmer
from ..constants import INCH
from ..errors import ElectronicsError
from ..footprint import ElectronicComponent, Footprint
from ..packages import CatalogPart, QFNPackage
from ..pcb import PCB

POLOLU_GREEN = "#106b3f"


def _header_rows(pcb: PCB, positions: int, row_dx: float) -> None:
    for ref, sx in (("J1", -1), ("J2", 1)):
        pcb.place(PinHeader(positions=positions), ref=ref, x=sx * row_dx / 2.0, y=0.0,
                  rotation=90, side="bottom")


@assembly(
    category="Modules/Pololu",
    name="Stepper motor driver carrier",
    standard='Pololu A4988 / DRV8825 carrier, 0.6" x 0.8", 2 x 8 pins',
    configurations={"A4988": dict(chip="A4988"), "DRV8825": dict(chip="DRV8825")},
)
class StepperDriverCarrier(PCB):
    """Pololu stepper driver carrier (StepStick footprint).

    Args:
        chip: ``A4988`` (QFN-28 5x5, green PCB), ``A4988 Black`` (Black
            Edition, 4-layer black PCB) or ``DRV8825`` (HTSSOP-28, purple PCB).
    """

    CHIPS: ClassVar[dict] = {
        "A4988": dict(mpn="A4988SETTR-T", color=POLOLU_GREEN, pot_y=-6.5, chip_y=1.5),
        "A4988 Black": dict(mpn="A4988SETTR-T", color="black", pot_y=-6.5, chip_y=1.5),
        "DRV8825": dict(mpn="DRV8825PWPR", color="#5a2a82", pot_y=6.6, chip_y=-2.0),
    }

    def __init__(self, chip: OneOf[CHIPS] = "A4988"):
        if chip not in self.CHIPS:
            raise ElectronicsError(f"Unknown stepper driver {chip!r}; pick {list(self.CHIPS)}")
        c = self.CHIPS[chip]
        super().__init__(0.6 * INCH, 0.8 * INCH, color=c["color"],
                         name=f"Pololu {chip} carrier")
        self.chip = chip
        _header_rows(self, 8, 0.5 * INCH)
        rot = 90 if chip == "DRV8825" else 0
        self.place(CatalogPart(c["mpn"]), ref="U1", x=0.0, y=c["chip_y"], rotation=rot)
        self.place(Trimmer("10k"), ref="RV1", x=0.0, y=c["pot_y"])


@assembly(
    category="Modules/Pololu",
    name="Dual DC motor driver carrier",
    standard='Pololu TB6612FNG (0.6" x 0.8") / DRV8833 (0.5" x 0.8") carrier',
    configurations={"TB6612FNG": dict(chip="TB6612FNG"), "DRV8833": dict(chip="DRV8833")},
)
class MotorDriverCarrier(PCB):
    """Pololu dual brushed-DC motor driver carrier.

    Args:
        chip: ``TB6612FNG`` (SSOP-24) or ``DRV8833`` (HTSSOP-16).
    """

    CHIPS: ClassVar[dict] = {
        "TB6612FNG": dict(mpn="TB6612FNG", w=0.6, rows=0.5),
        "DRV8833": dict(mpn="DRV8833PWPR", w=0.5, rows=0.4),
    }

    def __init__(self, chip: OneOf[CHIPS] = "TB6612FNG"):
        if chip not in self.CHIPS:
            raise ElectronicsError(f"Unknown motor driver {chip!r}; pick {list(self.CHIPS)}")
        c = self.CHIPS[chip]
        super().__init__(c["w"] * INCH, 0.8 * INCH, color=POLOLU_GREEN,
                         name=f"Pololu {chip} carrier")
        self.chip = chip
        _header_rows(self, 8, c["rows"] * INCH)
        self.place(CatalogPart(c["mpn"]), ref="U1", x=0.0, y=0.0, rotation=90)


class _Inductor(ElectronicComponent):
    """Shielded SMD power inductor block (D24V regulators). Estimated size."""

    def __init__(self, size: float = 7.3, height: float = 7.2):
        super().__init__()
        self._size = size
        add_box(self, size, size, height, z0=0.0)
        self.paint("#2a2a2a")
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name="L_SMD_POWER", pads=[], courtyard=(self._size, self._size))


@assembly(
    category="Modules/Pololu",
    name="Voltage regulator",
    standard="Pololu S7V8F5 / S9V11F5 / D24V10F5 / D24V25F5 / D24V50F5 / D36V28F5 / U3V40F5",
    configurations={
        "S7V8F5 (5 V step-up/down)": dict(model="S7V8F5"),
        "D24V25F5 (5 V 2.5 A buck)": dict(model="D24V25F5"),
        "D24V50F5 (5 V 5 A buck)": dict(model="D24V50F5"),
        "S9V11F5 (5 V 1.5 A step-up/down)": dict(model="S9V11F5"),
        "D24V10F5 (5 V 1 A buck)": dict(model="D24V10F5"),
        "D36V28F5 (5 V 3.2 A buck)": dict(model="D36V28F5"),
        "U3V40F5 (5 V boost)": dict(model="U3V40F5"),
    },
)
class VoltageRegulator(PCB):
    """Pololu switching regulator module; the D24V25 / D24V50 / D36V28
    boards expose two M2 ``mount_<n>`` holes.

    Args:
        model: the regulator.
    """

    MODELS: ClassVar[dict] = {
        "S7V8F5": dict(w=0.45, h=0.65, pins=4, holes=False, inductor=None),
        "D24V25F5": dict(w=0.7, h=0.7, pins=5, holes=True, inductor=(7.3, 7.2)),
        "D24V50F5": dict(w=0.7, h=0.8, pins=5, holes=True, inductor=(7.3, 7.2)),
        # wave 2: drill-file specs (see the module docstring)
        "S9V11F5": dict(w=0.3, h=0.45, t=1.0, inductor=None, chip=(0.15, 0.27),
                        drill=dict(size=(0.3, 0.45), headers=[("J1", *row(0.05, 0.05, 3))])),
        "D24V10F5": dict(w=0.5, h=0.7, t=1.0, inductor=((4.0, 1.8), (0.33, 0.45)),
                         chip=(0.15, 0.42),
                         drill=dict(size=(0.5, 0.7), headers=[("J1", *row(0.05, 0.05, 5))])),
        "D36V28F5": dict(w=0.7, h=0.8, t=1.6, inductor=((7.3, 0.345 * INCH - 1.6), (0.45, 0.48)),
                         chip=(0.2, 0.45),
                         drill=dict(size=(0.7, 0.8), headers=[("J1", *row(0.05, 0.25, 5))],
                                    pads=[(0.25, 0.15, 0.04)],
                                    holes=[(0.085, 0.085), (0.615, 0.715)])),
        "U3V40F5": dict(w=0.6, h=0.6, t=1.0, inductor=((7.0, 0.22 * INCH - 1.0), (0.3, 0.38)),
                        chip=(0.1, 0.35),
                        drill=dict(size=(0.6, 0.6), headers=[("J1", *row(0.05, 0.05, 6))])),
    }

    def __init__(self, model: OneOf[MODELS] = "D24V25F5"):
        if model not in self.MODELS:
            raise ElectronicsError(f"Unknown regulator {model!r}; pick {list(self.MODELS)}")
        m = self.MODELS[model]
        w, h = m["w"] * INCH, m["h"] * INCH
        super().__init__(w, h, thickness=m.get("t", 1.6), color=POLOLU_GREEN,
                         name=f"Pololu {model}")
        self.model = model
        if "drill" in m:
            spec = m["drill"]
            build_carrier(self, spec)
            if m["inductor"]:
                (size, height), (ix, iy) = m["inductor"]
                self.place(_Inductor(size, height), ref="L1", x=(ix - m["w"] / 2) * INCH,
                           y=(iy - m["h"] / 2) * INCH)
            cx, cy = m["chip"]
            self.place(QFNPackage("QFN-16_3x3"), ref="U1", x=(cx - m["w"] / 2) * INCH,
                       y=(cy - m["h"] / 2) * INCH)
            return
        self.place(PinHeader(positions=m["pins"]), ref="J1", x=0.0,
                   y=-h / 2.0 + 0.05 * INCH, side="bottom")
        if m["inductor"]:
            size, height = m["inductor"]
            self.place(_Inductor(size, height), ref="L1", x=-2.5, y=2.0)
            self.place(QFNPackage("QFN-16_3x3"), ref="U1", x=5.0, y=1.0)
        else:
            self.place(QFNPackage("QFN-16_3x3"), ref="U1", x=0.0, y=2.0)
        if m["holes"]:
            for sx in (-1, 1):
                self.mounting_hole(sx * (w / 2.0 - 0.1 * INCH), h / 2.0 - 0.1 * INCH,
                                   diameter=0.086 * INCH)


__all__ = ["StepperDriverCarrier", "MotorDriverCarrier", "VoltageRegulator"]
