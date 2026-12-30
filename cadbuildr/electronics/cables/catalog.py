"""Cable sections and cable-side connectors.

Two tables a :class:`~cadbuildr.electronics.cables.Harness` reads:

* :data:`SECTIONS` — what a run is made of: round (``awg`` + conductor count,
  outside diameter) or flat (FFC / ribbon: pins, pitch, width, thickness),
  how it is bought (``bulk`` by the metre, or ``assembly``: a ready cable in
  fixed stock lengths), its colour and its minimum bend radius.
* :func:`plug` — the cable end that mates a board/device port of ``kind``.
  ``kind`` strings are the same as ``ConnectorPort.kind`` on the device side
  (``ElectronicComponent.add_port``): ``jst-ph-3``, ``usb-c``,
  ``barrel-5.5x2.1``... plus ``feetech-3p`` (Feetech STS / SCS bus servos and
  the Waveshare bus-servo adapter), ``xt30`` / ``xt60``, ``ffc-<pins>-<pitch>``
  and ``dupont-<n>`` (a female 2.54 mm housing on a male pin header).

Every row carries ``src``: ``catalogue`` where the number is a vendor
drawing value, ``est.`` where it is a house estimate. Estimates are fine for
routing and length; confirm them against the part you buy before cutting a
pocket around a plug. Bend radii are **house defaults** (static ``3 x OD``
round, ``10 x`` thickness flat; ``6 x OD`` / ``30 x`` thickness for a run that
flexes across a moving joint: occasional flex, a service loop, not
drag-chain duty), not a standard: replace them with the cable datasheet
value when you have one.
"""

from __future__ import annotations

import math
import dataclasses
import re
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

from .errors import UnknownConnector, UnknownSection

COPPER_G_PER_MM3 = 8.96e-3
INSULATION_G_PER_MM3 = 1.25e-3  # PVC / silicone, est.


def awg_diameter(awg: int) -> float:
    """Bare solid-conductor diameter of ``awg`` in mm (the AWG definition:
    ``0.127 mm x 92 ** ((36 - n) / 39)``)."""
    return 0.127 * 92.0 ** ((36 - int(awg)) / 39.0)


def awg_area(awg: int) -> float:
    """Copper cross-section of one ``awg`` conductor in mm^2."""
    return math.pi / 4.0 * awg_diameter(awg) ** 2


@dataclass(frozen=True)
class Wire:
    """One insulated wire of a cable: its colour and outside diameter, mm."""

    color: str
    od: float


BLACK, RED, WHITE = "#1a1b1d", "#c4231f", "#e9e7e1"
BLUE, YELLOW, ORANGE, BROWN = "#2158b8", "#e3b21c", "#e07b1a", "#6b3f22"


