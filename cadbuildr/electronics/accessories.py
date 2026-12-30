"""Cable-end parts and media: 5.5 x 2.1 mm DC barrel plug and inline
socket, USB-C / micro-B cable plugs, short USB cables, microSD card.

Plug frame (every plug and socket here): ``mate`` at the shoulder that
stops against the mating part, **+Z pointing back along the cable**. A
receptacle's ``ConnectorPort`` (``port_<ref>`` on a PCB) has +Z out of its
mouth, so putting a plug's ``mate`` on a port with the same orientation
seats the plug in it. ``cable`` is where the wire leaves (+Z out).

Routed cable geometry (paths, bend radii) is not modelled here: a
:class:`USBCable` is drawn straight so it has a length and both ends; a
harness re-routes it.

Sources:
- DC plug: Delock 89913 (https://www.delock.com/produkt/89913/merkmale.html):
  barrel 5.5 OD / 2.1 ID x 9.5, overall ~39.5 long, ~10.6 handle.
- USB Type-C plug shell 8.25 x 2.4 mm (USB Type-C Cable and Connector
  Specification R2.x, plug overmold envelope); micro-B plug shell 6.9 x 1.8
  (USB 2.0 Micro-USB Cables and Connectors Specification).
- microSD card 11 x 15 x 1.0 (SD Association physical layer; Molex
  memory-card connector table
  https://ro.mouser.com/pdfdocs/MolexMemoryCardConnectorsslide.pdf).

Estimated: the inline DC socket (10 x 30 mm), every overmold (USB-C
12 x 6.5 x 25, micro-B 11 x 7 x 20), plug insertion depths (USB-C 6.6,
micro-B 6.0), cable outer diameters (3.5 mm), masses of the plugs.
"""

from __future__ import annotations

from typing import ClassVar, Dict

from cadbuildr.foundation import Part, make_anchor
from cadbuildr.foundation.library import Num, OneOf, part

from ._shapes import box, cyl, face, hole
from .errors import ElectronicsError
from .purchase import Purchase, bom_of

__all__ = [
    "DCBarrelPlug",
    "DCBarrelSocket",
    "MicroSDCard",
    "USBCable",
    "USBPlug",
    "USB_CABLES",
    "USB_PLUGS",
]

METAL = "#c9ccd1"
BLACK = "#1b1b1d"


def _mate(part: Part, z: float = 0.0) -> None:
    part.add_anchor(make_anchor("mate", (0.0, 0.0, z)))


@part(
    category="Connectors/Power",
    name="DC barrel plug",
    standard="5.5 x 2.1 mm DC plug, solder cup (EIAJ-style barrel)",
)
class DCBarrelPlug(Part):
    """Male 5.5 x 2.1 mm DC barrel plug with a solder-cup handle (the plug
    a 2-wire lead is soldered to). ``mate`` at the barrel shoulder (+Z back
    along the cable), barrel below it; ``cable`` at the handle end.

    Example::

        from cadbuildr.electronics import DCBarrelPlug

        DCBarrelPlug(barrel_length=9.5)

    Args:
        barrel_length: barrel length (9.5 standard; 12 / 14 exist).
    """

    def __init__(self, barrel_length: OneOf[[9.0, 9.5, 12.0, 14.0]] = 9.5):
        bl = float(barrel_length)
        handle_l, handle_d = 30.0, 10.6
        cyl(self, 0.0, 0.0, 5.5, -bl, 0.01)
        hole(self, 0.0, 0.0, 2.1, -bl, -0.5)
        cyl(self, 0.0, 0.0, handle_d, 0.0, handle_l)
        cyl(self, 0.0, 0.0, 4.0, handle_l - 0.01, handle_l + 4.0)  # strain relief
        self.paint(METAL)
        self.barrel_length = bl
        _mate(self)
        face(self, "cable", (0.0, 0.0, handle_l + 4.0))

    def __bom__(self):
        return bom_of(
            Purchase(
                part_number="PP3-002A",
                designation=f"DC barrel plug 5.5 x 2.1 mm, solder type, {self.barrel_length:g} mm barrel",
                manufacturer="Same Sky (CUI)",
                vendor="DigiKey",
                sku="CP3-1000-ND",
                url="https://www.digikey.com/en/products/detail/same-sky-formerly-cui-devices/PP3-002A/992136",
                unit_cost=2.05,
                mass_g=4.0,
                sources=("https://www.delock.com/produkt/89913/merkmale.html",),
                category="Connectors/Power",
                extra={
                    "upstream": "https://www.amazon.fr/dp/B07VQ6VFDN",
                    "mass_note": "estimate",
                },
            )
        )


