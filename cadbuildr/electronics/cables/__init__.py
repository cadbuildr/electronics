"""cadbuildr.electronics.cables: routed cables and wire harnesses.

* :class:`Harness` / :class:`Run` — named runs between device ports, routed
  through waypoints (:class:`Via`, :class:`ServiceLoop`), every corner
  filleted; lengths, bend-radius / stock / reach checks (``CBL-*``) and the
  wiring tables: ``cables.csv``, ``connectors.csv``, cut list, BOM rows.
* :data:`SECTIONS` / :func:`section` — round (AWG, conductors, OD) and flat
  (FFC) cable sections, bulk or ready-made in stock lengths.
* :func:`plug` / :class:`CablePlug` — the cable-side connector of a device
  ``ConnectorPort`` kind (``jst-ph-3``, ``feetech-3p``, ``xt30``, ``usb-c``,
  ``ffc-15-1.0``, ``dupont-4`` on a pin header...).
* :class:`CablePlugFace` mates ``ConnectorPort`` (rigid, same kind).

Robots: :meth:`Harness.link_parts` feeds ``cadbuildr.motion`` ``Link.make``,
:meth:`Harness.flexible` ``RomSpec.flexible``, :meth:`Harness.collide_part`
``export_mjcf``, :meth:`Harness.sources` ``project.bom_lines``, and
:meth:`Harness.reach` checks each run across its joints' range.
"""

from __future__ import annotations

from .catalog import (
    BARE_KINDS,
    FPC_PITCH,
    PLUG_KINDS,
    SECTIONS,
    PlugSpec,
    Section,
    awg_area,
    awg_diameter,
    custom_round,
    plug,
    register_plug,
    section,
)
from .errors import CableError, MateError, RouteError, UnknownConnector, UnknownSection
from .harness import AUTO, CableSource, End, Finding, Harness, Run, ServiceLoop, Via
from .parts import CableBody, CablePlug, CablePlugFace, plug_in_port
from .route import Bend, Path, fillet, loop_point

LIBRARY_ID = "electronics.cables"
LIBRARY_NAME = "Cables & harnesses"
LIBRARY_TAB = "Cables"

TOOLBAR = {
    "tab": LIBRARY_TAB,
    "sections": [
        {"id": "cables", "label": "Cable connectors", "items": ["CablePlug"]},
    ],
}

__all__ = [
    "BARE_KINDS",
    "FPC_PITCH",
    "AUTO",
    "Bend",
    "CableBody",
    "CableError",
    "CablePlug",
    "CablePlugFace",
    "CableSource",
    "End",
    "Finding",
    "Harness",
    "LIBRARY_ID",
    "LIBRARY_NAME",
    "LIBRARY_TAB",
    "MateError",
    "PLUG_KINDS",
    "Path",
    "PlugSpec",
    "RouteError",
    "Run",
    "SECTIONS",
    "Section",
    "ServiceLoop",
    "TOOLBAR",
    "UnknownConnector",
    "UnknownSection",
    "Via",
    "awg_area",
    "awg_diameter",
    "custom_round",
    "fillet",
    "loop_point",
    "plug",
    "plug_in_port",
    "register_plug",
    "section",
]