@dataclass(frozen=True)
class Section:
    """What a cable is made of.

    ``shape`` ``"round"`` uses ``od``; ``"flat"`` uses ``width`` x
    ``thickness`` (``pitch`` between conductors). ``buy`` is ``"bulk"``
    (``unit_cost`` per metre, cut to length) or ``"assembly"`` (a finished
    cable sold in ``lengths``; ``part_number`` may contain ``{length}``).
    ``bend`` / ``bend_moving``: minimum bend radius as a multiple of ``od``
    (round) or ``thickness`` (flat), static and across a moving joint.
    """

    name: str
    shape: str
    conductors: int
    description: str
    part_number: str
    awg: Optional[int] = None
    od: Optional[float] = None
    width: Optional[float] = None
    thickness: Optional[float] = None
    pitch: Optional[float] = None
    color: str = "#1e1e1e"
    buy: str = "bulk"
    lengths: Tuple[float, ...] = ()
    #: sold with its plugs on: they are drawn, and are no order lines of their own
    fitted: bool = False
    unit_cost: Optional[float] = None
    currency: str = "USD"
    bend: float = 3.0
    bend_moving: float = 6.0
    src: str = "est."
    vendor: str = ""
    #: flat cables: ``(outside diameter, bore)`` where it is rolled into a
    #: tube to pass a hinge (``Via(..., axial=True)``)
    rolled: Optional[Tuple[float, float]] = None
    #: the wires you see, from the plug's -X side to its +X side. Empty: one jacket.
    wires: Tuple[Wire, ...] = ()
    #: how they lie: ``jacket`` (inside one), ``flat`` (side by side) or ``twist``
    lay: str = "jacket"

    def __post_init__(self) -> None:
        if self.shape not in ("round", "flat"):
            raise UnknownSection(
                f"Section {self.name!r}: shape must be 'round' or 'flat'"
            )
        if self.shape == "round" and not self.od:
            raise UnknownSection(
                f"Section {self.name!r}: a round section needs od (mm)"
            )
        if self.shape == "flat" and not (self.width and self.thickness):
            raise UnknownSection(
                f"Section {self.name!r}: a flat section needs width and thickness"
            )
        if self.buy not in ("bulk", "assembly"):
            raise UnknownSection(
                f"Section {self.name!r}: buy must be 'bulk' or 'assembly'"
            )
        if self.buy == "assembly" and not self.lengths:
            raise UnknownSection(
                f"Section {self.name!r}: an assembly cable needs stock lengths"
            )
        if self.rolled and (
            self.shape != "flat" or not 0 <= self.rolled[1] < self.rolled[0]
        ):
            raise UnknownSection(
                f"Section {self.name!r}: rolled is (outside diameter, bore) of a flat cable"
            )

    @property
    def size(self) -> float:
        """Outside size: ``od`` or ``thickness``."""
        return float(self.od if self.shape == "round" else self.thickness)

    @property
    def bend_size(self) -> float:
        """What bend radii scale with. Loose wires slide past each other, so
        each bends like a single wire; a jacket bends as a whole."""
        if self.wires and self.lay != "jacket":
            return max(w.od for w in self.wires)
        return self.size

    @property
    def envelope(self) -> Tuple[float, float]:
        """``(width, height)`` of the cross-section in mm."""
        if self.shape == "round":
            return (float(self.od), float(self.od))
        return (float(self.width), float(self.thickness))

    def min_bend_radius(self, moving: bool = False) -> float:
        """Smallest centre-line bend radius in mm (house default, see module doc)."""
        return (self.bend_moving if moving else self.bend) * self.bend_size

    @property
    def mass_g_per_m(self) -> float:
        """Estimated mass per metre: copper + insulation filling the envelope."""
        w, h = self.envelope
        outer = math.pi / 4.0 * w * h if self.shape == "round" else w * h
        cu = self.conductors * awg_area(self.awg) if self.awg else 0.15 * outer
        return 1000.0 * (
            cu * COPPER_G_PER_MM3 + 0.6 * max(outer - cu, 0.0) * INSULATION_G_PER_MM3
        )

    def stock_length(self, cut_mm: float) -> float:
        """Assembly cables: the shortest stock length >= ``cut_mm`` (the longest
        one if none is long enough: the harness check reports it)."""
        fits = [l for l in self.lengths if l + 1e-6 >= cut_mm]
        return min(fits) if fits else max(self.lengths)

    def pn_for(self, cut_mm: float) -> str:
        if self.buy == "assembly":
            return self.part_number.format(length=int(self.stock_length(cut_mm)))
        return self.part_number


def _round(name, conductors, awg, od, desc, pn, **kw) -> Section:
    return Section(
        name=name,
        shape="round",
        conductors=conductors,
        awg=awg,
        od=od,
        description=desc,
        part_number=pn,
        **kw,
    )


