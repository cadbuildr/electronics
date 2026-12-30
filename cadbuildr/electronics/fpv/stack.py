"""FPV flight stacks: a flight controller over a 4-in-1 ESC on rubber
grommets, with the low-ESR capacitor and XT60 pigtail on the ESC's battery
pads. Modelled after real SKUs (:data:`STACKS`).

Figures carry keys of the published sources (``[Sn]``). Chip
packages use their JEDEC / datasheet bodies; where a maker does not publish
a figure (board thickness, component layout, grommet flange) the value is a
named ``*_EST`` with the reason.

Stack frame: ``z = 0`` is the surface the stack sits on (the frame's
middle plate), the four mounting holes on a ``mount`` x ``mount`` square
around the origin, +X forward (the ESC's battery pads on the -X edge, the
motor pads at the four corners), the FC's USB-C on the +Y edge.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

from cadbuildr.foundation import Assembly, Part, make_anchor
from cadbuildr.foundation.interfaces import PlaneFace
from cadbuildr.foundation.library import OneOf
from cadbuildr.stdlib.choices import pick

from .._library import assembly, part
from ..power import PowerConnector
from ._geom import box, chamfered_rect, corners, cyl, grid, hole, poly

__all__ = [
    "CAPACITORS",
    "FlightStack",
    "Grommet",
    "LowEsrCapacitor",
    "PigtailLead",
    "STACKS",
    "StackBoardLayer",
    "StackHarness",
    "stack_levels",
]

PCB_BLACK = "#16171a"
IC_GREY = "#34373d"
PAD_GOLD = "#d6ab4c"
CONN_WHITE = "#ebe5d6"
CERAMIC = "#b48a58"
USB_STEEL = "#c7cbd1"
GROMMET = "#c43a2f"
#: battery pads / pigtail leads either side of the capacitor (drawn)
PAD_Y = 7.0
NYLON_BLACK = "#1b1b1b"
LEAD_RED = "#c62828"
LEAD_BLACK = "#141414"
CAP_SLEEVE = "#1e2a3a"
CAP_TOP = "#c9cdd3"

#: Stacks: board sizes, stack height, mount pattern and hole [S96][S97];
#: the chips the boards carry [S96]. ``*_EST`` = drawn, not published.
STACKS: Dict[str, Dict] = {
    "speedybee-f405-v4-55a": dict(
        name="SpeedyBee F405 V4 + BLS 55A 4-in-1 (30x30)",
        fc=(41.6, 39.4),  # FC 41.6 x 39.4 x 7.8 [S96]
        fc_h=7.8,
        esc=(45.6, 44.0),  # ESC 45.6 x 44 x 8 [S97]
        esc_h=8.0,
        stack_h=18.3,  # 45.6 x 44 x 18.3 assembled [S97]
        mount=30.5,  # 30.5 x 30.5, 4 mm holes, M3 with grommets [S96][S41]
        hole_d=4.0,
        screw="M3",
        mcu="STM32F405 (LQFP64 10 x 10 x 1.4)",  # [S96], JEDEC MS-026
        gyro="ICM-42688-P (LGA 2.5 x 3 x 0.91)",  # [S96], TDK datasheet
        esc_amps=55,  # [S97]
        pcb_t_EST=1.6,  # common FR4 thickness; not published
        grommet_EST=(7.0, 1.5),  # flange OD, flange height (not published)
        capacitor="panasonic-eeu-fr1h471",
        lead_awg=12,  # XT60 is a 12 AWG connector [battery map S88]
        lead_d_EST=3.6,  # 12 AWG silicone OD
    ),
}

#: Low-ESR capacitors for the battery pads: can size [S105].
CAPACITORS: Dict[str, Dict] = {
    "panasonic-eeu-fr1h471": dict(
        name="Panasonic FR 470 uF 50 V", d=12.5, l=20.0, pitch=5.0
    ),  # [S105]
}


def stack_spec(sku: str) -> Dict:
    if sku not in STACKS:
        raise KeyError(f"Unknown flight stack {sku!r}; known: {sorted(STACKS)}")
    return dict(STACKS[sku], sku=sku)


def stack_levels(sku: str) -> Dict[str, float]:
    """Z levels of the stack (stack frame), derived from the published
    stack height and FC envelope [S96][S97] and the drawn grommet / board
    thicknesses: ``esc_bot``/``esc_top`` (ESC PCB), ``fc_bot``/``fc_top``
    (FC PCB), ``nut`` (top of the FC's grommet: where the nut sits) and
    ``top`` (tallest FC component = ``stack_h``)."""
    s = stack_spec(sku)
    t = s["pcb_t_EST"]
    fl = s["grommet_EST"][1]
    esc_bot = fl
    fc_top = s["stack_h"] - (s["fc_h"] - fl - t)
    return dict(
        esc_bot=esc_bot,
        esc_top=esc_bot + t,
        fc_bot=fc_top - t,
        fc_top=fc_top,
        nut=fc_top + fl,
        top=s["stack_h"],
    )


# --------------------------------------------------------------------------- #
# Board layers: one part per colour (PCB, chips, pads, connectors, passives)
# --------------------------------------------------------------------------- #

_LAYERS = ["pcb", "ics", "pads", "connectors", "passives", "usb"]


def _fc_layout() -> Dict[str, List[Tuple]]:
    """FC top-side parts (cx, cy, w, d, h), board-local. Positions drawn
    from product photos (``_EST``); chip bodies from their datasheets."""
    return dict(
        ics=[
            (0.0, 0.0, 10.0, 10.0, 1.4),  # STM32F405 LQFP64 body
            (-1.0, -10.5, 3.0, 2.5, 0.91),  # ICM-42688-P
            (11.0, -9.0, 2.5, 2.0, 1.0),  # barometer (LGA)
            (-11.5, 8.5, 8.0, 6.0, 0.8),  # blackbox flash (WSON-8)
            (11.0, 8.5, 5.0, 5.0, 0.9),  # Bluetooth SoC (QFN)
            (-12.5, -5.0, 3.0, 3.0, 1.1),  # 5 V / 9 V regulators (SOT-23-6)
            (-12.5, -10.5, 3.0, 3.0, 1.1),
            (6.5, 0.0, 4.0, 4.0, 0.8),  # OSD chip (AT7456E, QFN)
        ],
        pads=[(x, 17.2, 1.6, 2.6, 0.06) for x in (-13.5, -10.5, -7.5, -4.5)]
        + [(x, -17.2, 1.6, 2.6, 0.06) for x in (-7.5, -4.5, -1.5, 1.5, 4.5, 7.5)]
        + [(18.3, y, 2.6, 1.6, 0.06) for y in (-6.0, -3.0, 0.0, 3.0, 6.0)],
        connectors=[
            (-16.0, 0.0, 3.0, 10.0, 4.25),  # JST SH 8-pin to the ESC
            (14.5, -12.0, 4.25, 3.0, 4.25),  # JST SH 4-pin (DJI / VTX)
        ],
        passives=[(x, y, 1.0, 0.5, 0.5) for x, y in grid(6, 2, 1.7, 13.0)]
        + [(x, 4.0, 1.6, 0.8, 0.8) for x in (-6.0, -4.0)],
        usb=[(7.0, 16.3, 8.94, 7.35, 3.2)],  # USB-C receptacle (USB-IF)
    )


def _esc_layout() -> Dict[str, List[Tuple]]:
    """ESC top-side parts (cx, cy, w, d, h): per corner 6 MOSFETs
    (PDFN 3.3 x 3.3), a gate driver (QFN 4 x 4) and an MCU (QFN-20 3 x 3)."""
    ics: List[Tuple] = []
    pads: List[Tuple] = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * 12.5, sy * 10.5
            for i, (x, y) in enumerate(grid(3, 2, 4.0, 4.2, cx, cy)):
                ics.append((x, y, 3.3, 3.3, 1.0))
            ics.append((sx * 4.0, sy * 10.5, 4.0, 4.0, 0.9))  # gate driver
            ics.append((sx * 4.5, sy * 4.5, 3.0, 3.0, 0.9))  # EFM8 MCU
            # three motor pads at the corner, on the side edge
            for k in range(3):
                pads.append((sx * (17.5 - 3.4 * k), sy * 20.2, 2.4, 3.6, 0.08))
    # battery pads on the -X edge, the current shunt beside them
    pads += [(-20.0, PAD_Y, 5.0, 6.0, 0.1), (-20.0, -PAD_Y, 5.0, 6.0, 0.1)]
    ics.append((-15.0, 0.0, 3.2, 6.3, 0.7))  # 2512 shunt
    return dict(
        ics=ics,
        pads=pads,
        connectors=[(16.5, 0.0, 3.0, 10.0, 4.25)],  # JST SH 8-pin to the FC
        passives=[(x, y, 2.0, 1.25, 1.25) for x, y in grid(2, 6, 3.0, 2.6)]
        + [(x, 0.0, 3.2, 1.6, 1.6) for x in (-9.0, 9.0)],
        usb=[],
    )


@part(category="FPV/Stack internals", name="Stack board layer")
class StackBoardLayer(Part):
    """One colour layer of a stack board: the black PCB (outline, mounting
    holes), its chips, gold solder pads, white JST-SH connectors, ceramic
    passives or the USB-C shell. Board-local: PCB underside on ``z = 0``.

    Example::

        from cadbuildr.electronics.fpv import StackBoardLayer

        StackBoardLayer(
            sku="speedybee-f405-v4-55a",
            board="fc",
            layer="pcb",
        )

    Args:
        sku: :data:`STACKS` key.
        board: ``fc`` or ``esc``.
        layer: one of ``pcb``, ``ics``, ``pads``, ``connectors``,
            ``passives``, ``usb``.
    """

    def __init__(
        self,
        sku: OneOf[list(STACKS)] = "speedybee-f405-v4-55a",
        board: OneOf[["fc", "esc"]] = "fc",
        layer: OneOf[_LAYERS] = "pcb",
    ):
        board = pick("board", board, ["fc", "esc"])
        layer = pick("layer", layer, _LAYERS)
        s = stack_spec(sku)
        if board not in ("fc", "esc") or layer not in _LAYERS:
            raise KeyError(f"board {board!r} / layer {layer!r}: see the docstring")
        w, d = s[board]
        t = s["pcb_t_EST"]
        if layer == "pcb":
            poly(self, chamfered_rect(w, d, 3.0), 0.0, t)
            for x, y in corners(s["mount"]):
                hole(self, x, y, s["hole_d"], 0.0, t)
            self.paint(PCB_BLACK)
        else:
            items = (_fc_layout() if board == "fc" else _esc_layout())[layer]
            if not items:
                raise KeyError(f"{board} has no {layer} layer")
            for cx, cy, iw, idd, ih in items:
                box(self, cx, cy, iw, idd, t - 0.01, t + ih)
            self.paint(
                {
                    "ics": IC_GREY,
                    "pads": PAD_GOLD,
                    "connectors": CONN_WHITE,
                    "passives": CERAMIC,
                    "usb": USB_STEEL,
                }[layer]
            )
        self.board, self.layer = board, layer


@part(category="FPV/Stack internals", name="Rubber grommet")
class Grommet(Part):
    """Silicone soft-mount grommet in a board's 4 mm hole: two flanges and
    the waist through the PCB, bored for an M3 screw. ``z = 0`` the lower
    flange's underside.

    Example::

        from cadbuildr.electronics.fpv import Grommet

        Grommet(sku="speedybee-f405-v4-55a")

    Args:
        sku: flight stack model (a key of ``STACKS``).
    """

    def __init__(
        self,
        sku: OneOf[list(STACKS)] = "speedybee-f405-v4-55a",
    ):
        s = stack_spec(sku)
        od, fl = s["grommet_EST"]
        t = s["pcb_t_EST"]
        cyl(self, 0, 0, od, 0.0, fl)
        cyl(self, 0, 0, s["hole_d"] - 0.1, fl - 0.01, fl + t + 0.01)
        cyl(self, 0, 0, od, fl + t, 2 * fl + t)
        hole(self, 0, 0, 3.2, 0.0, 2 * fl + t)
        self.paint(GROMMET)


@part(category="FPV/Stack internals", name="ESC-FC harness")
class StackHarness(Part):
    """The 8-wire JST-SH harness from the ESC's connector up to the FC's.

    Example::

        from cadbuildr.electronics.fpv.stack import StackHarness

        StackHarness(z0=7.0, z1=15.0)

    Args:
        z0: height of its lower end (mm).
        z1: height of its upper end (mm).
    """

    def __init__(self, z0: float = 7.0, z1: float = 15.0):
        for i in range(8):
            cyl(self, 0.0, -3.5 + i * 1.0, 0.8, z0, z1)
        self.paint("#3a3a3a")


@part(category="FPV/Stack internals", name="Low-ESR capacitor")
class LowEsrCapacitor(Part):
    """Radial electrolytic on the battery pads (:data:`CAPACITORS`): sleeve
    body along +Z from ``z = 0`` (the lead end) and its two legs below.

    Example::

        from cadbuildr.electronics.fpv import LowEsrCapacitor

        LowEsrCapacitor(model="panasonic-eeu-fr1h471")

    Interfaces (default inputs, mm): ``top`` PlaneFace at (0, 0, 19.5), facing
    +Z.

    Args:
        model: capacitor model (a key of ``CAPACITORS``).
    """

    def __init__(self, model: OneOf[list(CAPACITORS)] = "panasonic-eeu-fr1h471"):
        model = pick("model", model, CAPACITORS)
        c = CAPACITORS[model]
        cyl(self, 0, 0, c["d"], 0.0, c["l"] - 0.5)
        for y in (-c["pitch"] / 2, c["pitch"] / 2):
            cyl(self, 0, y, 0.8, -4.0, 0.01)
        self.paint(CAP_SLEEVE)
        self.add_interface(
            PlaneFace(name="cap_top"),
            self.add_anchor(make_anchor("top", (0.0, 0.0, c["l"] - 0.5))),
        )
        self.model, self.size = model, (c["d"], c["l"])


@part(category="FPV/Stack internals", name="Capacitor top")
class CapacitorTop(Part):
    """The aluminium can end with its vent cross (the silver disc you see).

    Example::

        from cadbuildr.electronics.fpv.stack import CapacitorTop

        CapacitorTop(model="panasonic-eeu-fr1h471")

    Interfaces (default inputs, mm): ``bottom`` PlaneFace at (0, 0, 0), facing
    -Z.

    Args:
        model: capacitor model (a key of ``CAPACITORS``).
    """

    def __init__(self, model: OneOf[list(CAPACITORS)] = "panasonic-eeu-fr1h471"):
        model = pick("model", model, CAPACITORS)
        c = CAPACITORS[model]
        cyl(self, 0, 0, c["d"] - 0.6, 0.0, 0.5)
        box(self, 0, 0, c["d"] * 0.6, 0.6, 0.3, 0.51, cut=True)
        box(self, 0, 0, 0.6, c["d"] * 0.6, 0.3, 0.51, cut=True)
        self.paint(CAP_TOP)
        self.add_interface(
            PlaneFace(name="cap_top"),
            self.add_anchor(make_anchor("bottom", (0.0, 0.0, 0.0), z_down=True)),
        )


@part(category="FPV/Stack internals", name="Pigtail lead")
class PigtailLead(Part):
    """One battery lead: from the ESC pad back along -X by ``run``, then up
    (or down) by ``rise`` to the XT60. Round silicone wire, ``d`` OD.
    Origin on the pad end; anchor ``end`` (+Z along the riser) where the
    connector's back goes.

    Example::

        from cadbuildr.electronics.fpv import PigtailLead

        PigtailLead(run=40.0, rise=10.0, d=3.6)

    Args:
        run: horizontal run toward -X (mm).
        rise: vertical riser at the run's end (+ up, - down) (mm).
        d: wire outside diameter (mm).
        color: insulation colour (``red`` / ``black``).
    """

    def __init__(
        self,
        run: float = 40.0,
        rise: float = 10.0,
        d: float = 3.6,
        color: OneOf[["red", "black"]] = "red",
    ):
        # yz sketches extrude along +X over [start, end]
        color = pick("color", color, ["red", "black"])
        cyl(self, 0.0, 0.0, d, -run - d / 2, 0.0, plane="yz")
        z0, z1 = sorted((0.0, float(rise)))
        cyl(self, -run, 0.0, d, z0 - d / 2, z1)
        self.paint(LEAD_RED if color == "red" else LEAD_BLACK)
        up = 1.0 if rise >= 0 else -1.0
        self.add_interface(
            PlaneFace(name="lead_end"),
            self.add_anchor(
                make_anchor(
                    "end",
                    (-run, 0.0, float(rise)),
                    z_axis=(0.0, 0.0, up),
                    x_axis=(1.0, 0.0, 0.0),
                )
            ),
        )


def connector_back(conn: PowerConnector) -> None:
    """Give a :class:`~cadbuildr.electronics.power.PowerConnector` a ``back``
    face (the cable side, -Y) so a lead's ``end`` can carry it."""
    W, L, H = conn.size
    conn.add_interface(
        PlaneFace(name="lead_end"),
        conn.add_anchor(
            make_anchor(
                "back",
                (0.0, -L / 2, H / 2),
                z_axis=(0.0, -1.0, 0.0),
                x_axis=(1.0, 0.0, 0.0),
            )
        ),
    )


@assembly(
    category="FPV",
    name="FC / ESC stack (real SKU)",
    configurations={"SpeedyBee F405 V4 55A": dict(sku="speedybee-f405-v4-55a")},
)
class FlightStack(Assembly):
    """A 30.5 mm flight stack (:data:`STACKS`): 4-in-1 ESC and flight
    controller, each in four silicone grommets, nylon M3 nuts on top, the
    ESC-FC harness, the low-ESR capacitor on the battery pads and the XT60
    pigtail (two 12 AWG leads, then the connector).

    The M3 stack screws come up from under the frame, so they belong to
    the frame build; :attr:`screw_top` is the height they must reach.

    Example::

        from cadbuildr.electronics.fpv import FlightStack

        FlightStack(sku="speedybee-f405-v4-55a")

    Interfaces (default inputs, mm): ``bottom`` PlaneFace at (0, 0, 0), facing
    -Z; ``xt60`` PlaneFace at (-50, 0, 36.6), facing +Z.

    Args:
        sku: :data:`STACKS` key.
        pigtail_run: lead run back from the battery pads (from the pad, -X)
            (mm).
        pigtail_rise: riser at the run's end, + up (to the XT60's back) (mm).
    """

    def __init__(
        self,
        sku: OneOf[list(STACKS)] = "speedybee-f405-v4-55a",
        pigtail_run: float = 30.0,
        pigtail_rise: float = 10.0,
    ):
        from cadbuildr.stdlib.fasteners.nuts.iso_nuts_part import ISO4032Nut

        s = stack_spec(sku)
        lv = stack_levels(sku)
        anchor_part = StackBoardLayer(sku, "esc", "pcb")
        self.ground(anchor_part, at=(0.0, 0.0, lv["esc_bot"]))
        for layer in ("ics", "pads", "connectors", "passives"):
            self.ground(StackBoardLayer(sku, "esc", layer), at=(0, 0, lv["esc_bot"]))
        for layer in _LAYERS:
            self.ground(StackBoardLayer(sku, "fc", layer), at=(0, 0, lv["fc_bot"]))
        for x, y in corners(s["mount"]):
            self.ground(Grommet(sku), at=(x, y, 0.0))
            self.ground(Grommet(sku), at=(x, y, lv["fc_bot"] - s["grommet_EST"][1]))
            nut = ISO4032Nut(s["screw"], with_thread=False)
            nut.paint(NYLON_BLACK)
            self.ground(nut, at=(x, y, lv["nut"]))
            spacer = ISO4032Nut(s["screw"], with_thread=False)  # nylon spacer nut
            spacer.paint(NYLON_BLACK)
            self.ground(spacer, at=(x, y, lv["esc_top"] + s["grommet_EST"][1]))
        self.ground(
            StackHarness(lv["esc_top"] + 4.0, lv["fc_bot"]), at=(-16.5, 0.0, 0.0)
        )
        # battery pads: the capacitor lies back along -X, the two leads run
        # back and rise to the XT60
        pad_x = -20.0
        pad_z = lv["esc_top"] + 0.1
        cap = LowEsrCapacitor(s["capacitor"])
        c = CAPACITORS[s["capacitor"]]
        # the can lies between the two leads, its legs on the pads
        self.ground(
            cap,
            at=(pad_x - 3.0, 0.0, pad_z + c["d"] / 2 + 1.0),
            z_axis=(-1.0, 0.0, 0.0),
            x_axis=(0.0, 0.0, 1.0),
        )
        top = CapacitorTop(s["capacitor"])
        self.connect(top.interface("bottom"), cap.interface("top"))
        d = s["lead_d_EST"]
        leads = []
        for y, col in ((PAD_Y, "red"), (-PAD_Y, "black")):
            lead = PigtailLead(pigtail_run, pigtail_rise, d, col)
            self.ground(lead, at=(pad_x, y, pad_z + d / 2))
            leads.append(lead)
        xt = PowerConnector("XT60")
        connector_back(xt)
        # the connector sits on the pair of risers: centre between the leads
        hub = leads[0]
        hub.add_interface(
            PlaneFace(name="lead_end"),
            hub.add_anchor(
                make_anchor(
                    "pair_end",
                    (-pigtail_run, -PAD_Y, pigtail_rise),
                    z_axis=(0.0, 0.0, 1.0 if pigtail_rise >= 0 else -1.0),
                    x_axis=(0.0, 1.0, 0.0),
                )
            ),
        )
        self.connect(xt.interface("back"), hub.interface("pair_end"))
        base = anchor_part.add_anchor(
            make_anchor("bottom", (0.0, 0.0, -lv["esc_bot"]), z_down=True)
        )
        anchor_part.add_interface(PlaneFace(name="stack"), base)
        self.expose(anchor_part.interface("bottom"), "bottom")
        self.expose(xt.interface("mate"), "xt60")
        self.sku, self.spec, self.levels = sku, s, lv
        #: battery-pad lead start (stack frame): x, z of the leads' axis
        self.pad_lead = (pad_x, pad_z + d / 2)
        self.name_ = s["name"]
        #: top of the nylon nut the stack screws must reach
        self.screw_top = lv["nut"] + 2.4  # ISO 4032 M3 m = 2.4
        self.xt60 = xt
