"""FPV radios, modelled after real SKUs: analog video transmitters
(:data:`VTXS`), 5.8 GHz lollipop antennas (:data:`VTX_ANTENNAS`) and
ExpressLRS nano receivers with their T antenna (:data:`RECEIVERS`).
Figures: ``[Sn]``; ``*_EST`` = drawn, not published.

* :class:`VideoTransmitter` frame: PCB underside on ``z = 0``, length
  along X, the MMCX socket on the -X end; ``back`` (``PlaneFace``, -Z)
  is the PCB underside (double-sided tape onto a plate).
* :class:`LollipopAntenna` frame: axis +Z, connector end on ``z = 0``;
  ``mount`` (``PlaneFace``, -Z) where a printed antenna mount grips the
  stem.
* :class:`Receiver` frame: underside on ``z = 0``, ``back`` (-Z).
* :class:`RxAntennaTube`: a zip-tie tube along +Z holding one T-antenna
  element; ``base`` (-Z) at the zip tie.
"""

from __future__ import annotations

from typing import Dict

from cadbuildr.foundation import Assembly, Part, make_anchor
from cadbuildr.foundation.interfaces import PlaneFace
from cadbuildr.foundation.library import OneOf
from cadbuildr.stdlib.choices import pick

from .._library import assembly, part
from ._geom import box, chamfered_rect, cyl, hole, poly, rbox

__all__ = [
    "LollipopAntenna",
    "RECEIVERS",
    "Receiver",
    "RxAntennaTube",
    "VTXS",
    "VTX_ANTENNAS",
    "VideoTransmitter",
]

GOLD = "#d6ab4c"
SHIELD = "#c4c8ce"
PCB_BLACK = "#16171a"
COAX_BLACK = "#151515"
TUBE_WHITE = "#e9e9e4"

#: Analog VTX boards: L x W x H [S102].
VTXS: Dict[str, Dict] = {
    "tbs-unify-pro32-hv": dict(
        name="TBS Unify Pro32 HV (MMCX)",
        size=(37.0, 25.0, 6.0),  # 37 x 25 x 6 mm (manual) [S102]
        connector="MMCX",  # [S102]
        mass_g=8.7,  # [S102]
        pcb_t_EST=1.2,
        shield_EST=(24.0, 19.0),  # RF can footprint (product photos)
    ),
}

#: 5.8 GHz antennas: head diameter x overall length, connector [S103].
VTX_ANTENNAS: Dict[str, Dict] = {
    "foxeer-lollipop-4-plus-mmcx": dict(
        name="Foxeer Lollipop 4 Plus (MMCX, straight)",
        d=11.0,  # dia 11 x 60 mm [S103]
        length=60.0,
        connector="MMCX",
        mass_g=4.4,  # [S103]
        head_color="#c62828",
        head_h_EST=14.0,
        stem_d_EST=3.4,
        plug_EST=(3.6, 7.0),  # MMCX plug body d x l
    ),
}

#: ExpressLRS nano receivers: board L x W x H, T-antenna length [S104].
RECEIVERS: Dict[str, Dict] = {
    "radiomaster-rp1": dict(
        name="RadioMaster RP1 ExpressLRS 2.4 GHz nano",
        size=(13.0, 11.0, 3.0),  # 13 x 11 x 3 mm [S104]
        antenna_mm=65.0,  # 65 mm UFL T-antenna [S104]
        mass_g=2.2,  # incl. antenna [S104]
        shrink_color="#2b6cb0",
        element_EST=30.0,  # one T-antenna leg (lambda/4 at 2.4 GHz ~ 31 mm)
    ),
}


def _spec(table: Dict, sku: str, what: str) -> Dict:
    if sku not in table:
        raise KeyError(f"Unknown {what} {sku!r}; known: {sorted(table)}")
    return dict(table[sku], sku=sku)


@part(category="FPV/Radio internals", name="VTX board")
class VtxBoard(Part):
    """VTX PCB with its solder pads (gold drawn as part of the board's
    colour layer :class:`VtxMetal`).

    Example::

        from cadbuildr.electronics.fpv.radio import VtxBoard

        VtxBoard(sku="tbs-unify-pro32-hv")

    Interfaces (default inputs, mm): ``back`` PlaneFace at (0, 0, 0), facing
    -Z.

    Args:
        sku: video transmitter model (a key of ``VTXS``).
    """

    def __init__(self, sku: OneOf[list(VTXS)] = "tbs-unify-pro32-hv"):
        v = _spec(VTXS, sku, "VTX")
        L, W, H = v["size"]
        poly(self, chamfered_rect(L, W, 1.5), 0.0, v["pcb_t_EST"])
        # LED + button bodies
        box(self, L / 2 - 4.0, W / 2 - 3.0, 2.0, 1.2, v["pcb_t_EST"] - 0.01, 2.2)
        box(self, L / 2 - 4.0, -W / 2 + 3.5, 3.0, 2.0, v["pcb_t_EST"] - 0.01, 2.6)
        self.paint(PCB_BLACK)
        self.add_interface(
            PlaneFace(name="tape"),
            self.add_anchor(make_anchor("back", (0.0, 0.0, 0.0), z_down=True)),
        )