SECTIONS: Dict[str, Section] = {
    s.name: s
    for s in (
        # Feetech STS3215 / SCS bus: 3 conductors (GND, V+, DATA) in a flat-ish
        # lead; modelled round with the bundle's equivalent diameter.
        _round(
            "servo-3c-awg24",
            3,
            24,
            2.6,
            "Servo bus lead 3C 24AWG",
            "WIRE-3C-24AWG-RIBBON",
            color="#1b1b1b",
            unit_cost=0.6,
            src="est.",
            vendor="generic",
        ),
        # The ready lead that comes with every STS / SCS servo: three separate
        # wires, black GND, red V+, white DATA, a Molex 5264 on each end.
        # 5263 contacts take 22 to 28 AWG; no vendor states the gauge.
        _round(
            "feetech-5264-lead",
            3,
            24,
            2.6,
            "Feetech bus servo lead, 5264-3P both ends",
            "FT-5264-3P-{length}MM",
            color=BLACK,
            buy="assembly",
            fitted=True,
            lengths=(100.0, 150.0, 260.0, 300.0, 900.0),
            unit_cost=1.0,
            src="lengths: Feetech 100 / 150 / 260, Waveshare 300 / 900; wire est. UL1007 24 AWG",
            vendor="Feetech",
            wires=tuple(Wire(c, 1.45) for c in (WHITE, RED, BLACK)),
            lay="flat",
        ),
        _round(
            "sg90-lead",
            3,
            28,
            2.2,
            "SG90 servo lead 250 mm, JR 3P female",
            "SG90-LEAD",
            color=BROWN,
            buy="assembly",
            fitted=True,
            lengths=(250.0,),
            unit_cost=0.0,  # moulded on the servo: its price is in the servo's
            src="Kjell 87897 data sheet: 250 mm, 28 AWG; brown GND, red 5 V, orange PWM; OD est.",
            vendor="Tower Pro",
            wires=tuple(Wire(c, 1.2) for c in (BROWN, RED, ORANGE)),
            lay="flat",
        ),
        _round(
            "stemma-qt",
            4,
            28,
            2.4,
            "STEMMA QT / Qwiic cable, JST SH 4P",
            "STEMMA-QT-{length}MM",
            color=BLACK,
            buy="assembly",
            fitted=True,
            lengths=(50.0, 100.0, 200.0, 300.0, 400.0),
            unit_cost=1.0,
            src="Adafruit 4399 / 4210 / 5384: lengths and colours; wire est. 28 AWG, OD 1.0",
            vendor="Adafruit",
            wires=tuple(Wire(c, 1.0) for c in (BLACK, RED, BLUE, YELLOW)),
            lay="flat",
        ),
        _round(
            "silicone-1c-awg18",
            1,
            18,
            1.9,
            "Silicone wire 18AWG",
            "SIL-18AWG",
            color="#c0392b",
            unit_cost=0.5,
            src="est. (vendor typical 1.7-2.0 mm)",
            vendor="generic",
        ),
        _round(
            "silicone-2c-awg18",
            2,
            18,
            3.8,
            "Silicone pair 18AWG red/black",
            "SIL-18AWG-PAIR",
            color="#c0392b",
            unit_cost=1.0,
            src="est.",
            vendor="generic",
        ),
        _round(
            "silicone-2c-awg20",
            2,
            20,
            3.4,
            "Silicone pair 20AWG red/black",
            "SIL-20AWG-PAIR",
            color="#c0392b",
            unit_cost=0.8,
            src="est.",
            vendor="generic",
        ),
        _round(
            "silicone-2c-awg22",
            2,
            22,
            3.0,
            "Silicone pair 22AWG red/black",
            "SIL-22AWG-PAIR",
            color="#c0392b",
            unit_cost=0.7,
            src="est.",
            vendor="generic",
        ),
        _round(
            "silicone-1c-awg22",
            1,
            22,
            1.5,
            "Silicone wire 22AWG",
            "SIL-22AWG",
            color="#1b1b1b",
            unit_cost=0.35,
            src="est.",
            vendor="generic",
        ),
        _round(
            "silicone-1c-awg28",
            1,
            28,
            1.2,
            "Silicone wire 28AWG",
            "SIL-28AWG",
            color="#c0392b",
            unit_cost=0.2,
            src="est.",
            vendor="generic",
        ),
        _round(
            "hookup-2c-awg26",
            2,
            26,
            2.2,
            "Hook-up pair 26AWG",
            "UL1007-26AWG-2C",
            color="#2c3e50",
            unit_cost=0.3,
            src="est.",
            vendor="generic",
        ),
        _round(
            "hookup-3c-awg26",
            3,
            26,
            2.5,
            "Hook-up bundle 3C 26AWG",
            "UL1007-26AWG-3C",
            color="#2c3e50",
            unit_cost=0.45,
            src="est.",
            vendor="generic",
        ),
        _round(
            "hookup-4c-awg26",
            4,
            26,
            2.8,
            "Hook-up bundle 4C 26AWG (I2C)",
            "UL1007-26AWG-4C",
            color="#2c3e50",
            unit_cost=0.6,
            src="est.",
            vendor="generic",
        ),
        _round(
            "hookup-2c-awg28",
            2,
            28,
            1.8,
            "Hook-up pair 28AWG",
            "UL1007-28AWG-2C",
            color="#2c3e50",
            unit_cost=0.25,
            src="est.",
            vendor="generic",
        ),
        # Jumper wires, sold as a ribbon to tear into singles, pairs, threes...
        # Loose wires of 1.4 mm: the bend radius is that of one wire.
        *(
            _round(
                f"jumper-{n}c",
                n,
                26,
                od,
                f"Jumper wire ribbon {n}C, pin ends",
                f"JUMPER-MM-{n}C-{{length}}MM",
                fitted=True,
                bend=3.0 * 1.4 / od,
                bend_moving=6.0 * 1.4 / od,
                color=color,
                buy="assembly",
                lengths=(100.0, 200.0, 300.0),
                src="est.",
                vendor="generic",
            )
            for n, od, color in (
                (1, 1.4, "#e2b007"),
                (2, 2.0, "#c0392b"),
                (3, 2.4, "#e67e22"),
            )
        ),
        _round(
            "dc-power-cable",
            2,
            20,
            4.0,
            "Lead of a mains adapter",
            "DC-LEAD-{length}MM",
            fitted=True,
            color="#202020",
            buy="assembly",
            lengths=(1000.0, 1500.0, 2000.0),
            src="est.",
            vendor="generic",
        ),
        _round(
            "usb-c-cable",
            4,
            None,
            3.5,
            "USB-C cable",
            "USB-C-CABLE-{length}MM",
            color="#202020",
            buy="assembly",
            lengths=(100.0, 150.0, 250.0, 500.0, 1000.0),
            unit_cost=4.0,
            src="est.",
            vendor="generic",
        ),
        _round(
            "usb-micro-cable",
            4,
            None,
            3.2,
            "USB micro-B cable",
            "USB-MICRO-CABLE-{length}MM",
            color="#202020",
            buy="assembly",
            lengths=(100.0, 150.0, 250.0, 500.0, 1000.0),
            unit_cost=3.0,
            src="est.",
            vendor="generic",
        ),
        _round(
            "trrs-cable",
            4,
            None,
            3.0,
            "TRRS cable 3.5 mm",
            "TRRS-CABLE-{length}MM",
            color="#202020",
            buy="assembly",
            lengths=(300.0, 500.0, 1000.0, 1500.0, 2000.0),
            unit_cost=4.0,
            src="est.",
            vendor="generic",
        ),
        # Raspberry Pi camera cables (same-side contacts). 15-pin 1.0 mm is the
        # standard camera cable (16 mm wide); 22-pin 0.5 mm the Pi Zero /
        # Pi 5 side. A Zero camera cable is 22-pin at the Pi and 15-pin at the
        # camera: route it as ffc-22-0.5 (its 15-pin flare is not modelled).
        Section(
            name="ffc-15-1.0",
            shape="flat",
            conductors=15,
            width=16.0,
            thickness=0.3,
            pitch=1.0,
            description="FFC 15-pin 1.0 mm (Pi camera)",
            part_number="FFC-15P-1.0-{length}MM",
            color="#d9a441",
            buy="assembly",
            lengths=(50.0, 100.0, 150.0, 200.0, 300.0, 500.0),
            unit_cost=2.0,
            bend=10.0,
            bend_moving=30.0,
            src="catalogue width 16 mm; thickness est.",
            vendor="Raspberry Pi",
        ),
        Section(
            name="ffc-22-0.5",
            shape="flat",
            conductors=22,
            width=11.5,
            thickness=0.3,
            pitch=0.5,
            description="FFC 22-pin 0.5 mm (Pi Zero camera)",
            part_number="FFC-22P-0.5-{length}MM",
            color="#d9a441",
            buy="assembly",
            lengths=(38.0, 100.0, 150.0, 200.0, 300.0),
            unit_cost=2.5,
            bend=10.0,
            bend_moving=30.0,
            src="est.",
            vendor="Raspberry Pi",
        ),
    )
}