@part(
    category="Connectors/Power",
    name="DC barrel socket",
    standard="5.5 x 2.1 mm inline DC socket (female, cable-mount)",
)
class DCBarrelSocket(Part):
    """Inline female 5.5 x 2.1 mm socket on a lead (mates a
    :class:`DCBarrelPlug`). ``port`` at the mouth (+Z out, a
    ``ConnectorPort`` kind ``barrel-5.5x2.1``), ``cable`` at the back
    (-Z out).

    Example::

        from cadbuildr.electronics import DCBarrelSocket

        DCBarrelSocket()
    """

    def __init__(self):
        from ._shapes import port

        d, l = 10.0, 30.0
        cyl(self, 0.0, 0.0, d, -l, 0.0)
        hole(self, 0.0, 0.0, 5.7, -9.5, 0.0)
        cyl(self, 0.0, 0.0, 2.0, -9.5, -0.6)  # centre pin
        self.paint(BLACK)
        port(self, "port", "barrel-5.5x2.1", 5.5, 5.5, (0.0, 0.0, 0.0), (0.0, 0.0, 1.0))
        face(self, "cable", (0.0, 0.0, -l), z_axis=(0.0, 0.0, -1.0))

    def __bom__(self):
        return bom_of(
            Purchase(
                part_number="50-00025",
                designation="DC barrel socket 5.5 x 2.1 mm, inline female, solder type",
                manufacturer="Tensility",
                vendor="DigiKey",
                sku="839-50-00025-ND",
                url="https://www.digikey.com/en/products/detail/tensility-international-corp/50-00025/3985762",
                unit_cost=0.83,
                mass_g=4.0,
                category="Connectors/Power",
                extra={"upstream_price_eur": 1.0, "mass_note": "estimate"},
            )
        )


# kind -> shell (w, h, insertion), overmold (w, h, l), cable OD
USB_PLUGS: Dict[str, Dict] = {
    "usb-c": dict(shell=(8.25, 2.4, 6.6), mould=(12.0, 6.5, 25.0), cable_d=3.5),
    "usb-micro-b": dict(shell=(6.9, 1.8, 6.0), mould=(11.0, 7.0, 20.0), cable_d=3.5),
}


@part(
    category="Connectors/USB",
    name="USB cable plug",
    standard="USB Type-C / micro-B cable plug, overmolded",
    configurations={k: dict(kind=k) for k in USB_PLUGS},
)
class USBPlug(Part):
    """One overmolded USB cable plug: metal shell below ``mate`` (it goes
    into the receptacle), overmold above, ``cable`` on top. Put ``mate`` on
    a receptacle's ``port_<ref>`` (same orientation) to seat it; the
    overmold envelope is the keep-out a printed part must clear.

    Example::

        from cadbuildr.electronics import USBPlug

        USBPlug(kind="usb-c")

    Frame (default inputs, mm): ``cable`` PlaneFace at (0, 0, 31), facing +Z.

    Args:
        kind: ``usb-c`` or ``usb-micro-b`` (the port kinds of the receptacles).
    """

    TABLE: ClassVar[Dict] = USB_PLUGS

    def __init__(self, kind: OneOf[USB_PLUGS] = "usb-c"):
        if kind not in self.TABLE:
            raise ElectronicsError(
                f"Unknown USB plug {kind!r}; pick {list(self.TABLE)}"
            )
        s = self.TABLE[kind]
        sw, sh, ins = s["shell"]
        mw, mh, ml = s["mould"]
        box(self, 0.0, 0.0, sw, sh, -ins, 0.01, r=sh / 2.0 - 0.05)
        box(self, 0.0, 0.0, mw, mh, 0.0, ml, r=1.5)
        cyl(self, 0.0, 0.0, s["cable_d"] + 1.5, ml - 0.01, ml + 6.0)  # strain relief
        self.paint(BLACK)
        self.kind, self.envelope = kind, (mw, mh, ml + 6.0)
        _mate(self)
        face(self, "cable", (0.0, 0.0, ml + 6.0))


USB_CABLES: Dict[str, Dict] = {
    "USB-C to micro-B 15 cm": dict(
        ends=("usb-c", "usb-micro-b"),
        length=152.0,
        purchase=Purchase(
            part_number="L6LUC033-CS-R",
            designation="Amazon Basics USB-C to micro-B cable, 0.15 m (6 in)",
            manufacturer="Amazon Basics",
            vendor="Amazon FR (upstream BOM)",
            url="https://www.amazon.fr/dp/B01LONQ7R6",
            unit_cost=None,
            mass_g=10.0,
            category="Cables/USB",
            extra={
                "upstream_price_eur": 7.0,
                "mass_note": "estimate",
                "alt_us": "Adafruit 3879, 1 ft, $2.95 https://www.adafruit.com/product/3879",
            },
        ),
    ),
    "USB-C to micro-B 50 cm": dict(
        ends=("usb-c", "usb-micro-b"),
        length=500.0,
        purchase=Purchase(
            part_number="B0BFWSP4PP",
            designation="USB-C to micro-B cable, 0.5 m, braided (HOTNOW, pack of 2)",
            manufacturer="HOTNOW",
            vendor="Amazon FR (upstream BOM)",
            url="https://www.amazon.fr/dp/B0BFWSP4PP",
            unit_cost=None,
            mass_g=18.0,
            category="Cables/USB",
            extra={"upstream_price_eur": 6.0, "mass_note": "estimate"},
        ),
    ),
}