@part(category="FPV/Radio internals", name="VTX metal")
class VtxMetal(Part):
    """RF shield can (to the published 6 mm height), MMCX socket and pads.

    Example::

        from cadbuildr.electronics.fpv.radio import VtxMetal

        VtxMetal(sku="tbs-unify-pro32-hv")

    Args:
        sku: video transmitter model (a key of ``VTXS``).
    """

    def __init__(self, sku: OneOf[list(VTXS)] = "tbs-unify-pro32-hv"):
        v = _spec(VTXS, sku, "VTX")
        L, W, H = v["size"]
        t = v["pcb_t_EST"]
        sw, sd = v["shield_EST"]
        box(self, 1.0, 0.0, sw, sd, t - 0.01, H)
        cyl(self, -L / 2 + 3.0, 0.0, 3.4, t - 0.01, t + 3.5)  # MMCX socket
        for y in (-7.5, -4.5, -1.5, 1.5, 4.5, 7.5):
            box(self, L / 2 - 1.6, y, 2.0, 1.4, t - 0.01, t + 0.06)
        self.paint(SHIELD)


@assembly(
    category="FPV",
    name="Video transmitter (real SKU)",
    configurations={"TBS Unify Pro32 HV": dict(sku="tbs-unify-pro32-hv")},
)
class VideoTransmitter(Assembly):
    """An analog 5.8 GHz VTX (:data:`VTXS`): board + RF can + MMCX.

    Example::

        from cadbuildr.electronics.fpv import VideoTransmitter

        VideoTransmitter(sku="tbs-unify-pro32-hv")

    Interfaces (default inputs, mm): ``back`` PlaneFace at (0, 0, 0), facing
    -Z.

    Args:
        sku: :data:`VTXS` key.
    """

    def __init__(self, sku: OneOf[list(VTXS)] = "tbs-unify-pro32-hv"):
        v = _spec(VTXS, sku, "VTX")
        board = VtxBoard(sku)
        self.ground(board)
        self.ground(VtxMetal(sku))
        self.expose(board.interface("back"), "back")
        self.sku, self.spec, self.name_ = sku, v, v["name"]
        self.size = v["size"]


@part(category="FPV/Radio internals", name="Antenna head")
class AntennaHead(Part):
    """Lollipop radome: the cylinder head with a domed-step top.

    Example::

        from cadbuildr.electronics.fpv.radio import AntennaHead

        AntennaHead(sku="foxeer-lollipop-4-plus-mmcx")

    Args:
        sku: antenna model (a key of ``VTX_ANTENNAS``).
    """

    def __init__(self, sku: OneOf[list(VTX_ANTENNAS)] = "foxeer-lollipop-4-plus-mmcx"):
        a = _spec(VTX_ANTENNAS, sku, "antenna")
        L, d, h = a["length"], a["d"], a["head_h_EST"]
        cyl(self, 0, 0, d, L - h, L - 1.5)
        cyl(self, 0, 0, d - 2.5, L - 1.51, L)
        self.paint(a["head_color"])


@part(category="FPV/Radio internals", name="Antenna stem")
class AntennaStem(Part):
    """Heat-shrunk semi-rigid coax from the plug to the head, and the
    gold MMCX plug at its foot.

    Example::

        from cadbuildr.electronics.fpv.radio import AntennaStem

        AntennaStem(sku="foxeer-lollipop-4-plus-mmcx", part_="stem")

    Args:
        sku: antenna model (a key of ``VTX_ANTENNAS``).
        part_: which piece to build: the stem or the plug.
    """

    def __init__(
        self,
        sku: OneOf[list(VTX_ANTENNAS)] = "foxeer-lollipop-4-plus-mmcx",
        part_: OneOf[["stem", "plug"]] = "stem",
    ):
        part_ = pick("part_", part_, ["stem", "plug"])
        a = _spec(VTX_ANTENNAS, sku, "antenna")
        pd, pl = a["plug_EST"]
        if part_ == "plug":
            cyl(self, 0, 0, pd, 0.0, pl)
            self.paint(GOLD)
        else:
            cyl(self, 0, 0, a["stem_d_EST"], pl - 0.01, a["length"] - a["head_h_EST"])
            self.paint(COAX_BLACK)