def section(name_or_section) -> Section:
    """A :class:`Section` by catalogue name (or the section itself)."""
    if isinstance(name_or_section, Section):
        return name_or_section
    try:
        return SECTIONS[str(name_or_section)]
    except KeyError:
        raise UnknownSection(
            f"unknown cable section {name_or_section!r}; known: {sorted(SECTIONS)} "
            "(or pass Section(...) with your cable's datasheet values)"
        ) from None


def custom_round(
    name: str,
    *,
    conductors: int,
    od: float,
    awg: Optional[int] = None,
    part_number: str = "",
    **kw,
) -> Section:
    """A round :class:`Section` for a cable that is not in :data:`SECTIONS`.
    ``**kw`` are more :class:`Section` fields, for example ``bend=6``."""
    return Section(
        name=name,
        shape="round",
        conductors=int(conductors),
        awg=awg,
        od=float(od),
        description=kw.pop("description", name),
        part_number=part_number or name,
        **kw,
    )


def bundle_section(name: str, members, **kw) -> Section:
    """Several cables run as one: the diameter of the lot, and the bend radius
    of its stiffest member (they slide on each other inside a sleeve).
    ``**kw`` are more :class:`Section` fields, for example ``description=``."""
    from .hardware import bundle_diameter

    secs = [wired(m) for m in members]
    od = bundle_diameter(
        [
            d
            for x in secs
            for d in (
                [w.od for w in x.wires]
                if x.wires and x.lay != "jacket"
                else [x.size if x.shape == "round" else x.width]
            )
        ]
    )
    return Section(
        name=name,
        shape="round",
        conductors=sum(x.conductors for x in secs),
        od=round(od, 2),
        description=f"Bundle of {len(secs)} cables",
        part_number=name,
        color="#232427",
        bend=max(x.min_bend_radius() for x in secs) / od,
        bend_moving=max(x.min_bend_radius(True) for x in secs) / od,
        src="sizes of its cables",
        **kw,
    )