@part(
    category="Cables",
    name="USB cable",
    standard="USB-C to micro-B cable (straight; routed by a harness)",
    configurations={k: dict(model=k) for k in USB_CABLES},
)
class USBCable(Part):
    """A short USB cable drawn straight along X: plug A at ``x = 0``
    (``end_a``, its ``mate`` frame), plug B at ``x = length`` (``end_b``).
    The plug bodies are :class:`USBPlug` envelopes; ``self.length`` is the
    cable length between the overmolds, for a harness to route.

    Example::

        from cadbuildr.electronics import USBCable

        USBCable(model="USB-C to micro-B 15 cm")

    Args:
        model: ``USB_CABLES`` key.
    """

    TABLE: ClassVar[Dict] = USB_CABLES

    def __init__(self, model: OneOf[USB_CABLES] = "USB-C to micro-B 15 cm"):
        if model not in self.TABLE:
            raise ElectronicsError(f"Unknown cable {model!r}; pick {list(self.TABLE)}")
        c = self.TABLE[model]
        self.model, self.length = model, float(c["length"])
        a, b = (USB_PLUGS[k] for k in c["ends"])
        la, lb = a["mould"][2], b["mould"][2]
        # plug A: shell toward -X, overmold +X;  plug B mirrored at the far end
        span = la + self.length + lb
        for s, x0, sign in ((a, 0.0, 1.0), (b, span, -1.0)):
            sw, sh, ins = s["shell"]
            mw, mh, ml = s["mould"]
            xs = sorted((x0, x0 - sign * ins))
            box(
                self, (xs[0] + xs[1]) / 2.0, 0.0, xs[1] - xs[0], sw, -sh / 2.0, sh / 2.0
            )
            xm = sorted((x0, x0 + sign * ml))
            box(
                self, (xm[0] + xm[1]) / 2.0, 0.0, xm[1] - xm[0], mw, -mh / 2.0, mh / 2.0
            )
        cyl(self, 0.0, 0.0, 3.5, la - 0.01, la + self.length + 0.01, plane="yz")
        self.paint(BLACK)
        self.add_anchor(
            make_anchor(
                "end_a", (0.0, 0.0, 0.0), z_axis=(1.0, 0.0, 0.0), x_axis=(0.0, 1.0, 0.0)
            )
        )
        self.add_anchor(
            make_anchor(
                "end_b",
                (span, 0.0, 0.0),
                z_axis=(-1.0, 0.0, 0.0),
                x_axis=(0.0, 1.0, 0.0),
            )
        )
        self.ends = c["ends"]

    def __bom__(self):
        out = bom_of(self.TABLE[self.model]["purchase"])
        out["extra"]["length_mm"] = self.length
        return out


@part(
    category="Storage",
    name="microSD card",
    standard="microSD 11 x 15 x 1.0 mm",
)
class MicroSDCard(Part):
    """A microSD card lying flat: 11 (X) x 15 (Y) x 1.0 (Z), contacts end at
    -Y (the end that goes into the socket first). ``insert`` at the contact
    end, +Z = -Y (insertion direction).

    Example::

        from cadbuildr.electronics import MicroSDCard

        MicroSDCard(capacity_gb=32)

    Interfaces (default inputs, mm): ``bottom`` PlaneFace at (0, 0, 0), facing
    -Z.

    Args:
        capacity_gb: card size (BOM only).
    """

    def __init__(
        self, capacity_gb: Num(min=1, max=1024, step=1, unit="GB", integer=True) = 32
    ):
        box(self, 0.0, 0.0, 11.0, 15.0, 0.0, 1.0, r=0.6)
        self.paint("#2b2b33")
        self.capacity_gb = int(capacity_gb)
        self.add_anchor(
            make_anchor(
                "insert",
                (0.0, -7.5, 0.5),
                z_axis=(0.0, -1.0, 0.0),
                x_axis=(1.0, 0.0, 0.0),
            )
        )
        face(self, "bottom", (0.0, 0.0, 0.0), z_axis=(0.0, 0.0, -1.0))

    def __bom__(self):
        return bom_of(
            Purchase(
                part_number=f"microSDHC-{self.capacity_gb}GB-A1",
                designation=f"microSD card {self.capacity_gb} GB, class 10 / A1",
                manufacturer="SanDisk (SDSQUA4-032G-GN6MA or equivalent)",
                vendor="Newegg (third-party seller)",
                sku="9SIAG8TGMK6465",
                url="https://www.newegg.com/sandisk-32gb-microsdhc/p/N82E16820173491",
                unit_cost=25.95,
                mass_g=0.4,
                category="Storage",
                extra={"upstream_price_eur": 10.0},
            )
        )
