"""Small bought power modules for battery robots: a 5 V UBEC (switching BEC
in a shrink-wrapped case), a 5 V step-down module and a USB-C 2S Li-ion charger board.

UBEC frame: case centred, bottom on ``z = 0``, length along X; input leads
leave the -X end, output leads the +X end. Charger frame: a ``PCB``
(board centred, top at ``z = thickness``) with the USB-C receptacle mouth
on the -X edge and the battery pads at the +X end. Step-down frame: a ``PCB``,
input at the -X end, output at the +X end.

Sources:
- HENGE 8A / 12A UBEC listing (rcdrone.top "henge-8a-ubec-12a"): case
  45 x 22 x 7.5 mm, 14-16 g.
- Charger: Injoinic IP2326 2S boost charger (datasheet
  https://wmsc.lcsc.com/wmsc/upload/file/pdf/v2/lcsc/2304062030_INJOINIC-IP2326_C2832094.pdf);
  board 38 x 18 x 5 (https://st.robu.in/?p=1794300), Open Duck v2
  ``usb_c_charger.stl`` 38.2 x 18.1 x 5.2.
- Step-down module: EPLZON EP-JY-DC5 listing (https://www.amazon.com/dp/B09R4DBZJK):
  63 x 27 x 10 mm, DC 5.5 x 2.1 jack and terminal block in, USB and terminal block out,
  9-24 V in, 5.2 V 6 A out.

Estimated: step-down module: place of every component, screw terminal pitch; UBEC lead positions and wire gauge (20 AWG in, 22 AWG out),
charger component layout and pad positions, masses.
"""

from __future__ import annotations

from typing import ClassVar, Dict

from cadbuildr.foundation import Part, make_anchor
from cadbuildr.foundation.library import OneOf, assembly, part

from ._shapes import box, cyl, face, port
from .components.module_parts import PowerInductor
from .components import SOIC, BarrelJack, ScrewTerminal, USBTypeA, USBTypeC
from .errors import ElectronicsError
from .interfaces import ConnectorPort
from .pcb import PCB
from .purchase import Purchase, bom_of

__all__ = ["CHARGERS", "UBEC", "UBECS", "STEP_DOWNS", "StepDownModule", "USBCCharger"]

UBECS: Dict[str, Dict] = {
    "HENGE 8A UBEC": dict(
        case=(45.0, 22.0, 7.5),
        amps=8.0,
        v_in=(7.0, 25.2),
        v_out=(5.2, 6.0, 7.4),
        purchase=Purchase(
            part_number="HENGE-UBEC-8A",
            designation="HENGE 8A UBEC, 2-6S in, 5.2 / 6 / 7.4 V out",
            manufacturer="HENGE",
            vendor="Alibaba (upstream BOM)",
            url="https://www.alibaba.com/product-detail/HENGE-4A-6A-8A-12A-UBEC_1601260325461.html",
            unit_cost=None,
            mass_g=15.0,
            sources=("https://rcdrone.top/products/henge-8a-ubec-12a",),
            category="Power/Regulators",
            extra={
                "upstream_price_eur": 4.0,
                "alt_us": "Adafruit 1385 5 V 3 A UBEC, $9.95 (different case)",
            },
        ),
    ),
}


@part(
    category="Power",
    name="UBEC",
    standard="Switching BEC in a heat-shrunk case (RC hobby)",
    configurations={k: dict(model=k) for k in UBECS},
)
class UBEC(Part):
    """5 V UBEC: shrink-wrapped case with input leads at -X and the output
    leads (+ JR 3-pin plug lead) at +X.

    Interfaces: ``bottom`` / ``top`` ``PlaneFace`` (tape it to a shelf);
    ``input`` / ``output`` ``ConnectorPort`` kind ``wire-pair`` at the lead
    exits (+Z of each = along the lead), where a harness starts.

    Example::

        from cadbuildr.electronics import UBEC

        UBEC(model="HENGE 8A UBEC")

    Args:
        model: ``UBECS`` key.
    """

    TABLE: ClassVar[Dict] = UBECS

    def __init__(self, model: OneOf[UBECS] = "HENGE 8A UBEC"):
        if model not in self.TABLE:
            raise ElectronicsError(f"Unknown UBEC {model!r}; pick {list(self.TABLE)}")
        s = self.TABLE[model]
        l, w, h = s["case"]
        box(self, 0.0, 0.0, l, w, 0.0, h, r=2.0)
        for x, d in ((-l / 2.0, 2.0), (l / 2.0, 1.6)):  # lead stubs
            for y in (-2.0, 2.0):
                cyl(
                    self,
                    y,
                    h / 2.0,
                    d,
                    x - 6.0 if x < 0 else x,
                    x if x < 0 else x + 6.0,
                    plane="yz",
                )
        self.paint("#2b4d8c")
        self.model, self.amps, self.size = model, s["amps"], (l, w, h)
        face(self, "bottom", (0.0, 0.0, 0.0), z_axis=(0.0, 0.0, -1.0))
        face(self, "top", (0.0, 0.0, h))
        port(
            self,
            "input",
            "wire-pair",
            8.0,
            2.0,
            (-l / 2.0 - 6.0, 0.0, h / 2.0),
            (-1.0, 0.0, 0.0),
        )
        port(
            self,
            "output",
            "wire-pair",
            8.0,
            2.0,
            (l / 2.0 + 6.0, 0.0, h / 2.0),
            (1.0, 0.0, 0.0),
        )

    def __bom__(self):
        return bom_of(self.TABLE[self.model]["purchase"])