def _lay(lay: str, od: float, *colors: str) -> Dict[str, object]:
    return {"lay": lay, "wires": tuple(Wire(c, od) for c in colors)}


#: how the catalogue cables look wire by wire. ``od`` is there where the wires
#: together measure something else than the plain round cable.
_WIRED: Dict[str, Dict[str, object]] = {
    "servo-3c-awg24": _lay("flat", 1.45, WHITE, RED, BLACK),
    "silicone-2c-awg18": _lay("twist", 2.3, BLACK, RED),
    "silicone-2c-awg20": {**_lay("twist", 1.8, BLACK, RED), "od": 3.0},
    "silicone-2c-awg22": {**_lay("twist", 1.7, BLACK, RED), "od": 2.8},
    "hookup-2c-awg26": _lay("twist", 1.3, BLACK, RED),
    "hookup-3c-awg26": _lay("flat", 1.3, BLACK, RED, WHITE),
    "hookup-4c-awg26": {**_lay("flat", 1.3, BLACK, RED, BLUE, YELLOW), "od": 3.0},
    "hookup-2c-awg28": _lay("twist", 1.2, BLACK, RED),
}


def wired(name_or_section) -> Section:
    """The section drawn wire by wire, as ``Harness(..., wires=True)`` does.
    Loose wires bend one by one, so its bend radii are those of one wire. A
    cable in one jacket, or a section with its own ``wires``, comes back as is."""
    s = section(name_or_section)
    if s.wires or s != SECTIONS.get(s.name):
        return s
    return dataclasses.replace(s, **_WIRED.get(s.name, {}))  # type: ignore[arg-type]


# --------------------------------------------------------------------------- plugs