@assembly(
    category="FPV",
    name="Lollipop antenna (real SKU)",
    configurations={"Foxeer Lollipop 4 Plus": dict(sku="foxeer-lollipop-4-plus-mmcx")},
)
class LollipopAntenna(Assembly):
    """A 5.8 GHz lollipop antenna (:data:`VTX_ANTENNAS`).

    Example::

        from cadbuildr.electronics.fpv import LollipopAntenna

        LollipopAntenna(sku="foxeer-lollipop-4-plus-mmcx")

    Frame (default inputs, mm): ``mount`` PlaneFace at (0, 0, 12), facing -Z.

    Args:
        sku: :data:`VTX_ANTENNAS` key.
        grip: height on the stem where the mount holds it (mm).
    """

    def __init__(
        self,
        sku: OneOf[list(VTX_ANTENNAS)] = "foxeer-lollipop-4-plus-mmcx",
        grip: float = 12.0,
    ):
        a = _spec(VTX_ANTENNAS, sku, "antenna")
        stem = AntennaStem(sku, "stem")
        self.ground(stem)
        self.ground(AntennaStem(sku, "plug"))
        self.ground(AntennaHead(sku))
        stem.add_interface(
            PlaneFace(name="antenna_grip"),
            stem.add_anchor(make_anchor("mount", (0.0, 0.0, float(grip)), z_down=True)),
        )
        self.expose(stem.interface("mount"), "mount")
        self.sku, self.spec, self.name_ = sku, a, a["name"]


@part(category="FPV/Radio internals", name="Receiver body")
class ReceiverBody(Part):
    """ELRS nano receiver board in its heat-shrink sleeve, the UFL lead.

    Example::

        from cadbuildr.electronics.fpv.radio import ReceiverBody

        ReceiverBody(sku="radiomaster-rp1")

    Interfaces (default inputs, mm): ``back`` PlaneFace at (0, 0, 0), facing
    -Z.

    Args:
        sku: receiver model (a key of ``RECEIVERS``).
    """

    def __init__(self, sku: OneOf[list(RECEIVERS)] = "radiomaster-rp1"):
        r = _spec(RECEIVERS, sku, "receiver")
        L, W, H = r["size"]
        rbox(self, 0.0, 0.0, L, W, 1.0, 0.0, H)
        self.paint(r["shrink_color"])
        self.add_interface(
            PlaneFace(name="tape"),
            self.add_anchor(make_anchor("back", (0.0, 0.0, 0.0), z_down=True)),
        )


@assembly(
    category="FPV",
    name="ELRS nano receiver (real SKU)",
    configurations={"RadioMaster RP1": dict(sku="radiomaster-rp1")},
)
class Receiver(Assembly):
    """An ExpressLRS nano receiver (:data:`RECEIVERS`) and its UFL lead
    stub (the T-antenna legs go in :class:`RxAntennaTube` s).

    Example::

        from cadbuildr.electronics.fpv import Receiver

        Receiver(sku="radiomaster-rp1")

    Interfaces (default inputs, mm): ``back`` PlaneFace at (0, 0, 0), facing
    -Z.

    Args:
        sku: :data:`RECEIVERS` key.
    """

    def __init__(self, sku: OneOf[list(RECEIVERS)] = "radiomaster-rp1"):
        r = _spec(RECEIVERS, sku, "receiver")
        body = ReceiverBody(sku)
        self.ground(body)
        lead = RxLead(sku)
        self.ground(lead)
        self.expose(body.interface("back"), "back")
        self.sku, self.spec, self.name_ = sku, r, r["name"]


@part(category="FPV/Radio internals", name="Receiver lead")
class RxLead(Part):
    """The UFL coax leaving the receiver toward -X.

    Example::

        from cadbuildr.electronics.fpv.radio import RxLead

        RxLead(sku="radiomaster-rp1")

    Args:
        sku: receiver model (a key of ``RECEIVERS``).
    """

    def __init__(self, sku: OneOf[list(RECEIVERS)] = "radiomaster-rp1"):
        r = _spec(RECEIVERS, sku, "receiver")
        L, W, H = r["size"]
        cyl(self, 0.0, H / 2, 1.1, -L / 2 - 10.0, -L / 2 + 0.5, plane="yz")
        self.paint(COAX_BLACK)


@part(
    category="FPV",
    name="Receiver antenna tube",
    configurations={"RP1 T-antenna leg": dict(sku="radiomaster-rp1")},
)
class RxAntennaTube(Part):
    """A zip-tie antenna tube (3 mm, white) with one T-antenna leg inside
    showing as the dark tip; base at ``z = 0`` (``base``, -Z).

    Example::

        from cadbuildr.electronics.fpv import RxAntennaTube

        RxAntennaTube(sku="radiomaster-rp1")

    Args:
        sku: :data:`RECEIVERS` key (leg length).
    """

    def __init__(self, sku: OneOf[list(RECEIVERS)] = "radiomaster-rp1"):
        r = _spec(RECEIVERS, sku, "receiver")
        L = r["element_EST"] + 10.0
        cyl(self, 0, 0, 3.0, 0.0, L)
        hole(self, 0, 0, 1.6, 2.0, L)
        box(self, 0.0, 0.0, 6.0, 4.0, 0.0, 2.5)  # zip-tie head
        self.paint(TUBE_WHITE)
        self.add_interface(
            PlaneFace(name="tube_base"),
            self.add_anchor(make_anchor("base", (0.0, 0.0, 0.0), z_down=True)),
        )
        self.length = L