STEP_DOWNS: Dict[str, Dict] = {
    "EP-JY-DC5": dict(
        board=(63.0, 27.0),
        purchase=Purchase(
            part_number="EP-JY-DC5",
            designation="Step-down module 6-36 V to 5.2 V, 6 A, terminal blocks",
            manufacturer="EPLZON",
            vendor="Amazon",
            url="https://www.amazon.com/dp/B09R4DBZJK",
            unit_cost=None,
            mass_g=20.0,
            sources=("https://www.amazon.com/dp/B09R4DBZJK",),
            category="Power/Regulators",
            extra={"mass_note": "estimate"},
        ),
    ),
}


@assembly(
    category="Power",
    name="Step-down module",
    standard="EPLZON EP-JY-DC5, 63 x 27 mm",
    configurations={k: dict(model=k) for k in STEP_DOWNS},
)
class StepDownModule(PCB):
    """Step-down converter board to 5 V, with screw terminals at both ends.

    Interfaces: ``port_J-IN`` / ``port_J-OUT`` (screw terminals, bare wire, at the -X
    and the +X end), ``port_J-DC`` (5.5 x 2.1 jack, -X end), ``port_J-USB`` (usb-a,
    +X end); ``top`` / ``bottom``. No mounting holes.

    Example::

        from cadbuildr.electronics import StepDownModule

        StepDownModule(model="EP-JY-DC5")

    Args:
        model: ``STEP_DOWNS`` key.
    """

    TABLE: ClassVar[Dict] = STEP_DOWNS

    def __init__(self, model: OneOf[STEP_DOWNS] = "EP-JY-DC5"):
        if model not in self.TABLE:
            raise ElectronicsError(f"Unknown step-down module {model!r}; pick {list(self.TABLE)}")
        w, h = self.TABLE[model]["board"]
        super().__init__(w, h, color="#1f4fa0", name=f"Step-down module {model}")
        self.model = model
        end = w / 2.0
        self.place(BarrelJack(), ref="J-DC", x=-end + BarrelJack.L / 2.0, y=-7.8, rotation=-90)
        self.place(ScrewTerminal(2), ref="J-IN", x=-end + 4.5, y=6.8, rotation=-90)
        self.place(USBTypeA(), ref="J-USB", x=end - 6.5, y=-5.4, rotation=90)
        self.place(ScrewTerminal(2), ref="J-OUT", x=end - 4.5, y=7.4, rotation=90)
        self.place(PowerInductor(10.0, 5.0), ref="L1", x=1.0, y=5.0)
        self.place(SOIC(8), ref="U1", x=3.0, y=-7.0)

    def __bom__(self):
        return bom_of(self.TABLE[self.model]["purchase"])


CHARGERS: Dict[str, Dict] = {
    "IP2326 2S USB-C": dict(
        board=(38.2, 18.1),
        height=5.2,
        purchase=Purchase(
            part_number="IP2326-2S-USBC",
            designation="USB-C 2S (8.4 V) Li-ion boost charger board, IP2326, 15 W",
            manufacturer="generic (Injoinic IP2326)",
            vendor="Amazon FR (upstream BOM)",
            url="https://www.amazon.fr/dp/B0BWTK7SVN",
            unit_cost=None,
            mass_g=4.0,
            sources=(
                "https://wmsc.lcsc.com/wmsc/upload/file/pdf/v2/lcsc/2304062030_INJOINIC-IP2326_C2832094.pdf",
                "https://st.robu.in/?p=1794300",
            ),
            category="Power/Chargers",
            extra={"upstream_price_eur": 9.99, "mass_note": "estimate"},
        ),
    ),
}


@assembly(
    category="Power",
    name="USB-C 2S charger board",
    standard="IP2326 USB-C boost charger, 2S Li-ion (8.4 V)",
    configurations={k: dict(model=k) for k in CHARGERS},
)
class USBCCharger(PCB):
    """USB-C 2S Li-ion charger board (charges a 2S pack from 5 V USB-C).

    Interfaces: ``port_J1`` (usb-c, on the -X edge: the charging cable or a
    panel extension lands here); ``bat`` ``ConnectorPort`` kind
    ``solder-pads`` at the +X end (B+ / B-), +Z up; ``top`` / ``bottom``.
    No mounting holes (tape or a printed clip).

    Example::

        from cadbuildr.electronics import USBCCharger

        USBCCharger(model="IP2326 2S USB-C")

    Args:
        model: ``CHARGERS`` key.
    """

    TABLE: ClassVar[Dict] = CHARGERS

    def __init__(self, model: OneOf[CHARGERS] = "IP2326 2S USB-C"):
        if model not in self.TABLE:
            raise ElectronicsError(
                f"Unknown charger {model!r}; pick {list(self.TABLE)}"
            )
        c = self.TABLE[model]
        w, h = c["board"]
        super().__init__(w, h, color="#1f4fa0", name=f"Charger {model}")
        self.model = model
        self.place(USBTypeC(), ref="J1", x=-w / 2.0 + 3.65, y=0.0, rotation=90)
        self.place(PowerInductor(5.0, 3.0), ref="L1", x=0.0, y=0.0)
        self.place(SOIC(8), ref="U1", x=9.0, y=0.0)
        node = self.board.add_interface(
            ConnectorPort(kind="solder-pads", width=6.0, height=3.0),
            self.board.add_anchor(
                make_anchor("bat", (w / 2.0 - 2.5, 0.0, self.thickness))
            ),
        )
        self.expose(node, "bat", group="ports")

    def __bom__(self):
        return bom_of(self.TABLE[self.model]["purchase"], explode=False)