@dataclass(frozen=True)
class PlugSpec:
    """Cable-side connector of ``kind``.

    The plug body is a ``width`` (along the port's +X) x ``height`` (port +Y)
    block ``depth`` long behind the mating face. ``mates``: ``"port"`` (a
    ``ConnectorPort`` of the same ``kind``) or ``"header"`` (a female housing
    on ``HeaderPins``). ``crimps``: contacts to crimp (0 for solder cups or
    moulded plugs); ``housing_pn`` / ``crimp_pn`` the parts to order.
    ``moulded``: comes with an ``assembly`` cable, nothing to order.
    ``fits``: the other port kinds it goes into (``usb-micro-b-solder`` goes
    into ``usb-micro-b``).
    """

    kind: str
    description: str
    width: float
    height: float
    depth: float
    pins: int
    pitch: float = 0.0
    housing_pn: str = ""
    crimp_pn: str = ""
    crimps: int = 0
    mates: str = "port"
    moulded: bool = False
    color: str = "#f2efe6"
    unit_cost: Optional[float] = None
    crimp_cost: Optional[float] = None
    src: str = "est."
    #: how far the housing goes into the device, mm; ``depth`` is what stays out
    insert: float = 0.0
    extra: Dict[str, str] = field(default_factory=dict)
    #: other port kinds this end goes into
    fits: Tuple[str, ...] = ()
    #: an elbow plug: how far from the axis of the socket the cable leaves, along
    #: the port's +Y (0: straight back). The arm is ``height`` thick.
    elbow: float = 0.0
    #: rows of contacts (``dupont-2x20``: 2); ``pins`` counts all of them
    rows: int = 1

    @property
    def ordered(self) -> bool:
        return not self.moulded

    @property
    def port_kind(self) -> str:
        """Kind of the device port this plug goes into."""
        return self.fits[0] if len(self.fits) == 1 else self.kind

    @property
    def leaves(self) -> Tuple[float, float]:
        """Where the cable leaves the plug: ``(aside, behind)``, along the port's
        +Y and +Z from the mating face."""
        if self.elbow:
            return (self.elbow, self.depth - self.height / 2.0)
        return (0.0, self.depth)


_JST = {
    # series: pitch, plug height, plug depth, extra width, housing / crimp PN
    "ph": (2.0, 4.5, 6.0, 3.9, "PHR-{n}", "SPH-002T-P0.5S"),
    "xh": (2.5, 5.75, 9.8, 4.9, "XHP-{n}", "SXH-001T-P0.6"),
    "sh": (1.0, 2.9, 4.25, 3.0, "SHR-{n:02d}V-S-B", "SSH-003T-P0.2-H"),
    # EHR-3: 9.5 x 3.8 x 7.1 mm in distributors' tables
    "eh": (2.5, 3.8, 7.1, 4.5, "EHR-{n}", "SEH-001T-P0.6"),
    "gh": (1.25, 3.6, 4.3, 3.0, "GHR-{n:02d}V-S", "SSHB-002T-P0.2"),
}

#: plugs measured from the maker's drawing, for cables drawn wire by wire
_DETAILED: Dict[str, PlugSpec] = {
    "feetech-3p": PlugSpec(
        "feetech-3p",
        "Feetech bus servo plug, Molex 5264 3P 2.5 mm",
        9.9,
        4.1,
        1.8,
        3,
        2.5,
        housing_pn="50-37-5033",
        crimp_pn="5263",
        crimps=3,
        unit_cost=0.05,
        crimp_cost=0.02,
        src="Molex catalogue B-102 (5264-N): C 8.30, A 8.90, 3.30 / 3.90 thick, 8.00 + 1.00 long",
        insert=7.2,
    )
}

