"""cadbuildr.electronics.fpv: the electronics of an FPV drone, each part
modelled after a real SKU with its published dimensions.

* :class:`FlightStack` — FC over a 4-in-1 ESC (SpeedyBee F405 V4 + BLS
  55A): chips, pads, JST-SH connectors, USB-C, grommets, nylon nuts, the
  low-ESR capacitor and the XT60 pigtail;
* :class:`MicroCamera` — 19 mm micro camera (Caddx Ratel 2);
* :class:`VideoTransmitter` + :class:`LollipopAntenna` — TBS Unify Pro32
  HV, Foxeer Lollipop 4 Plus;
* :class:`Receiver` + :class:`RxAntennaTube` — RadioMaster RP1 ELRS and
  its T antenna in zip-tie tubes;
* :class:`LipoPack` — Tattu R-Line 6S 1300 (V3 / V4 / V6).

Every number carries a published source key; :data:`SOURCES`
resolves them. ``*_EST`` values are drawn (no maker figure), named so.
"""

from __future__ import annotations

from .camera import CAMERAS, CameraBody, CameraLens, MicroCamera
from .lipo import LEAD_BACK_EST, LIPOS, LipoPack, LipoWrap, lipo_spec
from .radio import (
    RECEIVERS,
    VTX_ANTENNAS,
    VTXS,
    LollipopAntenna,
    Receiver,
    RxAntennaTube,
    VideoTransmitter,
)
from .stack import (
    CAPACITORS,
    STACKS,
    FlightStack,
    Grommet,
    LowEsrCapacitor,
    PigtailLead,
    StackBoardLayer,
    connector_back,
    stack_levels,
    stack_spec,
)

LIBRARY_ID = "electronics.fpv"
LIBRARY_NAME = "FPV electronics"
LIBRARY_TAB = "FPV"

TOOLBAR = {
    "tab": LIBRARY_TAB,
    "sections": [
        {
            "id": "fpv",
            "label": "FPV drone electronics",
            "items": [
                "FlightStack",
                "MicroCamera",
                "VideoTransmitter",
                "LollipopAntenna",
                "Receiver",
                "RxAntennaTube",
                "LipoPack",
            ],
        },
    ],
}

#: Source keys of the fluids / aero map used here.
SOURCES = {
    "S41": "https://www.getfpv.com/speedybee-f405-v3-flight-controller-30x30.html",
    "S45": "https://www.progressiverc.com/tattu-r-line-v3-6s-1300mah-120c.html",
    "S46": "https://www.racedayquads.com/collections/6s-batteries/products/tattu-r-line-version-4-0-22-2v-6s-1300mah-130c-lipo-battery-xt60",
    "S47": "https://pyrodrone.com/collections/new-products/products/tattu-r-line-version-6-0-1300mah-22-2v-160c-6s1p-lipo-battery-xt60",
    "S96": "https://betaflight.com/docs/wiki/boards/current/SPEEDYBEEF405V4 ; https://www.getfpv.com/speedybee-f405-v4-flight-controller-30x30.html",
    "S97": "https://newbeedrone.com/products/speedybee-f405-v4-bls-55a-30x30-stack ; https://manuals.plus/m/0a78c0499bda66a4ecf631ac007d0e6590c6e235c2196d7abab6e919bc553454",
    "S98": "https://www.getfpv.com/caddx-ratel-2-micro-starlight-1200tvl-low-latency-fpv-camera.html",
    "S102": "https://team-blacksheep.com/media/files/tbs-unify-pro32-manual.pdf ; https://www.getfpv.com/tbs-unify-pro32-5-8ghz-video-transmitter.html",
    "S103": "https://www.rotorama.com/product/foxeer-lollipop-4-plus-6cm-mmcx-tube-lhcp-rhcp-2-ks ; https://kiwiquads.co.nz/product/foxeer-lollipop-4-plus-high-quality-5-8g-2-6dbi-fpv-omni-lds-antenna-5-options/",
    "S104": "https://www.radiomasterrc.com/products/rp1-expresslrs-2-4ghz-nano-receiver ; https://www.getfpv.com/radiomaster-rp1-expresslrs-2-4ghz-nano-receiver-w-65mm-ufl-t-antenna.html",
    "S105": "https://uk.rs-online.com/web/p/aluminium-capacitors/7083945 (Panasonic EEU-FR1H471)",
}

__all__ = [
    "CAMERAS",
    "CAPACITORS",
    "CameraBody",
    "CameraLens",
    "FlightStack",
    "Grommet",
    "LEAD_BACK_EST",
    "LIPOS",
    "LipoPack",
    "LipoWrap",
    "LollipopAntenna",
    "LowEsrCapacitor",
    "MicroCamera",
    "PigtailLead",
    "RECEIVERS",
    "Receiver",
    "RxAntennaTube",
    "SOURCES",
    "STACKS",
    "StackBoardLayer",
    "TOOLBAR",
    "VTXS",
    "VTX_ANTENNAS",
    "VideoTransmitter",
    "connector_back",
    "lipo_spec",
    "stack_levels",
    "stack_spec",
]
