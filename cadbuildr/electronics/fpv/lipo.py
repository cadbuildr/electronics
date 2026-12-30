"""FPV LiPo packs (:data:`LIPOS`): shrink-wrapped 6S1P pouch stacks with
the main XT60 lead and the JST-XH balance lead, modelled after real SKUs.

Envelopes are from ``[S45]``-``[S47]``; the XT60
body and the JST-XH pitch come from the battery-pack map (reused from
:mod:`cadbuildr.electronics.power`). Pack frame: underside on ``z = 0``
(``bottom``, -Z), length along X centred on the origin, the leads leave the
-X end; the XT60 hangs mouth-down at the end of the main lead (``xt60``).
"""

from __future__ import annotations

from typing import Dict

from cadbuildr.foundation import Assembly, Part, make_anchor
from cadbuildr.foundation.interfaces import PlaneFace
from cadbuildr.foundation.library import OneOf

from .._library import assembly, part
from ..power import PowerConnector
from ._geom import box, rbox
from .stack import PigtailLead, connector_back

__all__ = ["LEAD_BACK_EST", "LIPOS", "LipoPack", "LipoWrap", "lipo_spec"]

#: ``size`` = L x W x H mm, mass, cells in series, plug.
LIPOS: Dict[str, Dict] = {
    "tattu-r-line-v3-6s-1300": dict(
        name="Tattu R-Line V3 6S 1300 mAh 120C",
        size=(75.0, 38.0, 38.0),  # [S45]
        mass_g=208,
        cells=6,
        plug="XT60",
        wrap="#2a2c30",
        label="#c8102e",
    ),
    "tattu-r-line-v4-6s-1300": dict(
        name="Tattu R-Line V4 6S 1300 mAh 130C",
        size=(78.0, 39.0, 38.0),  # [S46]
        mass_g=200,
        cells=6,
        plug="XT60",
        wrap="#2a2c30",
        label="#e3a21a",
    ),
    "tattu-r-line-v6-6s-1300": dict(
        name="Tattu R-Line V6 6S 1300 mAh 160C",
        size=(78.0, 39.5, 33.0),  # [S47]
        mass_g=203,
        cells=6,
        plug="XT60",  # XT60U-F [S47]
        wrap="#2a2c30",
        label="#3a7bd5",
    ),
}
#: drawn, not published: main lead (12 AWG silicone) and balance lead layout
LEAD_D_EST = 3.6
LEAD_BACK_EST = 26.0
LEAD_Z_FROM_TOP_EST = 6.0


def lipo_spec(sku: str) -> Dict:
    if sku not in LIPOS:
        raise KeyError(f"Unknown LiPo {sku!r}; known: {sorted(LIPOS)}")
    return dict(LIPOS[sku], sku=sku)


@part(category="FPV/LiPo internals", name="LiPo wrap")
class LipoWrap(Part):
    """Shrink-wrapped pack body: rounded long edges, the stacked cells'
    edges showing at both ends.

    Example::

        from cadbuildr.electronics.fpv import LipoWrap

        LipoWrap(sku="tattu-r-line-v3-6s-1300")

    Interfaces (default inputs, mm): ``bottom`` PlaneFace at (0, 0, 0), facing
    -Z.

    Args:
        sku: battery model (a key of ``LIPOS``).
    """

    def __init__(self, sku: OneOf[list(LIPOS)] = "tattu-r-line-v3-6s-1300"):
        p = lipo_spec(sku)
        L, W, H = p["size"]
        # cross-section in YZ, run along X (yz sketches extrude +X)
        rbox(self, 0.0, H / 2, W, H, 3.0, -L / 2 + 0.8, L / 2 - 0.8, plane="yz")
        rbox(self, 0.0, H / 2, W - 1.6, H - 1.6, 2.4, -L / 2, L / 2, plane="yz")
        self.paint(p["wrap"])
        self.add_interface(
            PlaneFace(name="pack_bottom"),
            self.add_anchor(make_anchor("bottom", (0.0, 0.0, 0.0), z_down=True)),
        )


@part(category="FPV/LiPo internals", name="LiPo label")
class LipoLabel(Part):
    """The printed label band around the middle of the wrap.

    Example::

        from cadbuildr.electronics.fpv.lipo import LipoLabel

        LipoLabel(sku="tattu-r-line-v3-6s-1300")

    Args:
        sku: battery model (a key of ``LIPOS``).
    """

    def __init__(self, sku: OneOf[list(LIPOS)] = "tattu-r-line-v3-6s-1300"):
        p = lipo_spec(sku)
        L, W, H = p["size"]
        rbox(self, 0.0, H / 2, W + 0.3, H + 0.3, 3.1, -L * 0.18, L * 0.22, plane="yz")
        self.paint(p["label"])