_FIXED: Dict[str, PlugSpec] = {
    p.kind: p
    for p in (
        PlugSpec(
            "feetech-3p",
            "Feetech bus servo plug 3P 2.5 mm",
            8.4,
            4.5,
            9.0,
            3,
            2.5,
            housing_pn="5264-03",
            crimp_pn="5263-T",
            crimps=3,
            unit_cost=0.05,
            crimp_cost=0.02,
            src="est. (Molex 5264-style)",
        ),
        PlugSpec(
            "xt30",
            "XT30U plug (solder cups)",
            10.2,
            5.2,
            15.0,
            2,
            5.0,
            housing_pn="AMASS-XT30U",
            crimps=0,
            color="#f1c40f",
            unit_cost=0.4,
            src="catalogue 10.2 x 5.2 mm; depth est.",
        ),
        PlugSpec(
            "xt60",
            "XT60 plug (solder cups)",
            15.8,
            8.2,
            16.0,
            2,
            7.2,
            housing_pn="AMASS-XT60",
            crimps=0,
            color="#f1c40f",
            unit_cost=0.5,
            src="catalogue 15.8 x 8.2 mm; depth est.",
        ),
        PlugSpec(
            "usb-c",
            "USB-C plug (moulded)",
            8.3,
            2.5,
            16.0,
            24,
            moulded=True,
            color="#202020",
            src="est.",
        ),
        PlugSpec(
            "usb-micro-b",
            "Micro-USB plug (moulded)",
            7.0,
            2.4,
            14.0,
            5,
            moulded=True,
            color="#202020",
            src="est.",
        ),
        PlugSpec(
            "usb-micro-b-solder",
            "Micro-USB plug, solder type, bare",
            7.0,
            3.0,
            9.0,
            5,
            housing_pn="USB-MICRO-B-PLUG-SOLDER",
            color="#26272a",
            fits=("usb-micro-b",),
            src="est.",
        ),
        PlugSpec(
            "usb-a",
            "USB-A plug (moulded)",
            12.0,
            4.5,
            26.0,
            4,
            moulded=True,
            color="#202020",
            src="est.",
        ),
        PlugSpec(
            "audio-3.5",
            "3.5 mm TRRS plug (moulded)",
            8.0,
            8.0,
            18.0,
            4,
            moulded=True,
            color="#202020",
            src="est. (moulded grip; the 14 mm pin inside the jack is not drawn)",
        ),
        PlugSpec(
            "barrel-5.5x2.1",
            "Barrel plug 5.5 x 2.1 mm",
            5.5,
            5.5,
            22.0,
            2,
            housing_pn="PLUG-5.5X2.1",
            crimps=0,
            color="#202020",
            unit_cost=0.3,
            src="est.",
        ),
        PlugSpec(
            "barrel-5.5x2.1-elbow",
            "Barrel plug 5.5 x 2.1 mm, elbow",
            9.0,
            9.0,
            14.0,
            2,
            housing_pn="PLUG-5.5X2.1-ELBOW",
            crimps=0,
            color="#202020",
            unit_cost=0.4,
            src="est.",
            fits=("barrel-5.5x2.1",),
            elbow=18.0,
        ),
        PlugSpec(
            "barrel-5.5x2.5",
            "Barrel plug 5.5 x 2.5 mm",
            5.5,
            5.5,
            22.0,
            2,
            housing_pn="PLUG-5.5X2.5",
            crimps=0,
            color="#202020",
            unit_cost=0.3,
            src="est.",
        ),
    )
}


#: fpc-<pins> port kinds (Raspberry Pi CSI sockets) and their pitch, mm.
FPC_PITCH = {15: 1.0, 22: 0.5}

#: Port kinds that take bare wire, not a plug: an End on one is soldered
#: or screwed (connector="auto" resolves to no plug).
BARE_KINDS = frozenset(
    {"wire-pair", "solder-pads", "screw-terminal", "solder", "solder-tab"}
)

#: How an end without a plug is finished. ``solder``: a joint on the pad under
#: heat shrink; ``ferrule``: a crimped sleeve in a screw or clamp terminal;
#: ``splice``: joined to other wires under heat shrink; ``attached``: the lead
#: comes out of the device as sold, so there is nothing to make.
FINISHES = ("solder", "ferrule", "splice", "attached")
#: The finish an end on a bare-wire port gets when it does not say.
PORT_FINISH = {
    "screw-terminal": "ferrule",
    "wire-pair": "ferrule",
    "solder-pads": "solder",
    "solder": "solder",
    "solder-tab": "solder",
}


def plug(kind: str, detail: bool = False) -> PlugSpec:
    """The cable-side connector for a device port of ``kind``.

    Families: ``jst-(ph|xh|sh|gh|eh)-<n>``, ``dupont-<n>`` (1 x n, 2.54 mm, on
    header pins), ``dupont-2x<n>`` (two rows, see ``Harness.housing``),
    ``dupont-m-<n>`` (the pin end of a jumper wire, pushed into a socket or a
    plug of 2.5 mm pitch),
    ``ffc-<pins>-<pitch>`` (the cable's own stiffened end), plus the fixed
    kinds in :data:`PLUG_KINDS`. ``detail``: the plug of a cable drawn wire by
    wire, measured from the maker's drawing where there is one.
    """
    k = str(kind).strip().lower()
    if detail and k in _DETAILED:
        return _DETAILED[k]
    if k in _FIXED:
        return _FIXED[k]
    m = re.fullmatch(r"fpc-(\d+)", k)
    if m:  # board-side name of a camera FFC socket: the stiffened cable end
        n = int(m.group(1))
        if n not in FPC_PITCH:
            raise UnknownConnector(
                f"no standard pitch for {k!r}; use ffc-{n}-<pitch> (pitches known for {sorted(FPC_PITCH)})"
            )
        return dataclasses.replace(plug(f"ffc-{n}-{FPC_PITCH[n]:g}"), kind=k)
    m = re.fullmatch(r"jst-(ph|xh|sh|gh|eh)-(\d+)", k)
    if m:
        series, n = m.group(1), int(m.group(2))
        pitch, h, d, extra, hpn, cpn = _JST[series]
        return PlugSpec(
            k,
            f"JST {series.upper()} {n}P housing",
            (n - 1) * pitch + extra,
            h,
            d,
            n,
            pitch,
            housing_pn=hpn.format(n=n),
            crimp_pn=cpn,
            crimps=n,
            unit_cost=0.05,
            crimp_cost=0.02,
            src="est. (JST catalogue pitch)",
        )
    m = re.fullmatch(r"dupont-(\d+)", k)
    if m:
        n = int(m.group(1))
        return PlugSpec(
            k,
            f"Dupont 2.54 mm 1x{n} housing",
            n * 2.54,
            2.54,
            14.0,
            n,
            2.54,
            housing_pn=f"DUPONT-1X{n}",
            crimp_pn="DUPONT-F-CRIMP",
            crimps=n,
            mates="header",
            color="#1b1b1b",
            unit_cost=0.03,
            crimp_cost=0.01,
            src="est.",
        )
    m = re.fullmatch(r"dupont-2x(\d+)", k)
    if m:
        n = int(m.group(1))
        return PlugSpec(
            k,
            f"Dupont 2.54 mm 2x{n} housing",
            n * 2.54,
            5.08,
            14.0,
            2 * n,
            2.54,
            housing_pn=f"DUPONT-2X{n}",
            crimp_pn="DUPONT-F-CRIMP",
            crimps=2 * n,
            mates="header",
            color="#1b1b1b",
            unit_cost=0.6,
            crimp_cost=0.01,
            src="est.",
            rows=2,
        )
    m = re.fullmatch(r"dupont-m-(\d+)", k)
    if m:
        n = int(m.group(1))
        return PlugSpec(
            k,
            f"Jumper wire pin end 1x{n}",
            n * 2.54,
            2.54,
            14.0,
            n,
            2.54,
            moulded=True,
            color="#1b1b1b",
            fits=tuple(f"{s}-{n}" for s in ("jst-xh", "jst-eh"))
            + (("feetech-3p",) if n == 3 else ()),
            src="est.",
        )
    m = re.fullmatch(r"ffc-(\d+)-(\d+(?:\.\d+)?)", k)
    if m:
        n, pitch = int(m.group(1)), float(m.group(2))
        w = n * pitch + 1.0
        return PlugSpec(
            k,
            f"FFC {n}P {pitch:g} mm stiffened end",
            w,
            0.6,
            5.0,
            n,
            pitch,
            moulded=True,
            color="#2a6fb0",
            src="est.",
        )
    raise UnknownConnector(
        f"unknown cable connector kind {kind!r}; known: {sorted(_FIXED)} + jst-(ph|xh|sh|gh|eh)-<n>, "
        "dupont-<n>, dupont-2x<n>, dupont-m-<n>, ffc-<pins>-<pitch>; an end with no plug says how it is "
        "finished: End(connector=None, finish='solder')"
    )


def register_plug(spec: PlugSpec) -> PlugSpec:
    """Add a maker's plug to the table :func:`plug` reads and return it. The
    same spec may be registered again; another one under its kind may not."""
    known = _FIXED.setdefault(spec.kind, spec)
    if known != spec:
        raise UnknownConnector(f"plug kind {spec.kind!r} is already another connector")
    return spec


PLUG_KINDS: Tuple[str, ...] = tuple(sorted(_FIXED))

__all__ = [
    "BARE_KINDS",
    "FINISHES",
    "FPC_PITCH",
    "PLUG_KINDS",
    "PORT_FINISH",
    "PlugSpec",
    "SECTIONS",
    "Section",
    "Wire",
    "wired",
    "bundle_section",
    "awg_area",
    "awg_diameter",
    "custom_round",
    "plug",
    "register_plug",
    "section",
]