@part(category="FPV/LiPo internals", name="LiPo cell edges")
class LipoCells(Part):
    """The ``cells`` pouch edges stacked in Z, seen at the pack ends.

    Example::

        from cadbuildr.electronics.fpv.lipo import LipoCells

        LipoCells(sku="tattu-r-line-v3-6s-1300")

    Args:
        sku: battery model (a key of ``LIPOS``).
    """

    def __init__(self, sku: OneOf[list(LIPOS)] = "tattu-r-line-v3-6s-1300"):
        p = lipo_spec(sku)
        L, W, H = p["size"]
        n = p["cells"]
        h = (H - 2.0) / n
        for i in range(n):
            z0 = 1.0 + i * h + 0.25
            for x0, x1 in ((-L / 2 - 0.3, -L / 2 + 0.5), (L / 2 - 0.5, L / 2 + 0.3)):
                box(self, 0.0, z0 + (h - 0.5) / 2, W - 5.0, h - 0.5, x0, x1, plane="yz")
        self.paint("#b9bcc1")


@part(category="FPV/LiPo internals", name="Balance lead")
class BalanceLead(Part):
    """The S + 1 balance wires out of the -X end and their JST-XH plug
    (2.5 mm pitch [battery map S80]; housing width = (n - 1) x 2.5 + 4.9,
    a drawn figure).

    Example::

        from cadbuildr.electronics.fpv.lipo import BalanceLead

        BalanceLead(sku="tattu-r-line-v3-6s-1300")

    Args:
        sku: battery model (a key of ``LIPOS``).
    """

    def __init__(self, sku: OneOf[list(LIPOS)] = "tattu-r-line-v3-6s-1300"):
        p = lipo_spec(sku)
        L, W, H = p["size"]
        n = p["cells"] + 1
        y0 = W / 2 - 6.0
        for i in range(n):
            y = y0 - 1.15 * i * 0.6
            box(self, -L / 2 - 9.0, y, 18.0, 1.0, 1.4 + 0.0, 2.4)
        self.paint("#d8d4c8")


@part(category="FPV/LiPo internals", name="Balance plug")
class BalancePlug(Part):
    """JST-XH housing on the end of the balance lead.

    Example::

        from cadbuildr.electronics.fpv.lipo import BalancePlug

        BalancePlug(sku="tattu-r-line-v3-6s-1300")

    Args:
        sku: battery model (a key of ``LIPOS``).
    """

    def __init__(self, sku: OneOf[list(LIPOS)] = "tattu-r-line-v3-6s-1300"):
        p = lipo_spec(sku)
        L, W, H = p["size"]
        n = p["cells"] + 1
        wx = (n - 1) * 2.5 + 4.9
        y0 = W / 2 - 6.0 - 1.15 * (n - 1) * 0.3
        box(self, -L / 2 - 18.0 - 3.0, y0, 6.0, wx, 0.0, 5.0)
        self.paint("#f2efe6")


@assembly(
    category="FPV",
    name="LiPo pack (real SKU)",
    configurations={
        "Tattu R-Line V3 6S 1300": dict(sku="tattu-r-line-v3-6s-1300"),
        "Tattu R-Line V6 6S 1300": dict(sku="tattu-r-line-v6-6s-1300"),
    },
)
class LipoPack(Assembly):
    """A 6S FPV LiPo (:data:`LIPOS`): wrap, label, cell edges, the two main
    leads ending in an XT60 (mouth down, ``xt60``), the balance lead and
    its JST-XH plug.

    Example::

        from cadbuildr.electronics.fpv import LipoPack

        LipoPack(sku="tattu-r-line-v3-6s-1300")

    Other interfaces (default inputs, mm): ``bottom`` PlaneFace at (0, 0, 0),
    facing -Z.

    Args:
        sku: :data:`LIPOS` key.
        lead_drop: how far the main lead drops at the back to its XT60 (mm).
        lead_back: main lead length behind the pack (drawn default) (mm).
    """

    def __init__(
        self,
        sku: OneOf[list(LIPOS)] = "tattu-r-line-v3-6s-1300",
        lead_drop: float = 3.0,
        lead_back: float = LEAD_BACK_EST,
    ):
        p = lipo_spec(sku)
        L, W, H = p["size"]
        wrap = LipoWrap(sku)
        self.ground(wrap)
        for extra in (
            LipoLabel(sku),
            LipoCells(sku),
            BalanceLead(sku),
            BalancePlug(sku),
        ):
            self.ground(extra)
        z = H - LEAD_Z_FROM_TOP_EST
        leads = []
        for y, col in ((4.5, "red"), (-4.5, "black")):
            lead = PigtailLead(float(lead_back), -float(lead_drop), LEAD_D_EST, col)
            self.ground(lead, at=(-L / 2 + 1.0, y, z))
            leads.append(lead)
        xt = PowerConnector(p["plug"])
        connector_back(xt)
        hub = leads[0]
        hub.add_interface(
            PlaneFace(name="lead_end"),
            hub.add_anchor(
                make_anchor(
                    "pair_end",
                    (-float(lead_back), -4.5, -float(lead_drop)),
                    z_axis=(0.0, 0.0, -1.0),
                    x_axis=(0.0, 1.0, 0.0),
                )
            ),
        )
        self.connect(xt.interface("back"), hub.interface("pair_end"))
        self.expose(wrap.interface("bottom"), "bottom")
        self.expose(xt.interface("mate"), "xt60")
        self.sku, self.spec, self.name_ = sku, p, p["name"]
        self.size, self.mass_g = p["size"], p["mass_g"]
        #: where the XT60's mouth is, pack frame (for the frame layout)
        self.lead_end = (-L / 2 + 1.0 - float(lead_back), z - float(lead_drop))
