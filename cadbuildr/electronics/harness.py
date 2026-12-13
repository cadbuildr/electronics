"""Wiring harnesses as real CAD: connectors, routed cables, cut list, BOM and design checks.

A :class:`Harness` is a set of :class:`Segment`s. Each segment is one cable run from a connector
(:class:`End`) to another, through :class:`Via` waypoints — every waypoint is tagged with the
robot/product **link** that carries it (rest-pose world coordinates, mm). The centre line is a
polyline whose corners are filleted with the cable's bend radius, then swept:

- round bundles: ``Sweep(Circle, Spline3D)``; flat ribbons (FFC): ``Sweep(Rectangle, Spline3D)``
  (the kernel sweeps Spline3D paths with a rotation-minimising frame — no twist flips).

Where consecutive waypoints belong to different links the cable **crosses a joint**: the free
span is split at its middle, each half owned by its link, so posing the robot moves each half
with its link. :class:`ServiceLoop` generates the slack loop for such a crossing (a coil around
the joint axis — the length-neutral way to cross a revolute joint).

Checks (plain dicts like :func:`cadbuildr.electronics.power.power_budget`; wrap with
your review layer, e.g. ``cadbuildr.motion`` Findings; HRN-002/007 need the ``harness-checks`` extra):

HRN-001 error  bend radius below 70 % of the cable's minimum (6×OD flexing across a joint, 4×OD static;
               OD of one wire for loose bundles); warn below the minimum
HRN-002 error  cable centre line passes through a solid part (warn: jacket grazes a part)
HRN-003 error  a joint's range stretches the free span (warn: crossing without a service loop)
HRN-004 error  conductor current above the wire's ampacity or the connector contact rating
HRN-005 info   unverified connector/cable dimensions (datasheet follow-ups)
HRN-006 error  two cables interpenetrate at rest (shared splice/board ends exempt near the end)
HRN-007 error  over a joint's range: a cable runs into a part, or two cables collide
HRN-008 error  a cable leaves its link's declared envelope (fairing inner volume, joint arc)
HRN-009 error  kernel-invalid sweep: a bend tighter than 1.5 × the profile radius, or a piece shorter than 1.5 × Ø
               (enforced when the path is built: corners that can't fit are merged; this check proves it)
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Iterable, Mapping, Sequence

import numpy as np

from cadbuildr.foundation import (
    Box,
    Circle,
    Part,
    Point,
    Point3D,
    Rectangle,
    Sketch,
    Spline3D,
    Sweep,
    make_anchor,
)

from cadbuildr.electronics.power import AWG_AMPACITY, PowerNetwork

# ------------------------------------------------------------------------------- wire data
# conductor area (mm², ASTM B258) and typical OD of silicone-insulated stranded hook-up wire
WIRE_AREA = {
    30: 0.0509,
    28: 0.0810,
    26: 0.129,
    24: 0.205,
    22: 0.326,
    20: 0.518,
    18: 0.823,
    16: 1.31,
    14: 2.08,
    12: 3.31,
}
WIRE_OD = {
    30: 0.8,
    28: 1.0,
    26: 1.2,
    24: 1.4,
    22: 1.6,
    20: 1.8,
    18: 2.1,
    16: 2.5,
    14: 3.2,
    12: 3.8,
}
AMPACITY = {
    30: 0.86,
    28: 1.4,
    **AWG_AMPACITY,
}  # chassis wiring, short runs (power.py table + thin gauges)
CU_DENSITY, JACKET_DENSITY = 8.96e-3, 1.25e-3  # g/mm³ (copper; silicone rubber)
# circumscribed diameter of n equal round wires bundled (in units of one wire OD)
BUNDLE_FACTOR = {1: 1.0, 2: 2.0, 3: 2.155, 4: 2.414, 5: 2.701, 6: 3.0, 7: 3.0, 8: 3.304}
CUT_STEP = 5.0  # cut lengths round up to this, tolerance ± it


@dataclass(frozen=True)
class CableSpec:
    """A bundle of ``n`` round wires (or a flat ribbon when ``flat`` = (width, thickness))."""

    name: str
    n: int
    awg: int | None
    colors: tuple[str, ...] = ()
    flat: tuple[float, float] | None = None  # FFC ribbon (width, thickness) mm
    od: float | None = None  # override the bundle OD (e.g. a jacketed USB cable)
    mass_g_per_m: float | None = None  # override (jacketed cables)
    part_number: str = ""
    min_bend: float | None = None  # mm; default = factor × OD (see Segment)
    render_color: str = "#2b2b2b"
    jacketed: bool = (
        False  # loose/twisted wires bend individually: min bend from ONE wire's OD
    )

    @property
    def bundle_od(self) -> float:
        if self.od is not None:
            return self.od
        if self.flat is not None:
            return self.flat[1]
        return WIRE_OD[self.awg] * BUNDLE_FACTOR.get(self.n, math.sqrt(self.n) * 1.15)

    def g_per_m(self) -> float:
        if self.mass_g_per_m is not None:
            return self.mass_g_per_m
        if self.flat is not None:  # polyimide/PET + copper traces ≈ 1.6 g/cm³
            return self.flat[0] * self.flat[1] * 1.6e-3 * 1000
        a, od = WIRE_AREA[self.awg], WIRE_OD[self.awg]
        jacket = math.pi / 4 * od**2 - a / 0.85  # stranded fill ≈ 85 %
        return self.n * (a * CU_DENSITY + jacket * JACKET_DENSITY) * 1000

    def min_bend_radius(self, dynamic: bool) -> float:
        if self.min_bend is not None:
            return self.min_bend
        od = (
            self.bundle_od
            if (self.jacketed or self.flat is not None or self.awg is None)
            else WIRE_OD[self.awg]
        )
        return (6.0 if dynamic else 4.0) * od


def wires(
    n: int, awg: int, colors: Sequence[str] = (), name: str | None = None, **kw
) -> CableSpec:
    return CableSpec(name or f"{n}×{awg} AWG", n, awg, tuple(colors), **kw)


# ------------------------------------------------------------------------------ connectors
@dataclass(frozen=True)
class ConnectorSpec:
    """Cable-side connector housing. Local frame: mating face at z = 0 (it mates toward −Z),
    body to z = ``length``, wire exit at the back (+Z); width along X (pin row), thickness Y.
    """

    key: str
    part_number: str
    family: str
    positions: int
    pitch: float
    width: float
    thickness: float
    length: float
    terminal: str | None = None  # crimp contact PN (None = moulded / solder / FFC)
    awg_range: tuple[int, int] | None = None  # (thinnest, thickest)
    contact_a: float | None = None  # rated current per contact
    mass_g: float = 0.0
    terminal_mass_g: float = 0.0
    price_usd: float | None = None
    source: str = ""
    verify: tuple[str, ...] = ()
    color: str = "#f2efe6"
    exit_local: tuple[float, float, float] | None = (
        None  # right-angle plugs: wire exit point (local)
    )
    exit_axis_local: tuple[float, float, float] | None = (
        None  # ... and direction (local)
    )


_EH = "https://www.jst-mfg.com/product/pdf/eng/eEH.pdf"
_PH = "https://www.jst-mfg.com/product/pdf/eng/ePH.pdf"


def _eh(n):  # JST EH: B = 2.5·n + 2.0, 3.8 thick, 6.5 long (EHR-n housing table)
    return ConnectorSpec(
        f"jst_ehr_{n}",
        f"JST EHR-{n}",
        "JST EH",
        n,
        2.5,
        2.5 * n + 2.0,
        3.8,
        6.5,
        "JST SEH-001T-P0.6",
        (30, 22),
        3.0,
        0.1 * n,
        0.03,
        0.05,
        _EH,
        ("housing mass",),
    )


def _ph(n):  # JST PH: B = 2.0·n + 1.8, 4.5 thick, 6.85 long (PHR-n housing table)
    return ConnectorSpec(
        f"jst_phr_{n}",
        f"JST PHR-{n}",
        "JST PH",
        n,
        2.0,
        2.0 * n + 1.8,
        4.5,
        6.85,
        "JST SPH-002T-P0.5S",
        (30, 24),
        2.0,
        0.08 * n,
        0.02,
        0.04,
        _PH,
        ("housing mass",),
    )


CONNECTORS: dict[str, ConnectorSpec] = {
    c.key: c
    for c in [
        _eh(2),
        _eh(3),
        _eh(4),
        _ph(2),
        _ph(10),
        _ph(3),
        _ph(4),
        ConnectorSpec(
            "jst_zhr_4",
            "JST ZHR-4 (e.g. USB camera header)",
            "JST ZH",
            4,
            1.5,
            7.5,  # B = 1.5·(n − 1) + 3.0 (ZHR housing table)
            3.0,
            6.0,
            "JST SZH-002T-P0.5",
            (32, 26),
            1.0,
            0.05,
            0.01,
            0.06,
            "https://www.jst-mfg.com/product/pdf/eng/eZH.pdf",
            ("width/thickness/length", "mass"),
        ),
        ConnectorSpec(
            "jst_shr_4",
            "JST SHR-04V-S (Qwiic / STEMMA QT)",
            "JST SH",
            4,
            1.0,
            6.0,
            2.95,
            4.25,
            "JST SSH-003T-P0.2",
            (32, 28),
            1.0,
            0.05,
            0.01,
            0.06,
            "https://www.jst-mfg.com/product/pdf/eng/eSH.pdf",
            ("width/thickness/length", "mass"),
        ),
        ConnectorSpec(
            "xt30_m",
            "AMASS XT30U-M",
            "XT30",
            2,
            5.0,
            10.2,
            5.1,
            15.5,
            None,
            (18, 14),
            15.0,
            1.0,
            0,
            0.5,
            "AMASS XT30U datasheet (china-amass.com)",
            ("body dims vs AMASS drawing", "mass", "source URL"),
            "#e2c400",
        ),
        ConnectorSpec(
            "xt30_f",
            "AMASS XT30U-F",
            "XT30",
            2,
            5.0,
            10.2,
            5.1,
            15.5,
            None,
            (18, 14),
            15.0,
            1.0,
            0,
            0.5,
            "AMASS XT30U datasheet (china-amass.com)",
            ("body dims vs AMASS drawing", "mass", "source URL"),
            "#e2c400",
        ),
        ConnectorSpec(
            "picoblade_2",
            "Molex PicoBlade 51021-0200",
            "Molex PicoBlade",
            2,
            1.25,
            4.45,
            3.2,
            6.5,
            "Molex 50079-8000",
            (32, 26),
            1.0,
            0.05,
            0.01,
            0.1,
            "Molex 51021 sales drawing (molex.com)",
            ("width/thickness/length", "source URL"),
        ),
        ConnectorSpec(
            "dupont_1x4",
            "2.54 mm Dupont housing 1×4",
            "Dupont 2.54",
            4,
            2.54,
            10.16,
            2.54,
            14.0,
            "Dupont female crimp 2.54",
            (28, 22),
            3.0,
            0.2,
            0.05,
            0.05,
            "",
            ("generic housing — no single primary drawing",),
            "#222222",
        ),
        ConnectorSpec(
            "dupont_1x2",
            "2.54 mm Dupont housing 1×2",
            "Dupont 2.54",
            2,
            2.54,
            5.08,
            2.54,
            14.0,
            "Dupont female crimp 2.54",
            (28, 22),
            3.0,
            0.1,
            0.05,
            0.05,
            "",
            ("generic housing — no single primary drawing",),
            "#222222",
        ),
        # FFC ends: the ribbon itself is inserted into the ZIF socket; model the stiffener + contact zone
        ConnectorSpec(
            "ffc_15_1mm",
            "FFC end, 15-pin 1.0 mm (Pi camera side)",
            "FFC",
            15,
            1.0,
            16.0,
            0.3,
            4.0,
            None,
            None,
            0.5,
            0.0,
            source="https://www.raspberrypi.com/documentation/accessories/camera.html",
            verify=("ribbon width", "stiffener length"),
            color="#c07a2c",
        ),
        ConnectorSpec(
            "ffc_22_05mm",
            "FFC end, 22-pin 0.5 mm (Pi Zero side)",
            "FFC",
            22,
            0.5,
            11.5,
            0.3,
            4.0,
            None,
            None,
            0.5,
            0.0,
            source="https://www.raspberrypi.com/documentation/accessories/camera.html",
            verify=("ribbon width", "stiffener length"),
            color="#c07a2c",
        ),
        # 22→15 FFC adapter at a 15-pin camera (Camera Module 3): a small board with a 22-pin 0.5 mm ZIF for the
        # narrow ribbon and a 15-pin 1.0 mm stub into the camera's socket. Generic part — dims/mass unverified.
        ConnectorSpec(
            "ffc_adapter_22_15",
            "FFC adapter 22-pin 0.5 mm → 15-pin 1.0 mm (e.g. Arducam CSI 22-to-15 adapter)",
            "Adapter",
            22,
            0.5,
            17.0,
            2.5,
            10.0,
            None,
            None,
            0.5,
            0.8,
            price_usd=3.0,
            source="https://www.raspberrypi.com/documentation/accessories/camera.html (22-pin mini / 15-pin standard pinouts)",
            verify=("board width/length/thickness", "mass", "a sourced part number"),
            color="#1f5f2f",
        ),
        ConnectorSpec(
            "usb_micro_b",
            "USB micro-B plug, overmolded",
            "USB",
            5,
            0.65,
            10.5,
            6.0,
            18.0,
            None,
            None,
            1.8,
            2.0,
            source="https://www.usb.org/document-library/usb-20-specification",
            verify=("overmold envelope (vendor-specific)",),
            color="#1d1d1d",
        ),
        ConnectorSpec(
            "usb_micro_b_ra",
            "USB micro-B plug, right-angle overmold",
            "USB",
            5,
            0.65,
            10.5,
            6.0,
            11.0,
            None,
            None,
            1.8,
            2.0,
            source="https://www.usb.org/document-library/usb-20-specification",
            verify=("overmold envelope (vendor-specific)",),
            color="#1d1d1d",
            exit_local=(0.0, -3.0, 7.5),
            exit_axis_local=(0.0, -1.0, 0.0),
        ),
        ConnectorSpec(
            "in_splice",
            "(conductor joined in splice)",
            "Splice",
            1,
            0.0,
            0.2,
            0.2,
            0.2,
            None,
            None,
            None,
            0.0,
        ),
        ConnectorSpec(
            "usb_c",
            "USB Type-C plug, overmolded",
            "USB",
            24,
            0.5,
            12.0,
            6.5,
            20.0,
            None,
            None,
            3.0,
            2.5,
            source="https://www.usb.org/usb-type-c-cable-and-connector-specification",
            verify=("overmold envelope (vendor-specific)",),
            color="#1d1d1d",
        ),
        # non-connector terminations, modelled so the BOM / mass / clash checks see them
        ConnectorSpec(
            "solder",
            "solder joint (board pad)",
            "Solder",
            1,
            0.0,
            2.5,
            2.5,
            2.0,
            None,
            None,
            None,
            0.05,
            color="#c9c9c9",
        ),
        ConnectorSpec(
            "splice_3",
            "solder splice + heat-shrink, 3-way",
            "Splice",
            3,
            0.0,
            7.0,
            7.0,
            24.0,
            None,
            None,
            None,
            0.6,
            price_usd=0.2,
            color="#2b2b2b",
        ),
        ConnectorSpec(
            "rocker_kcd11",
            "KCD11 mini rocker switch 3 A/250 V (10 A/12 V DC)",
            "Switch",
            2,
            0.0,
            15.0,
            10.0,
            12.0,
            None,
            (24, 16),
            10.0,
            1.8,
            price_usd=0.3,
            source="https://www.ckswitches.com/",
            verify=("DC rating at 8.4 V / 15 A — likely undersized, see PWR",),
            color="#111111",
        ),
        # Panel toggle, 20 A @ 12 VDC: body 28.6 × 16.0, 29.2 deep behind the panel (incl. 6.3 mm QC tabs),
        # M12×0.75 bushing in a 12 mm hole. Local frame: panel face at z = 0, body to z = 29.2 (wire side).
        ConnectorSpec(
            "toggle_ta1",
            "Switch Components TA1-1A-DC-1 toggle, SPST 20 A/12 VDC",
            "Switch",
            2,
            0.0,
            28.6,
            16.0,
            29.2,
            "6.3 mm FASTON receptacle, 14 AWG (insulated)",
            (16, 12),
            20.0,
            12.0,
            terminal_mass_g=0.6,
            price_usd=4.38,
            source="http://www.switchcomp.com/switchcomp_ecommerce_tools/data_sheets/TA1-1A-DC-1.pdf",
            verify=("mass_g", "lever length outside the panel"),
            color="#1a1a1a",
        ),
    ]
}


def connector(key: str) -> ConnectorSpec:
    try:
        return CONNECTORS[key]
    except KeyError:
        raise KeyError(
            f"Unknown connector '{key}'. Known: {sorted(CONNECTORS)}"
        ) from None


class ConnectorPart(Part):
    """Housing envelope (z ∈ [0, length]) with anchors ``mate`` (mating face, −Z) and ``wire`` (exit, +Z)."""

    def __init__(self, spec: ConnectorSpec | str, name: str | None = None):
        spec = connector(spec) if isinstance(spec, str) else spec
        super().__init__()
        object.__setattr__(self, "spec", spec)
        self.name.value = name or spec.part_number
        s = Sketch(self.xy().get_parallel_plane(spec.length / 2))
        self.add_operation(
            Box(Point(s, 0.0, 0.0), spec.width, spec.thickness, spec.length)
        )
        self.paint(spec.color, 0.0)
        self.add_anchor(make_anchor("mate", (0.0, 0.0, 0.0), z_down=True))
        self.add_anchor(make_anchor("wire", (0.0, 0.0, spec.length)))


# ------------------------------------------------------------------------------- frames
def _unit(v) -> np.ndarray:
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    if n < 1e-12:
        raise ValueError("zero vector")
    return v / n


def _any_perp(z: np.ndarray) -> np.ndarray:
    a = np.array([1.0, 0.0, 0.0]) if abs(z[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    return _unit(a - z * (a @ z))


def frame_R(z, x=None) -> np.ndarray:
    z = _unit(z)
    x = (
        _any_perp(z)
        if x is None
        else _unit(np.asarray(x, float) - z * (np.asarray(x, float) @ z))
    )
    return np.column_stack([x, np.cross(z, x), z])


def quat_of(R: np.ndarray) -> list[float]:
    """Rotation matrix (columns = local axes in world) → quaternion [w, x, y, z]."""
    tr = R[0, 0] + R[1, 1] + R[2, 2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        q = [
            0.25 * s,
            (R[2, 1] - R[1, 2]) / s,
            (R[0, 2] - R[2, 0]) / s,
            (R[1, 0] - R[0, 1]) / s,
        ]
    else:
        i = int(np.argmax(np.diag(R)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = math.sqrt(max(0.0, 1.0 + R[i, i] - R[j, j] - R[k, k])) * 2
        q = [0.0, 0.0, 0.0, 0.0]
        q[0] = (R[k, j] - R[j, k]) / s
        q[i + 1], q[j + 1], q[k + 1] = (
            0.25 * s,
            (R[j, i] + R[i, j]) / s,
            (R[k, i] + R[i, k]) / s,
        )
    n = math.sqrt(sum(c * c for c in q))
    return [c / n for c in q]


def _place(part: Part, R: np.ndarray, t) -> Part:
    part.frame.quaternion = [float(c) for c in quat_of(R)]
    part.frame.position = [float(c) for c in t]
    return part


# ------------------------------------------------------------------------------- routing
@dataclass
class End:
    """A cable end plugged into a port: ``point`` = the port's mating face (rest-pose world),
    ``axis`` = direction the plug body and wire leave the port, ``x`` = pin-row direction.
    """

    connector: str
    point: tuple[float, float, float]
    axis: tuple[float, float, float]
    link: str
    x: tuple[float, float, float] | None = None
    label: str = ""
    lead: float | None = (
        None  # straight strain-relief run behind the housing (default: one static bend radius)
    )
    host: str | None = (
        None  # part the port belongs to (its header/pad): the housing may touch it
    )

    @property
    def spec(self) -> ConnectorSpec:
        return connector(self.connector)

    def R(self) -> np.ndarray:
        return frame_R(self.axis, self.x)

    def exit(self) -> np.ndarray:
        sp = self.spec
        if sp.exit_local is not None:
            return np.asarray(self.point, float) + self.R() @ np.asarray(
                sp.exit_local, float
            )
        return np.asarray(self.point, float) + _unit(self.axis) * sp.length

    def exit_dir(self) -> np.ndarray:
        sp = self.spec
        if sp.exit_axis_local is not None:
            return self.R() @ np.asarray(sp.exit_axis_local, float)
        return _unit(self.axis)


@dataclass
class Via:
    point: tuple[float, float, float]
    link: str
    radius: float | None = (
        None  # bend radius at this corner (default: the cable's static/dynamic min)
    )
    through: str | None = (
        None  # the cable passes through a hole in this part here (grommet / pass-through)
    )
    hole_d: float | None = None  # default: bundle OD + 2 mm
    normal: tuple[float, float, float] | None = (
        None  # flat cables: ribbon width direction here (the path twists gradually to meet it)
    )
    hole_axis: tuple[float, float, float] | None = (
        None  # the hole's axis in ``through`` (default: world Z)
    )


@dataclass
class ServiceLoop:
    """Slack coil crossing a revolute joint: ``turns`` turns of radius ``r`` around the joint axis,
    centred ``offset`` mm along the axis from ``origin``. The first half belongs to ``parent``, the
    second to ``child``. ``start_angle`` (rad, about the axis from ``ref``) orients the entry.
    """

    origin: tuple[float, float, float]
    axis: tuple[float, float, float]
    parent: str
    child: str
    r: float = 10.0
    offset: float = 0.0
    turns: float = 1.0
    pitch: float | None = (
        None  # axial advance per turn (default 1.5 × OD, so turns don't touch)
    )
    ref: tuple[float, float, float] | None = None
    start_angle: float = 0.0
    n: int = 12  # waypoints per turn

    def vias(self, od: float, dynamic_r: float) -> list[Via]:
        a = _unit(self.axis)
        e1 = _any_perp(a) if self.ref is None else frame_R(a, self.ref)[:, 0]
        e2 = np.cross(a, e1)
        c = np.asarray(self.origin, float) + a * self.offset
        pitch = self.pitch if self.pitch is not None else 1.5 * od
        m = max(int(round(self.n * self.turns)), 4)
        out = []

        def tangent(u):
            return (
                -math.sin(u) * e1
                + math.cos(u) * e2
                + a * (pitch / (2 * math.pi * self.r))
            )

        u0, u1 = self.start_angle, self.start_angle + 2 * math.pi * self.turns
        p0 = (
            c
            + self.r * (math.cos(u0) * e1 + math.sin(u0) * e2)
            - a * pitch * self.turns / 2
        )
        p1 = (
            c
            + self.r * (math.cos(u1) * e1 + math.sin(u1) * e2)
            + a * pitch * self.turns / 2
        )
        lead_in = (
            p0 - _unit(tangent(u0)) * 2.0 * dynamic_r
        )  # enter / leave tangentially
        lead_out = p1 + _unit(tangent(u1)) * 2.0 * dynamic_r
        out.append(Via(tuple(float(v) for v in lead_in), self.parent))
        for i in range(m + 1):
            u = self.start_angle + 2 * math.pi * self.turns * i / m
            p = (
                c
                + self.r * (math.cos(u) * e1 + math.sin(u) * e2)
                + a * (pitch * self.turns * (i / m - 0.5))
            )
            # the fillet that fits an n-gon inscribed in the coil: r·cos(π/n)
            rf = self.r * math.cos(math.pi * self.turns / m) * 0.995
            out.append(
                Via(
                    tuple(float(v) for v in p),
                    self.parent if i <= m // 2 else self.child,
                    radius=rf,
                )
            )
        out.append(Via(tuple(float(v) for v in lead_out), self.child))
        return out


@dataclass
class SlackLoop:
    """U-shaped slack crossing a joint: ``a`` (on ``parent``) → bulge out by ``depth`` along
    ``bulge`` → back to ``b`` (on ``child``). Use where a coil around the axis cannot fit.
    """

    a: tuple[float, float, float]
    b: tuple[float, float, float]
    parent: str
    child: str
    bulge: tuple[float, float, float]
    depth: float = 12.0  # raised to ≥ 2 dynamic bend radii

    def vias(self, od: float, dynamic_r: float) -> list[Via]:
        a, b = np.asarray(self.a, float), np.asarray(self.b, float)
        # bulge square to a→b so both turns of the U are 90°, and deep enough for its two bends
        u = _unit(b - a) if np.linalg.norm(b - a) > 1e-9 else np.zeros(3)
        bulge = np.asarray(self.bulge, float)
        bulge = bulge - u * (bulge @ u)
        bulge = bulge if np.linalg.norm(bulge) > 1e-6 else _any_perp(u)
        d = _unit(bulge) * max(self.depth, 2.05 * dynamic_r)
        pts = [
            (a, self.parent),
            (a + d, self.parent),
            (b + d, self.child),
            (b, self.child),
        ]
        return [Via(tuple(float(v) for v in p), l) for p, l in pts]


@dataclass
class SlackPath:
    """Free (slack) cable between two links laid along given ``points``: the first ``split`` points ride
    ``parent``, the rest ``child`` (default: half each). Counts as one loop for HRN-003, like a SlackLoop, but
    keeps the shape you give it — e.g. a bowed arc concentric to a joint axis where a U has no room.
    """

    points: list
    parent: str
    child: str
    split: int | None = None
    radius: float | None = (
        None  # corner radius at its points (e.g. r·cos(π/n) for points on an arc of radius r)
    )
    radii: list | None = (
        None  # per point (None entries: the cable's default); overrides ``radius``
    )

    def vias(self, od: float, dynamic_r: float) -> list[Via]:
        k = len(self.points) // 2 if self.split is None else self.split
        rr = self.radii if self.radii is not None else [self.radius] * len(self.points)
        return [
            Via(
                tuple(float(v) for v in p),
                self.parent if i < k else self.child,
                radius=rr[i],
            )
            for i, p in enumerate(self.points)
        ]

    @classmethod
    def arc(
        cls,
        center,
        axis,
        ref,
        r: float,
        a0: float,
        a1: float,
        parent: str,
        child: str,
        split_deg: float | None = None,
        lead: float | None = None,
        max_step_deg: float = 30.0,
    ) -> "SlackPath":
        """A slack arc of radius ``r`` round ``axis`` through ``center`` (angles in degrees from ``ref``, positive by the
        right-hand rule about ``axis``) from ``a0`` to ``a1``, built so it fillets into ONE exact arc: the points are the
        corners of the polygon circumscribed about the circle (their fillets of radius r are co-circular and tangent, so
        no sliver straight or arc is left between them), plus a lead point on each end's tangent line ``lead`` mm out
        (default r). Route the cable INTO the first lead point along that tangent (``tangent_point``). The link switches
        at ``split_deg`` (default: the middle); the arc then sweeps as two long pieces. A ``split_deg`` past ``a1`` puts
        the whole arc on ``parent`` (the switch falls on the next leg): a concentric arc split on itself slides one
        half onto the other when the joint turns."""
        ax = _unit(axis)
        e1 = _unit(np.asarray(ref, float) - ax * (ax @ np.asarray(ref, float)))
        e2 = np.cross(ax, e1)
        c = np.asarray(center, float)
        span = a1 - a0
        n = max(1, int(math.ceil(abs(span) / max_step_deg)))
        d = math.radians(span / n)
        rad = lambda a: math.radians(a)  # noqa: E731
        on = lambda a, rr=r: c + rr * (
            math.cos(rad(a)) * e1 + math.sin(rad(a)) * e2
        )  # noqa: E731
        tan = lambda a: _unit(
            math.copysign(1.0, span) * (-math.sin(rad(a)) * e1 + math.cos(rad(a)) * e2)
        )  # noqa: E731
        lead = r if lead is None else lead
        pts = [on(a0) - tan(a0) * lead]
        pts += [on(a0 + span * (k + 0.5) / n, r / math.cos(d / 2)) for k in range(n)]
        pts.append(on(a1) + tan(a1) * lead)
        sd = (a0 + a1) / 2 if split_deg is None else split_deg
        k = 1 + sum(
            1
            for j in range(n)
            if (a0 + span * (j + 0.5) / n - sd) * math.copysign(1.0, span) < 0
        )
        if (a1 - sd) * math.copysign(
            1.0, span
        ) < 0:  # split past the end: the whole arc + its exit lead ride the parent
            k = n + 2
        radii = [None] + [r] * n + [None]
        return cls(
            [tuple(float(v) for v in p) for p in pts],
            parent,
            child,
            split=k,
            radii=radii,
        )

    @staticmethod
    def tangent_point(center, axis, ref, r: float, q, sense: int) -> float:
        """Angle (degrees, as in :meth:`arc`) where the line from the arc's circle to point ``q`` (in the arc's plane)
        leaves the circle tangentially, travelling with ``sense`` (+1: increasing angle, −1: decreasing).
        """
        ax = _unit(axis)
        e1 = _unit(np.asarray(ref, float) - ax * (ax @ np.asarray(ref, float)))
        e2 = np.cross(ax, e1)
        v = np.asarray(q, float) - np.asarray(center, float)
        x, y = float(v @ e1), float(v @ e2)
        dq, phi = math.hypot(x, y), math.atan2(y, x)
        if dq <= r:
            raise ValueError("point inside the arc's circle")
        b = math.acos(
            r / dq
        )  # the tangent point sits ±b from q's direction; leaving towards q with the given sense
        return math.degrees(phi - sense * b)


@dataclass
class RollingLoop:
    """Rolling loop for a flat cable (FFC) across a revolute joint, like a printer-head flex: a U whose two
    bends are about the joint ``axis``, with the ribbon's width turned along that axis so it only ever bends
    flat-wise. ``a`` rides ``parent``, ``b`` rides ``child``; the U leaves along ``bulge`` (made square to
    a→b). Bend radius ``r`` defaults to max(5 mm, the cable's dynamic minimum); the U is ``2.05 r`` deep
    plus half the joint ``travel`` (arc length the two ends move apart over the range), so the bend can roll
    along the legs instead of being pulled straight.
    """

    a: tuple[float, float, float]
    b: tuple[float, float, float]
    parent: str
    child: str
    axis: tuple[float, float, float]
    bulge: tuple[float, float, float]
    r: float | None = None
    travel: float = 0.0
    min_r: float = 5.0

    def radius(self, dynamic_r: float) -> float:
        return self.r if self.r is not None else max(self.min_r, dynamic_r)

    def vias(self, od: float, dynamic_r: float) -> list[Via]:
        r = self.radius(dynamic_r)
        a, b = np.asarray(self.a, float), np.asarray(self.b, float)
        ax = _unit(self.axis)
        u = _unit(b - a) if np.linalg.norm(b - a) > 1e-9 else _any_perp(ax)
        bulge = np.asarray(self.bulge, float)
        bulge = (
            bulge - u * (bulge @ u) - ax * (bulge @ ax)
        )  # square to a→b and to the axis: the U bends about it
        bulge = bulge if np.linalg.norm(bulge) > 1e-6 else np.cross(ax, u)
        d = _unit(bulge) * (2.05 * r + self.travel / 2)
        n = tuple(float(v) for v in ax)
        pts = [
            (a, self.parent),
            (a + d, self.parent),
            (b + d, self.child),
            (b, self.child),
        ]
        return [
            Via(tuple(float(v) for v in p), l, radius=r * 1.02, normal=n)
            for p, l in pts
        ]


LOOPS = (ServiceLoop, SlackLoop, SlackPath, RollingLoop)


@dataclass
class Segment:
    """One cable run ``a`` → ``b``. ``route`` holds Via / ServiceLoop items in order.

    ``loads``: power-network load names whose current this run carries (HRN-004);
    ``current_a`` overrides it. ``allow``: part names the cable may touch (e.g. a cable clip).
    """

    name: str
    a: End
    b: End
    cable: CableSpec
    route: list = field(
        default_factory=list
    )  # Via | ServiceLoop | SlackLoop | SlackPath | RollingLoop
    net: str = ""
    loads: tuple[str, ...] = ()
    current_a: float | None = None
    allow: tuple[str, ...] = ()
    terminals_per_end: int | None = None  # default = cable conductors
    bodies: dict | None = (
        None  # link → rigid body (Harness.bind); links on one body never flex
    )

    # --------------------------------------------------------------- centre line
    def _lead(self, end: End) -> float:
        return (
            end.lead
            if end.lead is not None
            else max(3.0, self.cable.min_bend_radius(False))
        )  # room for the first bend

    def _vias(self) -> list[tuple[Via, bool]]:
        od = self.cable.bundle_od
        dyn = self.cable.min_bend_radius(True)
        out = []
        for item in self.route:
            if isinstance(item, LOOPS):
                out += [(v, True) for v in item.vias(od, dyn)]
            else:
                out.append((item, False))
        return out

    def normals(self) -> list:
        """Ribbon width constraint per control point (None = free), aligned with ``control()``."""
        return [None, None] + [v.normal for v, _ in self._vias()] + [None, None]

    def control(self) -> list[tuple[np.ndarray, str, float | None, bool]]:
        """Polyline (point, link, corner radius, from_loop) from the a-exit to the b-exit.

        Each end gets a straight lead (strain relief + room for the first bend), clamped to 45 % of
        the distance to the next control point so close ends don't zig-zag past each other.
        """
        mid = [
            (np.asarray(v.point, float), v.link, v.radius, lp) for v, lp in self._vias()
        ]
        ea, eb = self.a.exit(), self.b.exit()
        na = mid[0][0] if mid else eb
        nb = mid[-1][0] if mid else ea
        la = min(self._lead(self.a), 0.45 * float(np.linalg.norm(na - ea)))
        lb = min(self._lead(self.b), 0.45 * float(np.linalg.norm(nb - eb)))
        pts = [
            (ea, self.a.link, None, False),
            (ea + self.a.exit_dir() * la, self.a.link, None, False),
        ]
        pts += mid
        pts += [
            (eb + self.b.exit_dir() * lb, self.b.link, None, False),
            (eb, self.b.link, None, False),
        ]
        return pts

    def links(self) -> list[str]:
        out = []
        for _, l, _, _ in self.control():
            if not out or out[-1] != l:
                out.append(l)
        return out

    def path(self, step: float = 2.0) -> "Path":
        """Filleted centre line. Every corner gets r ≥ its floor by construction (HRN-009): the sweep's own validity
        (1.5 × the profile radius) and the cable's min bend (70 % of it at the plug leads, where the housing fixes the
        exit). Corners that cannot both fit are merged; grommet vias (``through``) never move.
        """
        ctrl = self.control()
        crossing = _crossing_flags(ctrl, self.bodies)
        n = len(ctrl)
        radii, floors = [], []
        geo = sweep_floor_r(self.cable)
        lead = {
            1,
            n - 2,
        }  # the plug-lead corners (70 % of the min bend: the housing fixes the exit)
        for e, l, c in (
            (0, 1, 2),
            (n - 1, n - 2, n - 3),
        ):  # a via in line with the lead is the lead's corner
            if 0 < c < n - 1:
                u, w = ctrl[l][0] - ctrl[e][0], ctrl[c][0] - ctrl[l][0]
                if (
                    np.linalg.norm(np.cross(u, w))
                    < 1e-6 * max(1.0, np.linalg.norm(u) * np.linalg.norm(w))
                    and u @ w >= 0
                ):
                    lead.add(c)
        for i, (_, _, r, _) in enumerate(ctrl):
            dyn = crossing[i]
            mb = self.cable.min_bend_radius(dyn)
            radii.append(r if r is not None else mb * 1.05)
            floors.append(
                0.0 if i in (0, n - 1) else max(geo, (0.7 if i in lead else 1.0) * mb)
            )
        # grommet vias and slack-loop points never move (a merged loop would lose the slack it is there for): a loop
        # drawn too tight for its bends is reported (HRN-001 / HRN-009), not silently straightened
        pins = (
            [False, False]
            + [bool(v.through) or lp for v, lp in self._vias()]
            + [False, False]
        )
        loops = [c[3] for c in ctrl]
        return fillet_path(
            [c[0] for c in ctrl],
            radii,
            [c[1] for c in ctrl],
            step=step,
            dynamic=crossing,
            normal0=self.a.R()[:, 0],
            normals=self.normals() if self.cable.flat is not None else None,
            floors=floors,
            min_len=min_piece(self.cable),
            pins=pins,
            loops=loops,
        )  # ribbons leave the connector with their width along its pin row

    def length(self) -> float:
        return self.path().length

    def cut_length(self) -> float:
        """Centre-line length + 2 × 3 mm strip/crimp allowance, rounded up to ``CUT_STEP``."""
        return math.ceil((self.length() + 6.0) / CUT_STEP) * CUT_STEP

    def current(self, net: PowerNetwork | None = None) -> float:
        if self.current_a is not None:
            return self.current_a
        if net is None or not self.loads:
            return 0.0
        return sum(l.peak_a * l.count for l in net.loads if l.name in self.loads)


def _crossing_flags(ctrl, bodies=None) -> list[bool]:
    """A control point is 'dynamic' when it sits next to a change of rigid body (or in a service loop)."""
    n = len(ctrl)
    out = []
    body = (lambda l: bodies.get(l, l)) if bodies else (lambda l: l)
    for i in range(n):
        near = [body(ctrl[j][1]) for j in range(max(0, i - 1), min(n, i + 2))]
        out.append(ctrl[i][3] or len(set(near)) > 1)
    return out


@dataclass
class Path:
    """Densely sampled smooth centre line."""

    points: np.ndarray  # (n, 3)
    tangents: np.ndarray  # (n, 3)
    links: list[str]  # owning link per sample
    s: np.ndarray  # arc length per sample
    corners: list[dict]  # per filleted corner: index, radius, wanted, dynamic, point
    pieces: list[tuple[int, int, str]] = field(
        default_factory=list
    )  # (i0, i1, line|arc) sample ranges
    normals: np.ndarray | None = (
        None  # transported frame normal per sample (ribbon width direction)
    )
    stations: np.ndarray | None = (
        None  # arc length at each control point (corner middle)
    )
    piece_radius: list = field(
        default_factory=list
    )  # per piece: arc centre-line radius (None = straight)

    @property
    def length(self) -> float:
        return float(self.s[-1])


def _transport(T: np.ndarray, u0=None) -> np.ndarray:
    """Rotation-minimising (parallel-transported) unit normals along tangents ``T``."""
    u = (
        _any_perp(T[0])
        if u0 is None
        else _unit(np.asarray(u0, float) - T[0] * (T[0] @ np.asarray(u0, float)))
    )
    out = [u]
    for a, b in zip(T[:-1], T[1:]):
        u = u - b * (b @ u)
        u = _any_perp(b) if np.linalg.norm(u) < 1e-9 else _unit(u)
        out.append(u)
    return np.array(out)


SWEEP_R_FACTOR = 1.5  # a swept bend's centre-line radius ≥ this × the profile's outer radius in its bend plane (HRN-009)
SNAP_LEN = 0.3  # mm: straights shorter than this between two fillets are snapped away
LEAD_EXT_MAX = (
    4.0  # mm a plug lead may be lengthened (along its exit) to fit its first bend
)
SWEEP_MIN_PIECE = 1.5  # no swept piece (line / arc) shorter than this × the cable's diameter (HRN-009)


def sweep_floor_r(cable: "CableSpec") -> float:
    """Smallest corner radius a sweep of this profile can take without folding through itself (round: OD/2; ribbon
    bent flat-wise: half its thickness)."""
    ro = cable.bundle_od / 2 if cable.flat is None else cable.flat[1] / 2
    return SWEEP_R_FACTOR * ro


def min_piece(cable: "CableSpec") -> float:
    d = cable.bundle_od if cable.flat is None else cable.flat[1]
    return max(1.0, SWEEP_MIN_PIECE * d)


def _closest_on_lines(a0, u, b0, v):
    """Parameters (s, t) of the closest points a0 + s·u, b0 + t·v of two lines (None when parallel)."""
    w = a0 - b0
    A, B, C, D, E = u @ u, u @ v, v @ v, u @ w, v @ w
    den = A * C - B * B
    if den < 1e-6:
        return None
    return (B * E - C * D) / den, (A * E - B * D) / den


def _merge_leg(nodes, P, U, L, k) -> bool:
    """Replace the two corners on the ends of leg ``k`` by one where their outer legs meet (an end leg keeps its exit
    direction; a grommet via stays put). False when that is not a sensible single corner (U-turn, two grommets).
    """
    n = len(nodes)
    i, j = (k, k + 1) if k > 0 else (1, 2)
    if j >= n - 1:
        i, j = n - 3, n - 2
    if i < 1 or j > n - 2 or i >= j:
        return False
    A, B = nodes[i], nodes[j]
    if A.get("pin") and B.get("pin"):
        return False
    if A["link"] != B["link"] and (
        A.get("pin") or B.get("pin") or A.get("loop") or B.get("loop")
    ):
        return False  # would collapse a joint crossing (its loop keeps the slack)
    a0, ua = P[i - 1], U[i - 1]
    b0, ub = P[j + 1], -U[j]
    if float(ua @ -ub) < math.cos(
        math.radians(150)
    ):  # a U-turn: one corner can't replace its two bends
        return False
    q = None
    st = _closest_on_lines(a0, ua, b0, ub)
    span = L[i - 1] + L[i] + L[j] + 1.0
    if st is not None and 0 < st[0] < 2 * span and 0 < st[1] < 2 * span:
        qa, qb = a0 + ua * st[0], b0 + ub * st[1]
        q = qa if i - 1 == 0 else qb if j + 1 == n - 1 else 0.5 * (qa + qb)
    if q is None:
        q = P[i] if i == 1 else P[j] if j == n - 2 else 0.5 * (P[i] + P[j])
    q = A["p"] if A.get("pin") else B["p"] if B.get("pin") else q
    m = dict(
        p=np.asarray(q, float),
        r=max(A["r"], B["r"]),
        f=max(A["f"], B["f"]),
        link=(
            A["link"]
            if A["link"] == nodes[i - 1]["link"] or A["link"] == B["link"]
            else B["link"]
        ),
        dyn=A["dyn"] or B["dyn"],
        want=A["want"] if A["want"] is not None else B["want"],
        src=A["src"] + B["src"],
        pin=A.get("pin") or B.get("pin"),
        loop=A.get("loop") or B.get("loop"),
        ext=max(A.get("ext", 0), B.get("ext", 0)),
    )
    nodes[i : j + 1] = [m]
    return True


def _droppable(nodes, i) -> bool:
    return (
        0 < i < len(nodes) - 1
        and not nodes[i].get("pin")
        and nodes[i]["link"] in (nodes[i - 1]["link"], nodes[i + 1]["link"])
    )


def _drop(nodes, i) -> None:
    nb = nodes[i - 1] if i - 1 > 0 else nodes[i + 1]
    nb["src"] = nb["src"] + nodes[i]["src"]
    del nodes[i]


def _act(nodes, P, U, L, phi, t, tf, issues, min_len) -> bool:
    """Fix the worst fixable issue — ("leg", k): two corners' floors overflow leg k; ("line", k) / ("arc", i): a
    sliver piece — by lengthening a plug lead, dropping a shallow corner or merging two corners. True when changed.
    """
    n = len(nodes)
    for _, (kind, k) in sorted(issues, key=lambda b: -b[0]):
        if kind == "arc":
            i = k
            if phi[i] < math.radians(15) and _droppable(nodes, i):
                _drop(nodes, i)
                return True
            k = i - 1 if L[i - 1] < L[i] else i
        if (
            kind == "line"
            and k in (0, n - 2)
            and n > 3
            and nodes[k if k else 1].get("shrunk", 0) < 3
        ):
            # a sliver straight at a plug: start the bend right at the housing (shorten the lead by the sliver)
            e, c = (0, 1) if k == 0 else (n - 1, n - 2)
            left = L[k] - t[c]
            if L[k] - left > 1e-3:
                nodes[c]["shrunk"] = nodes[c].get("shrunk", 0) + 1
                nodes[c]["p"] = P[e] + (P[c] - P[e]) / L[k] * (L[k] - left * 1.02)
                return True
        if (
            kind != "line" and k in (0, n - 2) and n > 3
        ):  # an end leg (exit → lead point): lengthen the lead
            e, c = (0, 1) if k == 0 else (n - 1, n - 2)
            L0 = nodes[c].setdefault("lead0", L[k])
            if (
                nodes[c].get("ext", 0) < 8 and L[k] < L0 + LEAD_EXT_MAX
            ):  # a few mm more lead, never a new route
                nodes[c]["ext"] = nodes[c].get("ext", 0) + 1
                u = (P[c] - P[e]) / L[k]
                left = L[k] - t[c]
                grow = max(tf[c] * 1.02 - L[k], min_len * 1.05 - left, 0.05 * L[k])
                nodes[c]["p"] = P[e] + u * min(L[k] + grow, L0 + LEAD_EXT_MAX)
                return True
        if kind == "leg":  # a shallow corner next to a sharp one: drop the shallow one
            sh = [
                i
                for i in (k, k + 1)
                if phi[i] < math.radians(20) and _droppable(nodes, i)
            ]
            if sh:
                _drop(nodes, sh[0])
                return True
        if _merge_leg(nodes, P, U, L, k):
            return True
    return False


def _fit_corners(nodes: list, min_len: float, max_iter: int = 400):
    """Make every corner of the polyline ``nodes`` (dicts p, r, f, link, dyn, want, src, pin; the first and last are
    the end exits) fit a fillet of radius ≥ its floor ``f``: tangent lengths are shared per leg floors-first; where two
    corners' floors cannot share a leg they are merged into one corner where their outer legs meet, and a plug lead
    too short for its bend is lengthened along the exit. Near-straight corners are dropped. Then straights / arcs
    shorter than ``min_len`` are absorbed by growing (or shrinking to the floor) the neighbouring fillets; slivers that
    still remain are merged away too. Returns (nodes, t)."""
    for _ in range(max_iter):
        n = len(nodes)
        P = [nd["p"] for nd in nodes]
        L = [float(np.linalg.norm(P[i + 1] - P[i])) for i in range(n - 1)]
        if n > 2 and min(L) < 1e-6:  # coincident points: drop one (never an end exit)
            k = int(np.argmin(L))
            j = k + 1 if k + 1 < n - 1 else k
            if 0 < j < n - 1:
                keep = nodes[j - 1] if j == k + 1 else nodes[j + 1]
                keep["src"] = keep["src"] + nodes[j]["src"]
                del nodes[j]
                continue
        U = [(P[i + 1] - P[i]) / L[i] for i in range(n - 1)]
        phi = [0.0] * n
        for i in range(1, n - 1):
            phi[i] = math.acos(float(np.clip(U[i - 1] @ U[i], -1.0, 1.0)))
        drop = [
            i
            for i in range(1, n - 1)
            if phi[i] < math.radians(2.0)
            and nodes[i]["link"] in (nodes[i - 1]["link"], nodes[i + 1]["link"])
            and not nodes[i].get("pin")
        ]
        if (
            drop
        ):  # near-straight corner: drop it (kept when it is the only point of its link)
            i = drop[0]
            nb = nodes[i - 1] if i - 1 > 0 else nodes[i + 1]
            nb["src"] = nb["src"] + nodes[i]["src"]
            del nodes[i]
            continue
        tan = [math.tan(p / 2) for p in phi]
        tw = [max(nd["r"], nd["f"]) * tan[i] for i, nd in enumerate(nodes)]
        tf = [nd["f"] * tan[i] for i, nd in enumerate(nodes)]
        tw[0] = tw[-1] = tf[0] = tf[-1] = 0.0
        t = list(tw)
        bads = []
        for k in range(n - 1):
            if t[k] + t[k + 1] <= L[k]:
                continue
            fa, fb = min(tf[k], t[k]), min(tf[k + 1], t[k + 1])
            if fa + fb <= L[k]:
                ea, eb = t[k] - fa, t[k + 1] - fb
                s = (L[k] - fa - fb) / (ea + eb) if ea + eb > 1e-12 else 0.0
                t[k], t[k + 1] = fa + ea * s, fb + eb * s
            else:
                f = L[k] / (t[k] + t[k + 1])
                t[k] *= f
                t[k + 1] *= f
                bads.append(((fa + fb) / L[k], k))
        if _act(
            nodes, P, U, L, phi, t, tf, [(d, ("leg", k)) for d, k in bads], min_len
        ):
            continue
        # every corner fits (or what is left can't be fixed here): absorb slivers, then act on the ones that remain
        t = _absorb_short(nodes, P, L, phi, tan, t, tf, min_len * 1.02)
        sl = []
        for k in range(n - 1):
            left = L[k] - t[k] - t[k + 1]
            if 1e-6 < left < min_len and (t[k] > 1e-9 or t[k + 1] > 1e-9):
                sl.append((min_len - left, ("line", k)))
        for i in range(1, n - 1):
            if t[i] > 1e-9 and t[i] / tan[i] * phi[i] < min_len:
                sl.append((min_len - t[i] / tan[i] * phi[i], ("arc", i)))
        if not _act(nodes, P, U, L, phi, t, tf, sl, min_len):
            return nodes, t
    raise RuntimeError("fillet: corner fitting did not converge")


def _absorb_short(nodes, P, L, phi, tan, t, tf, min_len, passes: int = 6):
    """Grow (or shrink to the floor) fillet tangents so no straight left between two fillets, and no arc, is shorter
    than ``min_len`` (a sliver piece is a degenerate sweep)."""
    n = len(nodes)
    for _ in range(passes):
        changed = False
        for k in range(n - 1):  # straights
            left = L[k] - t[k] - t[k + 1]
            if not (1e-6 < left < min_len) or (t[k] < 1e-9 and t[k + 1] < 1e-9):
                continue
            room = []
            for c, o in ((k, k - 1), (k + 1, k + 1)):  # o: the corner's other leg
                if t[c] < 1e-9 or c in (0, n - 1) or not (0 <= o < n - 1):
                    room.append(0.0)
                    continue
                lo = L[o] - t[o] - t[o + 1]
                room.append(
                    lo - min_len if lo >= min_len else max(lo, 0.0)
                )  # keep ≥ min_len there, or use it all
            if sum(room) >= left:
                g0 = min(room[0], left * room[0] / sum(room))
                g1 = left - g0
                if g1 > room[1]:
                    g1, g0 = room[1], left - room[1]
                t[k] += g0
                t[k + 1] += g1
                changed = True
            elif (
                left < 0.3
            ):  # a hair-thin straight with no room to grow into: shrink the fillets a hair (< 5 %)
                t[k] -= left * t[k] / (t[k] + t[k + 1]) * 1.01
                t[k + 1] -= left * t[k + 1] / (t[k] + t[k + 1]) * 1.01
                changed = True
            else:
                need = min_len - left  # shrink instead, down to the floors
                sa, sb = max(0.0, t[k] - tf[k]), max(0.0, t[k + 1] - tf[k + 1])
                if sa + sb >= need:
                    t[k] -= need * sa / (sa + sb)
                    t[k + 1] -= need * sb / (sa + sb)
                    changed = True
        for i in range(1, n - 1):  # arcs
            if phi[i] < 1e-6 or t[i] < 1e-9:
                continue
            arc = t[i] / tan[i] * phi[i]
            if arc >= min_len:
                continue
            tn = min_len * tan[i] / phi[i]
            g = tn - t[i]
            ra = L[i - 1] - t[i - 1] - t[i]
            rb = L[i] - t[i] - t[i + 1]
            if ra >= g and rb >= g:
                t[i] = tn
                changed = True
        if not changed:
            break
    return t


def fillet_path(
    points,
    radii,
    links,
    step: float = 2.0,
    dynamic=None,
    normal0=None,
    normals=None,
    floors=None,
    min_len: float = 0.0,
    pins=None,
    loops=None,
) -> Path:
    """Polyline with filleted corners, sampled every ``step`` mm. ``radii``: wanted radius per corner; ``floors``:
    the smallest radius each corner may take (HRN-009 geometric validity / min bend). Corners whose floors cannot share
    a leg are merged into one (see :func:`_fit_corners`), so every fillet is ≥ its floor by construction; straights
    and arcs shorter than ``min_len`` are absorbed into their neighbours. Links switch between differently owned
    control points at a piece boundary (or the middle of a long straight), never leaving a sliver piece.
    ``normals`` (flat cables): per control point, the ribbon width direction wanted there or None; the transported
    frame is twisted linearly along the length to meet them."""
    full_n = len(points)
    dynamic = list(dynamic) if dynamic is not None else [False] * full_n
    floors = list(floors) if floors is not None else [0.0] * full_n
    nodes = [
        dict(
            p=np.asarray(points[i], float),
            r=float(radii[i] or 0.0),
            f=float(floors[i] or 0.0),
            link=links[i],
            dyn=bool(dynamic[i]),
            want=(normals[i] if normals is not None else None),
            src=[i],
            pin=bool(pins[i]) if pins is not None else False,
            loop=bool(loops[i]) if loops is not None else False,
        )
        for i in range(full_n)
    ]
    for e in (0, full_n - 1):
        nodes[e]["r"] = nodes[e]["f"] = 0.0
    nodes, t = _fit_corners(nodes, min_len)
    P = [nd["p"] for nd in nodes]
    links = [nd["link"] for nd in nodes]
    n = len(P)
    to_kept = [0] * full_n
    for k, nd in enumerate(nodes):
        for i in nd["src"]:
            to_kept[i] = k
    segs = [P[i + 1] - P[i] for i in range(n - 1)]
    L = [float(np.linalg.norm(s)) for s in segs]
    U = [s / l for s, l in zip(segs, L)]
    phi = [0.0] * n
    for i in range(1, n - 1):
        phi[i] = math.acos(float(np.clip(U[i - 1] @ U[i], -1.0, 1.0)))
    pts, tans = [], []
    corners, starts = [], []

    def emit(p, tg):
        pts.append(p)
        tans.append(tg)

    marks = [(0, 0)] + [None] * (
        n - 1
    )  # per control point: sample index range of its corner
    cur, last, last_arc = P[0], None, None
    for i in range(1, n):
        end = P[i] - U[i - 1] * t[i] if i < n - 1 else P[i]
        seg_len = float(np.linalg.norm(end - cur))
        if seg_len < SNAP_LEN and starts and starts[-1][1] == "arc" and i < n - 1:
            seg_len = 0.0  # a hair-thin straight between two fillets: snapped (≤ 0.3 mm, inside the tubes' overlap)
        if seg_len > 1e-6:
            m = max(int(math.ceil(seg_len / step)), 1)
            if (
                last != "line"
            ):  # a corner without a fillet continues the same straight piece
                starts.append((len(pts), "line", None))
                last = "line"
            for k in range(m):
                emit(cur + (end - cur) * (k / m), U[i - 1])
        cur = end
        marks[i] = (len(pts), len(pts))
        if i < n - 1 and t[i] > 1e-9 and phi[i] > 1e-6:
            r = t[i] / math.tan(phi[i] / 2)
            corners.append(
                dict(
                    index=i,
                    radius=r,
                    wanted=nodes[i]["r"],
                    dynamic=nodes[i]["dyn"],
                    point=P[i],
                    links=(links[i - 1], links[i + 1]),
                )
            )
            bis = _unit(U[i] - U[i - 1])
            ctr = P[i] + bis * (r / math.cos(phi[i] / 2))
            v0 = cur - ctr
            v1 = (P[i] + U[i] * t[i]) - ctr
            ang = phi[i]
            m = max(int(math.ceil(r * ang / step)), 2)
            nrm = (
                _unit(np.cross(v0, v1))
                if np.linalg.norm(np.cross(v0, v1)) > 1e-9
                else _any_perp(U[i])
            )
            # consecutive co-circular fillets (points on an arc, e.g. a SlackPath round a joint) sweep as ONE arc
            if not (
                last == "arc"
                and last_arc is not None
                and np.linalg.norm(ctr - last_arc[0]) < 0.03 * r
                and abs(r - last_arc[1]) < 0.03 * r
                and abs(nrm @ last_arc[2]) > 0.999
            ):
                starts.append((len(pts), "arc", r))
            last, last_arc = "arc", (ctr, r, nrm)
            for k in range(m):
                a = ang * k / m
                emit(
                    ctr + v0 * math.cos(a) + np.cross(nrm, v0) * math.sin(a),
                    _unit(
                        U[i - 1] * math.cos(a) + np.cross(nrm, U[i - 1]) * math.sin(a)
                    ),
                )
            marks[i] = (marks[i][0], len(pts))
            corners[-1]["sample"] = (marks[i][0] + len(pts)) // 2
            cur = P[i] + U[i] * t[i]
    emit(P[-1], U[-1])
    marks[-1] = (len(pts) - 1, len(pts) - 1)
    X = np.array(pts)
    s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=1))])
    stations = np.array(
        [0.5 * (s[min(a, len(s) - 1)] + s[min(b, len(s) - 1)]) for a, b in marks]
    )
    bounds = [i0 for i0, _, _ in starts] + [len(X) - 1]
    piece_at = np.zeros(
        len(X), int
    )  # piece index of each sample (its start sample belongs to it)
    for k, i0 in enumerate(bounds[:-1]):
        piece_at[i0:] = k
    # link switch per span between differently owned control points: the span's middle when that falls inside a
    # straight with ≥ min_len on both sides, else the piece boundary nearest to it
    switch = {}
    for k in range(n - 1):
        if links[k] == links[k + 1]:
            continue
        mid = 0.5 * (stations[k] + stations[k + 1])
        j = int(np.clip(np.searchsorted(s, mid), 0, len(s) - 1))
        pk = piece_at[j]
        a, b = bounds[pk], bounds[pk + 1]
        if (
            starts[pk][1] == "line"
            and s[j] - s[a] >= min_len
            and s[b] - s[j] >= min_len
        ):
            switch[k] = s[j]
            continue
        cands = [
            s[i] for i in bounds if stations[k] - 1e-6 <= s[i] <= stations[k + 1] + 1e-6
        ]
        switch[k] = min(cands, key=lambda v: abs(v - mid)) if cands else mid
    owners = []
    for si in s:
        k = int(np.searchsorted(stations, si, side="right")) - 1
        k = min(max(k, 0), n - 1)
        if k < n - 1 and k in switch:
            owners.append(links[k] if si < switch[k] - 1e-9 else links[k + 1])
        else:
            owners.append(links[k])
    pieces = [
        (bounds[k], bounds[k + 1], kind) for k, (i0, kind, r) in enumerate(starts)
    ]
    T = np.array(tans)
    N = _transport(T, normal0)
    mids = [int(np.clip(np.searchsorted(s, st), 0, len(s) - 1)) for st in stations]
    want = [nd["want"] for nd in nodes]
    N = _twist_to(
        N, T, s, [(mids[k], want[k]) for k in range(n) if want[k] is not None]
    )
    return Path(
        X,
        T,
        owners,
        s,
        corners,
        pieces,
        N,
        stations[to_kept],
        [r for _, _, r in starts],
    )


def _twist_to(N: np.ndarray, T: np.ndarray, s: np.ndarray, targets) -> np.ndarray:
    """Rotate the normals about the tangents so that at each target sample the normal matches the wanted
    direction (a ribbon's width is unsigned: the nearer of ±), the twist varying linearly with arc length
    between targets (and from zero at the start). Constant after the last target."""
    if not targets:
        return N

    def ang(i, w):
        w = np.asarray(w, float)
        w = w - T[i] * (T[i] @ w)
        if np.linalg.norm(w) < 1e-9:
            return 0.0
        w = _unit(w)
        a = math.atan2(float(np.cross(N[i], w) @ T[i]), float(N[i] @ w))
        if a > math.pi / 2:  # ± width direction: twist the short way
            a -= math.pi
        elif a < -math.pi / 2:
            a += math.pi
        return a

    knots = [(0.0, 0.0)] + sorted((float(s[i]), ang(i, w)) for i, w in targets)
    ks, ka = np.array([k[0] for k in knots]), np.array([k[1] for k in knots])
    th = np.interp(s, ks, ka)
    out = []
    for nv, tv, a in zip(N, T, th):  # Rodrigues about the tangent (n ⟂ t)
        out.append(nv * math.cos(a) + np.cross(tv, nv) * math.sin(a))
    return np.array(out)


# --------------------------------------------------------------------------------- CAD
def sweep_pieces(
    path: "Path", i0: int, i1: int
) -> list[tuple[int, int, str, float | None]]:
    """The pieces swept for samples i0..i1 (one link's section): (a, b, line|arc, arc radius). The path is built
    valid (``fillet_path``), so nothing is dropped or patched here — HRN-009 checks exactly these.
    """
    rad = path.piece_radius or [None] * len(path.pieces)
    out = [
        (max(a, i0), min(b, i1), kind, r) for (a, b, kind), r in zip(path.pieces, rad)
    ]
    return [
        (a, b, k, r) for a, b, k, r in out if b > a and path.s[b] - path.s[a] > 1e-3
    ]


def _sweep_part(name: str, path: "Path", i0: int, i1: int, cable: CableSpec) -> Part:
    """One swept section (samples i0..i1): one Sweep per straight / arc piece, fused in one part.

    Sweeping the whole filleted centre line as one Spline3D is unreliable in OCCT (the BSpline
    approximation of a line–arc chain is only C1 and the pipe shell fails on its curvature jumps),
    so each piece gets its own spine: a 2-point spline (line) or a few points on the arc. Each
    profile is sketched on a plane normal to its piece's start tangent (the kernel moves it to the
    spine's start point).
    """
    from cadbuildr.foundation import Plane, StringParameter, BoolParameter
    from cadbuildr.foundation.math_utils import create_frame_from_xdir_and_normal

    p = Part()
    p.name.value = name
    # World-coordinate spines on an identity part frame: identical local spines would be merged
    # into one DAG node, and the kernel frees a Spline3D's wire after its first sweep. Runs leaving one splice
    # share their first spine exactly, so each part also gets a sub-micron offset of its own.
    import zlib

    R, o = np.eye(3), np.zeros(3)
    jitter = np.array([1.0, 0.7, 0.3]) * (zlib.crc32(name.encode()) % 997) * 1e-6
    r = cable.bundle_od / 2
    ext = 0.3 * (r if cable.flat is None else cable.flat[1] / 2 + 0.2)
    live = [(a, b, kind) for a, b, kind, _ in sweep_pieces(path, i0, i1)]
    for k, (a, b, kind) in enumerate(live):
        X = (path.points[a : b + 1] - o) @ R + jitter  # world → part frame
        if kind == "line":
            X = X[[0, -1]]
        else:
            X = X[
                np.r_[True, np.linalg.norm(np.diff(X, axis=0), axis=1) > 1e-6]
            ]  # coincident samples: bad spline
            if len(X) > 7:
                X = X[np.unique(np.round(np.linspace(0, len(X) - 1, 7)).astype(int))]
        t0, t1 = _unit(path.tangents[a] @ R), _unit(path.tangents[b] @ R)
        if kind == "line":
            t0 = t1 = _unit(X[-1] - X[0])
        else:  # profile square to the spline's first chord: an exact ±axis start tangent on an arc spine made
            t0 = _unit(X[1] - X[0])  # OCCT's pipe shell throw for some planar arcs
        # Fusing tube pieces end-to-end leaves coincident caps/surfaces that OCCT fuses badly: overlap each
        # joint by ``ext`` and alternate the profile size by 1 % so neighbouring surfaces never coincide.
        # (lines only: an extra point on an arc spine makes the BSpline approximation wiggle)
        if kind == "line" and k > 0:
            X = np.vstack([X[0] - t0 * ext, X[1:]])
        if kind == "line" and k < len(live) - 1:
            X = np.vstack([X[:-1], X[-1] + t1 * ext])
        f = 1.0 if k % 2 == 0 else 1.01
        u = path.normals[a] @ R
        u = _unit(u - t0 * (t0 @ u))
        if (
            cable.flat is None and kind == "arc"
        ):  # round profile: sketch x in the arc's plane (orientation-free)
            bn = np.cross(t0, _unit(X[-1] - X[0]))
            if np.linalg.norm(bn) > 1e-6:
                u = _unit(np.cross(_unit(bn), t0))
        fr = create_frame_from_xdir_and_normal(
            p.frame, list(u), list(t0), f"hrn_{k}_frame"
        )
        pl = Plane(
            frame=fr,
            name=StringParameter(value=f"hrn_{k}"),
            display=BoolParameter(value=False),
        )
        sk = Sketch(pl)
        if cable.flat is not None:
            prof = Rectangle.from_center_and_sides(
                Point(sk, 0.0, 0.0), cable.flat[0] * f, cable.flat[1] * f
            )
        else:
            prof = Circle(Point(sk, 0.0, 0.0), r * f)
        p.add_operation(
            Sweep(
                profile=prof,
                path=Spline3D(
                    points=[Point3D(float(x), float(y), float(z)) for x, y, z in X]
                ),
            )
        )
    p.paint(cable.render_color, 0.0)
    return _place(p, R, o)


def _sections(path: Path):
    """Maximal runs of samples owned by one link: (link, i0, i1) — runs share their boundary sample."""
    out, i0 = [], 0
    for i in range(1, len(path.links)):
        if path.links[i] != path.links[i - 1]:
            out.append((path.links[i0], i0, i))
            i0 = i
    out.append((path.links[i0], i0, len(path.links) - 1))
    return out


@dataclass
class Harness:
    name: str
    segments: list[Segment] = field(default_factory=list)
    prefix: str = "HRN"

    bodies: dict | None = None
    extra_holes: list = field(default_factory=list)
    envelopes: dict = field(
        default_factory=dict
    )  # link → [EnvBox | EnvCylinder]: where its cables may run (HRN-008)

    def envelope(self, link: str, *regions) -> None:
        """Declare where cables owned by ``link`` may run (rest pose, world mm): the union of ``regions``.
        Typically a fairing / cover's inner volume, or arcs concentric to a joint axis.
        """
        self.envelopes.setdefault(link, []).extend(regions)

    def add(self, seg: Segment) -> Segment:
        if any(s.name == seg.name for s in self.segments):
            raise ValueError(f"Duplicate segment '{seg.name}'")
        seg.bodies = self.bodies
        self.segments.append(seg)
        return seg

    def bind(self, robot) -> "Harness":
        """Use the robot's rigid bodies: links joined by fixed joints don't make a cable 'dynamic'."""
        self.bodies = {l: robot.rigid_body(l) for l in robot.links}
        for seg in self.segments:
            seg.bodies = self.bodies
        return self

    # ------------------------------------------------------------------- geometry
    # Part names follow '<PN> NOUN, MODIFIER' (uppercase, unique PN per part) so assembly linters accept them;
    # the vendor part number lives in part_sources() / bom().
    NOUNS = {
        "Splice": "SPLICE",
        "Solder": "SOLDER JOINT",
        "Switch": "SWITCH",
        "FFC": "FFC END",
    }

    @staticmethod
    def _clean(text: str) -> str:
        return " ".join(re.sub(r"[^A-Z0-9]+", " ", text.upper()).split())

    def _cable_name(self, seg: Segment, k: int, link: str) -> str:
        return f"{self.prefix}-{seg.name}-{k} CABLE, {self._clean(seg.net or seg.cable.name)}"

    def _conn_name(self, seg: Segment, which: str) -> str:
        e = seg.a if which == "a" else seg.b
        noun = self.NOUNS.get(e.spec.family, "CONNECTOR")
        label = self._clean(e.label or e.spec.family)
        return f"{self.prefix}-{seg.name}{which.upper()} {noun}, {label}"

    def parts(
        self, link: str | None = None, segments: Iterable[str] | None = None
    ) -> list[Part]:
        """Fresh parts (rest-pose world placement) owned by ``link`` (all when None), optionally only for
        the named ``segments``."""
        out: list[Part] = []
        keep = set(segments) if segments is not None else None
        for seg in self.segments:
            if keep is not None and seg.name not in keep:
                continue
            for which, e in (("a", seg.a), ("b", seg.b)):
                if link is None or e.link == link:
                    out.append(
                        _place(
                            ConnectorPart(e.spec, self._conn_name(seg, which)),
                            e.R(),
                            e.point,
                        )
                    )
            path = seg.path()
            for k, (l, i0, i1) in enumerate(_sections(path)):
                if (link is None or l == link) and i1 > i0:
                    out.append(
                        _sweep_part(
                            self._cable_name(seg, k, l), path, i0, i1, seg.cable
                        )
                    )
        return out

    def segment_counts(self, link: str) -> dict[str, int]:
        """Segment name → number of parts it puts on ``link`` (for grouping harness subassemblies)."""
        out: dict[str, int] = {}
        for seg in self.segments:
            n = sum(e.link == link for e in (seg.a, seg.b))
            n += sum(1 for l, i0, i1 in _sections(seg.path()) if l == link and i1 > i0)
            if n:
                out[seg.name] = n
        return out

    def owners(self) -> dict[str, str]:
        """Part name → link (without building geometry)."""
        out = {}
        for seg in self.segments:
            out[self._conn_name(seg, "a")] = seg.a.link
            out[self._conn_name(seg, "b")] = seg.b.link
            for k, (l, i0, i1) in enumerate(_sections(seg.path())):
                if i1 > i0:
                    out[self._cable_name(seg, k, l)] = l
        return out

    def part_sources(self) -> dict[str, dict]:
        """Part name → purchased-part record (part_number, mass_g, price_usd, source, verify) for
        mass properties / BOM tooling: housings incl. their crimps, cable sections by length.
        """
        out = {}
        for seg in self.segments:
            for which, e in (("a", seg.a), ("b", seg.b)):
                sp = e.spec
                n_t = (seg.terminals_per_end or seg.cable.n) if sp.terminal else 0
                out[self._conn_name(seg, which)] = dict(
                    part_number=sp.part_number,
                    mass_g=sp.mass_g + sp.terminal_mass_g * n_t,
                    price_usd=sp.price_usd,
                    source=sp.source,
                    verify=sp.verify,
                )
            path = seg.path()
            for k, (l, i0, i1) in enumerate(_sections(path)):
                if i1 > i0:
                    L = float(path.s[i1] - path.s[i0])
                    out[self._cable_name(seg, k, l)] = dict(
                        part_number=seg.cable.part_number or seg.cable.name,
                        mass_g=seg.cable.g_per_m() * L / 1000,
                        price_usd=None,
                        source="",
                        verify=(),
                    )
        return out

    def links(self) -> set[str]:
        return set(self.owners().values())

    def add_hole(
        self, part: str, center, d: float, why: str = "", axis=(0.0, 0.0, 1.0)
    ) -> None:
        """A clearance hole/slot not tied to a waypoint (e.g. a plug that passes through a plate)."""
        self.extra_holes.append(
            dict(
                part=part,
                center=tuple(round(float(c), 1) for c in center),
                d=float(d),
                segment=why,
                axis=tuple(float(v) for v in axis),
            )
        )

    def holes(self) -> list[dict]:
        """Pass-through holes the routing needs in other parts (feed back into their CAD)."""
        out = list(self.extra_holes)
        for seg in self.segments:
            for it in seg.route:
                if isinstance(it, Via) and it.through:
                    out.append(
                        dict(
                            part=it.through,
                            center=tuple(round(c, 1) for c in it.point),
                            d=round(it.hole_d or seg.cable.bundle_od + 2.0, 1),
                            segment=seg.name,
                            axis=tuple(
                                float(v) for v in (it.hole_axis or (0.0, 0.0, 1.0))
                            ),
                        )
                    )
        return out

    # ------------------------------------------------------------------- reports
    def cut_list(self) -> list[dict]:
        rows = []
        for seg in self.segments:
            L = seg.cut_length()
            rows.append(
                dict(
                    segment=seg.name,
                    net=seg.net,
                    cable=seg.cable.name,
                    awg=seg.cable.awg,
                    conductors=seg.cable.n,
                    colors=seg.cable.colors,
                    centerline_mm=round(seg.length(), 1),
                    cut_mm=L,
                    tol_mm=CUT_STEP,
                    a=f"{seg.a.spec.part_number} @ {seg.a.label or seg.a.link}",
                    b=f"{seg.b.spec.part_number} @ {seg.b.label or seg.b.link}",
                )
            )
        return rows

    def mass_g(self) -> float:
        m = 0.0
        for seg in self.segments:
            m += seg.cable.g_per_m() * seg.cut_length() / 1000
            for e in (seg.a, seg.b):
                m += e.spec.mass_g + e.spec.terminal_mass_g * (
                    seg.terminals_per_end or seg.cable.n if e.spec.terminal else 0
                )
        return m

    def bom(self) -> list[dict]:
        lines: dict[tuple, dict] = {}

        def add(kind, pn, qty, unit, **kw):
            k = (kind, pn, unit)
            row = lines.setdefault(
                k, dict(kind=kind, part_number=pn, qty=0, unit=unit, **kw)
            )
            row["qty"] += qty

        for seg in self.segments:
            for e in (seg.a, seg.b):
                sp = e.spec
                if sp.family not in ("FFC", "Solder") and sp.key != "in_splice":
                    add(
                        "connector",
                        sp.part_number,
                        1,
                        "pcs",
                        price_usd=sp.price_usd,
                        source=sp.source,
                    )
                if sp.terminal:
                    add(
                        "terminal",
                        sp.terminal,
                        seg.terminals_per_end or seg.cable.n,
                        "pcs",
                    )
            c = seg.cable
            if c.flat is not None or c.part_number:
                add(
                    "cable",
                    c.part_number or c.name,
                    1,
                    "pcs",
                    length_mm=seg.cut_length(),
                )
            else:
                for i in range(c.n):
                    color = c.colors[i] if i < len(c.colors) else "black"
                    add(
                        "wire",
                        f"{c.awg} AWG silicone, {color}",
                        seg.cut_length() / 1000,
                        "m",
                    )
        out = list(lines.values())
        for r in out:
            if r["unit"] == "m":
                r["qty"] = round(
                    r["qty"] + 0.05, 2
                )  # +5 cm per reel line for strip waste
        return sorted(out, key=lambda r: (r["kind"], r["part_number"]))

    def summary(self) -> str:
        rows = self.cut_list()
        total = sum(r["cut_mm"] * r["conductors"] for r in rows)
        lines = [
            f"{self.name}: {len(rows)} runs, {total / 1000:.2f} m of conductor, {self.mass_g():.1f} g"
        ]
        for r in rows:
            lines.append(
                f"  {r['segment']:8s} {r['net']:12s} {r['cable']:22s} cut {r['cut_mm']:5.0f} ±{r['tol_mm']:.0f} mm  {r['a']} → {r['b']}"
            )
        return "\n".join(lines)


# ---------------------------------------------------------------------------------- checks
def _f(rule, sev, parts, msg, value=None, threshold=None, **ctx):
    return dict(
        rule=rule,
        severity=sev,
        parts=tuple(parts),
        message=msg,
        value=value,
        threshold=threshold,
        context=ctx,
    )


def check_bend(h: Harness) -> list[dict]:
    """HRN-001: every filleted corner vs the cable's min bend radius (dynamic near joints)."""
    out = []
    for seg in h.segments:
        path = seg.path()
        for c in path.corners:
            if seg.cable.flat is not None and path.normals is not None:
                # a ribbon only bends flat-wise (about its width); bent edgewise it must be folded instead
                i = int(np.clip(c["sample"], 1, len(path.s) - 2))
                ax = np.cross(path.tangents[i - 1], path.tangents[i + 1])
                if np.linalg.norm(ax) > 1e-6 and abs(
                    _unit(ax) @ path.normals[i]
                ) < math.cos(math.radians(30)):
                    out.append(
                        _f(
                            "HRN-001",
                            "warn",
                            (seg.name,),
                            f"ribbon bent edgewise at {np.round(c['point'], 1).tolist()} — fold it (45° crease) or "
                            f"twist the width onto the bend axis",
                            None,
                            None,
                            point=np.round(c["point"], 1).tolist(),
                        )
                    )
            need = seg.cable.min_bend_radius(c["dynamic"])
            if c["radius"] < need - 1e-6:
                out.append(
                    _f(
                        "HRN-001",
                        "error" if c["radius"] < 0.7 * need else "warn",
                        (seg.name,),
                        f"bend R{c['radius']:.1f} < min R{need:.1f} ({'dynamic' if c['dynamic'] else 'static'}) "
                        f"at {np.round(c['point'], 1).tolist()} — legs too short for the corner",
                        round(c["radius"], 2),
                        round(need, 2),
                        point=np.round(c["point"], 1).tolist(),
                    )
                )
    return out


def check_sweep_validity(h: "Harness") -> list[dict]:
    """HRN-009 (error): kernel-valid sweeps for every B-rep kernel (OCCT / Parasolid): each swept arc's centre-line
    radius ≥ SWEEP_R_FACTOR × the profile's outer radius in its bend plane (round: OD/2; ribbon: half the thickness
    bent flat-wise, half the width edgewise), and no piece shorter than SWEEP_MIN_PIECE × the diameter. Below that
    the tube folds through itself (Onshape: SWEEP_SELF_INT) or the spine degenerates."""
    out = []
    for seg in h.segments:
        path, cab = seg.path(), seg.cable
        lmin = min_piece(cab)
        for link, i0, i1 in _sections(path):
            for a, b, kind, r in sweep_pieces(path, i0, i1):
                ln = float(path.s[b] - path.s[a])
                at = np.round(path.points[a], 1).tolist()
                if ln < 0.97 * lmin and not (a == 0 and b == len(path.s) - 1):
                    out.append(
                        _f(
                            "HRN-009",
                            "error",
                            (seg.name, link),
                            f"{kind} piece {ln:.2f} mm < {lmin:.1f} mm "
                            f"(1.5 × Ø) at {at} — sliver sweep",
                            round(ln, 2),
                            round(lmin, 2),
                            point=at,
                        )
                    )
                if kind == "arc" and r is not None:
                    if cab.flat is None:
                        ro = cab.bundle_od / 2
                    else:
                        m = (a + b) // 2
                        ax = np.cross(path.tangents[a], path.tangents[b])
                        c = (
                            abs(_unit(ax) @ path.normals[m])
                            if np.linalg.norm(ax) > 1e-9
                            else 1.0
                        )
                        ro = cab.flat[1] / 2 * c + cab.flat[0] / 2 * (1 - c)
                    if r < SWEEP_R_FACTOR * ro - 1e-6:
                        out.append(
                            _f(
                                "HRN-009",
                                "error",
                                (seg.name, link),
                                f"bend R{r:.2f} < {SWEEP_R_FACTOR} × profile "
                                f"radius {ro:.2f} at {at} — the swept tube self-intersects",
                                round(r, 2),
                                round(SWEEP_R_FACTOR * ro, 2),
                                point=at,
                            )
                        )
    return out


def _box_points(e: End, shrink: float = 0.3, n: int = 4) -> np.ndarray:
    sp = e.spec
    g = [
        np.linspace(-(w / 2 - shrink), w / 2 - shrink, n)
        for w in (sp.width, sp.thickness)
    ]
    zs = np.linspace(shrink, max(sp.length - shrink, shrink), n)
    loc = np.array([(x, y, z) for x in g[0] for y in g[1] for z in zs])
    return loc @ e.R().T + np.asarray(e.point, float)


class _Solid:
    """A part mesh for the geometric checks: ``vertices``/``triangles`` → trimesh + libigl arrays.

    Needs the ``harness-checks`` extra (trimesh, libigl). Any object with ``vertices`` and
    ``triangles`` works (e.g. a ``cadbuildr.motion`` PartMesh).
    """

    def __init__(self, mesh):
        import trimesh

        self.name = getattr(mesh, "name", "")
        self.tm = trimesh.Trimesh(mesh.vertices, mesh.triangles, process=True)
        self.watertight = bool(self.tm.is_watertight)
        self.V = np.ascontiguousarray(self.tm.vertices, dtype=np.float64)
        self.F = np.ascontiguousarray(self.tm.faces, dtype=np.int64)
        self.box = np.array([self.V.min(0), self.V.max(0)])

    def bounds(self, R=None, t=None) -> np.ndarray:
        if R is None:
            return self.box
        v = self.V @ np.asarray(R).T + t
        return np.array([v.min(0), v.max(0)])

    def inside(self, pts: np.ndarray, chunk: int = 250_000) -> np.ndarray:
        """Generalized winding number (robust on open meshes too)."""
        import igl

        pts = np.ascontiguousarray(pts, dtype=np.float64)
        out = np.empty(len(pts), bool)
        for i in range(0, len(pts), chunk):
            out[i : i + chunk] = (
                np.abs(igl.fast_winding_number(self.V, self.F, pts[i : i + chunk]))
                > 0.5
            )
        return out


def check_parts(
    h: Harness, meshes: Mapping, ignore: Iterable[str] = (), step: float = 1.0
) -> list[dict]:
    """HRN-002: cable centre line (error) / jacket ring at 0.8·r (warn) / connector housing (error)
    inside a solid part mesh, at rest.

    ``meshes``: part name → object with ``vertices``/``triangles`` (e.g. a cadbuildr.motion PartMesh) in
    rest-pose world mm. Harness parts, ``ignore``, a segment's ``allow`` and an end's ``host`` are
    skipped; declared pass-throughs (``Via.through``) clear a hole-sized sphere in that part.
    """
    own = set(h.owners()) | set(ignore)
    solids = {
        n: _Solid(m)
        for n, m in meshes.items()
        if n not in own and not n.startswith(h.prefix + "-")
    }
    boxes = {n: s.bounds() for n, s in solids.items()}

    def hits(sol, pts, rad):
        # Open meshes (shells lofted open at the bottom) have no inside: a winding-number test
        # flags everything under the dome, so treat them as a surface the cable must not touch.
        if (
            sol.watertight
        ):  # winding number: trimesh's ray-parity `contains` misfires inside hollow shells
            import igl

            w = igl.fast_winding_number(
                sol.V, sol.F, np.ascontiguousarray(pts, dtype=np.float64)
            )
            return np.abs(w) > 0.5
        import trimesh

        return trimesh.proximity.closest_point(sol.tm, pts)[1] < rad

    out = [
        _f(
            "HRN-002",
            "info",
            (n,),
            "mesh not watertight — checked as a surface (touch ≤ cable radius), not a volume",
        )
        for n, sol in solids.items()
        if not sol.watertight
    ]
    for seg in h.segments:
        path = seg.path(step=step)
        r = seg.cable.bundle_od / 2
        holes = [
            (
                it.through,
                np.asarray(it.point, float),
                (it.hole_d or seg.cable.bundle_od + 2.0) / 2 + 1.0,
            )
            for it in seg.route
            if isinstance(it, Via) and it.through
        ] + [
            (hl["part"], np.asarray(hl["center"], float), hl["d"] / 2 + 1.0)
            for hl in h.extra_holes
        ]
        keep = (path.s > 0.5) & (path.s < path.length - 0.5)
        X, T, S = path.points[keep], path.tangents[keep], path.s[keep]
        W, wi = _ribbon_points(
            path, seg.cable, np.where(keep)[0]
        )  # a ribbon's width too, not just its centre line
        if len(W):
            X, T, S = (
                np.concatenate([X, W]),
                np.concatenate([T, path.tangents[wi]]),
                np.concatenate([S, path.s[wi]]),
            )
        ring = []
        for k in range(6):
            a = 2 * math.pi * k / 6
            ring.append(
                np.array(
                    [
                        (
                            _any_perp(t) * math.cos(a)
                            + np.cross(t, _any_perp(t)) * math.sin(a)
                        )
                        * 0.8
                        * r
                        for t in T
                    ]
                )
            )
        for n, sol in solids.items():
            if n in seg.allow:
                continue
            lo, hi = boxes[n]
            for e, which in ((seg.a, "A"), (seg.b, "B")):
                if e.host == n:
                    continue
                q = _box_points(e)
                inb = np.all((q > lo) & (q < hi), axis=1)
                for pn, c, rad in holes:
                    if pn == n:
                        inb &= np.linalg.norm(q - c, axis=1) > rad
                if inb.any() and hits(sol, q[inb], 0.3).any():
                    out.append(
                        _f(
                            "HRN-002",
                            "error",
                            (f"{seg.name}{which} {e.spec.part_number}", n),
                            f"connector housing at {np.round(e.point, 1).tolist()} clashes with the part",
                            None,
                            None,
                        )
                    )
            near = np.all((X > lo - r) & (X < hi + r), axis=1)
            if (
                seg.a.host == n
            ):  # the run may leave its own board through the board's keep-out
                near &= S > 15.0
            if seg.b.host == n:
                near &= S < path.length - 15.0
            for pn, c, rad in holes:
                if pn == n:
                    near &= np.linalg.norm(X - c, axis=1) > rad
            if not near.any():
                continue
            ins = np.zeros(len(X), bool)
            ins[near] = hits(sol, X[near], r)
            if ins.any():
                ln = (
                    float(len(np.unique(np.round(S[ins], 3)))) * step
                )  # length along the run (ribbon lines counted once)
                out.append(
                    _f(
                        "HRN-002",
                        "error",
                        (seg.name, n),
                        f"centre line runs {ln:.0f} mm inside the part (from s={S[ins][0]:.0f} mm, "
                        f"near {np.round(X[ins][0], 1).tolist()})",
                        ln,
                        0.0,
                        first=np.round(X[ins][0], 1).tolist(),
                    )
                )
                continue
            graze = np.zeros(len(X), bool)
            idx = np.where(near)[0]
            for rp in ring:
                graze[idx] |= (
                    hits(sol, X[idx] + rp[idx], 0.0) if sol.watertight else False
                )
            if graze.sum() * step > 2.0:
                out.append(
                    _f(
                        "HRN-002",
                        "warn",
                        (seg.name, n),
                        f"jacket grazes the part over {graze.sum() * step:.0f} mm near {np.round(X[graze][0], 1).tolist()}",
                        float(graze.sum()) * step,
                        2.0,
                    )
                )
    return out


def _chain(robot, a: str, b: str) -> list:
    """Joints on the tree path between links a and b."""

    def up(l):
        out = []
        j = robot.parent_joint(l)
        while j is not None:
            out.append(j)
            j = robot.parent_joint(j.parent)
        return out

    ua, ub = up(a), up(b)
    na, nb = {j.name for j in ua}, {j.name for j in ub}
    return [j for j in ua if j.name not in nb] + [j for j in ub if j.name not in na]


def check_joints(h: Harness, robot, steps: int = 9, margin: float = 2.0) -> list[dict]:
    """HRN-003: for every joint crossing, the straight distance between the last waypoint on one
    link and the first on the next, over the joints' range, must stay ``margin`` below the free
    span actually modelled between them (a cable cannot stretch). Crossings of moving joints
    without a ServiceLoop are warned."""
    import itertools

    out = []
    for seg in h.segments:
        ctrl = seg.control()
        path = seg.path()
        stations = path.stations
        for i in range(len(ctrl) - 1):
            (pa, la, _, loop_a), (pb, lb, _, loop_b) = ctrl[i], ctrl[i + 1]
            if la == lb:
                continue
            joints = [
                j for j in _chain(robot, la, lb) if j.kind != "fixed" and j.limits
            ]
            if not joints:
                continue
            # free span: the whole loop when the crossing sits in one (its first to last via), else this leg
            i0, i1 = i, i + 1
            while i0 > 0 and ctrl[i0 - 1][3] and (ctrl[i0][3] or loop_a):
                i0 -= 1
            while i1 < len(ctrl) - 1 and ctrl[i1 + 1][3] and (ctrl[i1][3] or loop_b):
                i1 += 1
            (pa, la), (pb, lb) = (ctrl[i0][0], ctrl[i0][1]), (ctrl[i1][0], ctrl[i1][1])
            free = stations[i1] - stations[i0]
            names = "+".join(j.name for j in joints)
            if not (loop_a or loop_b):
                out.append(
                    _f(
                        "HRN-003",
                        "warn",
                        (seg.name, names),
                        f"crosses {names} without a service loop",
                        None,
                        None,
                    )
                )
            worst, worst_pose = 0.0, {}
            grids = [np.linspace(j.limits[0], j.limits[1], steps) for j in joints]
            combos = (
                list(itertools.product(*[[g[0], g[len(g) // 2], g[-1]] for g in grids]))
                if len(joints) > 1
                else [(v,) for v in grids[0]]
            )
            for vals in combos:
                pose = {j.name: float(v) for j, v in zip(joints, vals)}
                fk = robot.fk(pose)
                d = float(
                    np.linalg.norm(
                        np.array(fk[la].apply(pa)) - np.array(fk[lb].apply(pb))
                    )
                )
                if d > worst:
                    worst, worst_pose = d, pose
            if worst > free - margin:
                out.append(
                    _f(
                        "HRN-003",
                        "error",
                        (seg.name, names),
                        f"free span {free:.0f} mm across {names} is pulled to ≥{worst:.0f} mm "
                        f"(+{worst - free + margin:.0f} mm short) at {({k: round(math.degrees(v)) for k, v in worst_pose.items()})}°",
                        round(worst, 1),
                        round(free - margin, 1),
                        pose=worst_pose,
                    )
                )
    return out


@dataclass(frozen=True)
class ThermalRule:
    """HRN-004 with a current time series: a contact / wire heats with the RMS current over a thermal window, so the
    rating applies to the worst ``window_s`` RMS; short peaks above the rating are allowed up to ``peak_factor`` ×
    rating for at most ``peak_s`` continuously. An engineering assumption (thermal time constant ≫ ``peak_s``) when the
    datasheet gives no overload rating: state it in the design's decision log and verify on hardware.
    """

    window_s: float = 1.0
    peak_factor: float = 2.0
    peak_s: float = 0.5


@dataclass
class CurrentSeries:
    """Sampled current per run (A, one conductor), e.g. from simulated rollouts: ``traces[segment]`` is a list of 1-D
    arrays (one per motion / seed) sampled every ``dt`` seconds. Runs not listed fall back to the static check.
    """

    dt: float
    traces: dict = field(default_factory=dict)


def trace_stats(trace, dt: float, rating: float, window_s: float = 1.0) -> dict:
    """Worst ``window_s`` RMS, peak, and the longest continuous time above ``rating`` of one current trace."""
    c = np.abs(np.asarray(trace, float))
    if c.size == 0:
        return dict(rms=0.0, peak=0.0, over_s=0.0)
    w = max(1, int(round(window_s / dt)))
    sq = c**2
    rms = float(
        np.sqrt(
            np.convolve(sq, np.ones(w) / w, "valid").max() if c.size >= w else sq.mean()
        )
    )
    run = best = 0
    for v in c > rating:
        run = run + 1 if v else 0
        best = max(best, run)
    return dict(rms=rms, peak=float(c.max()), over_s=best * dt)


def check_thermal(
    name, traces, dt: float, rating: float, what: str, parts, rule: ThermalRule
) -> list[dict]:
    """HRN-004 (time series) for one rating: worst-window RMS ≤ rating, peaks ≤ peak_factor × rating, each excursion
    above the rating ≤ peak_s."""
    st = [trace_stats(t, dt, rating, rule.window_s) for t in traces]
    rms, peak, over = (max(x[k] for x in st) for k in ("rms", "peak", "over_s"))
    out = []
    if rms > rating:
        out.append(
            _f(
                "HRN-004",
                "error",
                parts,
                f"{rms:.2f} A RMS over {rule.window_s:g} s > {rating} A {what}",
                round(rms, 2),
                rating,
            )
        )
    if peak > rule.peak_factor * rating:
        out.append(
            _f(
                "HRN-004",
                "error",
                parts,
                f"{peak:.2f} A peak > {rule.peak_factor:g} × {rating} A {what}",
                round(peak, 2),
                rule.peak_factor * rating,
            )
        )
    if over > rule.peak_s:
        out.append(
            _f(
                "HRN-004",
                "error",
                parts,
                f"{over:.2f} s continuously above the {rating} A {what} (> {rule.peak_s:g} s)",
                round(over, 2),
                rule.peak_s,
            )
        )
    if not out:
        out.append(
            _f(
                "HRN-004",
                "info",
                parts,
                f"time series: {rms:.2f} A RMS ({rule.window_s:g} s), {peak:.2f} A peak, "
                f"{over:.2f} s above the {rating} A {what}",
                round(rms, 2),
                rating,
            )
        )
    return out


def check_current(
    h: Harness,
    net: PowerNetwork | None = None,
    series: CurrentSeries | None = None,
    rule: ThermalRule | None = None,
) -> list[dict]:
    """HRN-004: run current per conductor vs wire ampacity and connector contact rating. A run with a time series
    (``series``) is judged thermally (:class:`ThermalRule`); the others by their static peak current.
    """
    rule = rule or ThermalRule()
    out = []
    for seg in h.segments:
        c = seg.cable
        traces = series.traces.get(seg.name) if series is not None else None
        if traces:
            if c.awg is not None:
                out += check_thermal(
                    seg.name,
                    traces,
                    series.dt,
                    AMPACITY.get(c.awg, 0.0),
                    f"{c.awg} AWG ampacity",
                    (seg.name,),
                    rule,
                )
            seen = set()
            for e in (seg.a, seg.b):
                r = e.spec.contact_a
                if r is not None and e.spec.part_number not in seen:
                    seen.add(e.spec.part_number)
                    out += check_thermal(
                        seg.name,
                        traces,
                        series.dt,
                        r,
                        "contact rating",
                        (seg.name, e.spec.part_number),
                        rule,
                    )
        else:
            i = seg.current(net)
            if i > 0:
                if c.awg is not None:
                    amp = AMPACITY.get(c.awg, 0.0)
                    if i > amp:
                        out.append(
                            _f(
                                "HRN-004",
                                "error",
                                (seg.name,),
                                f"{i:.1f} A on {c.awg} AWG > {amp} A ampacity",
                                round(i, 2),
                                amp,
                            )
                        )
                for e in (seg.a, seg.b):
                    r = e.spec.contact_a
                    if r is not None and i > r:
                        out.append(
                            _f(
                                "HRN-004",
                                "error",
                                (seg.name, e.spec.part_number),
                                f"{i:.1f} A > {r} A contact rating",
                                round(i, 2),
                                r,
                            )
                        )
        for e in (seg.a, seg.b):
            lo_hi = e.spec.awg_range
            if lo_hi and c.awg is not None and not (lo_hi[1] <= c.awg <= lo_hi[0]):
                out.append(
                    _f(
                        "HRN-004",
                        "error",
                        (seg.name, e.spec.part_number),
                        f"{c.awg} AWG outside the terminal's AWG {lo_hi[1]}–{lo_hi[0]} range",
                        c.awg,
                        None,
                    )
                )
    return out


def check_unverified(h: Harness) -> list[dict]:
    seen, out = set(), []
    for seg in h.segments:
        for e in (seg.a, seg.b):
            sp = e.spec
            if sp.verify and sp.key not in seen:
                seen.add(sp.key)
                out.append(
                    _f(
                        "HRN-005",
                        "info",
                        (sp.part_number,),
                        "verify: " + ", ".join(sp.verify),
                    )
                )
    return out


RIBBON_SPAN = (
    -0.48,
    -0.24,
    0.24,
    0.48,
)  # flat cables: extra sample lines across the width (× width; edges kept 2 % in)


def _ribbon_points(path: "Path", cable: CableSpec, sel=None):
    """A ribbon's width as sample lines: the centre line offset along the ribbon's width direction (``path.normals``)
    to ``RIBBON_SPAN`` × its width. Empty for round cables (their radius covers them).
    """
    if cable.flat is None or path.normals is None:
        return np.zeros((0, 3)), np.zeros(0, int)
    idx = np.arange(len(path.points)) if sel is None else np.asarray(sel)
    P = [
        path.points[idx] + path.normals[idx] * (f * cable.flat[0]) for f in RIBBON_SPAN
    ]
    return np.concatenate(P), np.tile(idx, len(RIBBON_SPAN))


def _samples(h: Harness, step: float = 1.5):
    """Per segment: (points, links, radius, end exits) of its centre line — plus, for a flat cable, sample lines
    across its width (a 13 mm ribbon is not a 0.15 mm wire)."""
    out = {}
    for seg in h.segments:
        p = seg.path(step=step)
        W, wi = _ribbon_points(p, seg.cable)
        L = np.array(p.links)
        out[seg.name] = (
            np.concatenate([p.points, W]),
            np.concatenate([L, L[wi]]),
            seg.cable.bundle_od / 2,
            [
                seg.a.exit(),
                seg.b.exit(),
                np.asarray(seg.a.point, float),
                np.asarray(seg.b.point, float),
            ],
        )
    return out


def _pair_clash(Pa, ra, Pb, rb, tol: float):
    """Indices of points of A closer than ra + rb − tol to B (brute force, chunked)."""
    from scipy.spatial import cKDTree

    tree = cKDTree(Pb)
    d, _ = tree.query(Pa)
    return np.where(d < ra + rb - tol)[0], d


def check_cable_pairs(
    h: Harness, tol: float = 0.3, near_end: float = 10.0, bundles=()
) -> list[dict]:
    """HRN-006: two cables interpenetrate at rest (centre lines closer than the sum of radii − ``tol``).
    Runs that share an end (splice / board) are exempt within ``near_end`` mm of it; ``bundles`` lists
    groups of segment names tied together (they may touch, still not interpenetrate by more than ``tol``).
    """
    S = _samples(h)
    out = []
    names = list(S)
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            Pa, La, ra, Ea = S[a]
            Pb, Lb, rb, Eb = S[b]
            lo = np.maximum(Pa.min(0), Pb.min(0)) - (ra + rb)
            hi = np.minimum(Pa.max(0), Pb.max(0)) + (ra + rb)
            if np.any(hi < lo):
                continue
            idx, d = _pair_clash(Pa, ra, Pb, rb, tol)
            if not len(idx):
                continue
            shared = [e for e in Ea for f in Eb if np.linalg.norm(e - f) < 1.0]
            q = Pa[idx]
            if shared:
                keep = np.all(
                    [np.linalg.norm(q - e, axis=1) > near_end for e in shared], axis=0
                )
                idx = idx[keep]
            if len(idx):
                pen = float(ra + rb - d[idx].min())
                out.append(
                    _f(
                        "HRN-006",
                        "error",
                        (a, b),
                        f"cables interpenetrate {pen:.1f} mm over {len(idx) * 1.5:.0f} mm near "
                        f"{np.round(Pa[idx[0]], 1).tolist()}",
                        round(pen, 2),
                        tol,
                    )
                )
    return out


def check_sweep(
    h: Harness,
    robot,
    meshes: Mapping,
    steps: int = 5,
    tol: float = 0.3,
    ignore: Iterable[str] = (),
) -> list[dict]:
    """HRN-007: over each joint's range (others at rest), cables / parts of the moving subtree against those
    that stay — cable centre line inside a part, or two cables interpenetrating."""
    import igl

    own = robot.part_links()
    skip = set(h.owners()) | set(ignore)
    parts = {
        n: m
        for n, m in meshes.items()
        if n not in skip and not n.startswith(h.prefix + "-") and n in own
    }
    V = {
        n: np.ascontiguousarray(m.vertices, dtype=np.float64) for n, m in parts.items()
    }
    F = {n: np.ascontiguousarray(m.triangles, dtype=np.int64) for n, m in parts.items()}
    box = {n: (v.min(0), v.max(0)) for n, v in V.items()}
    S = _samples(h, step=2.0)
    body = {l: robot.rigid_body(l) for l in robot.links}
    out, seen = [], set()

    def subtree(link):
        kids = {link}
        changed = True
        while changed:
            changed = False
            for j in robot.joints:
                if j.parent in kids and j.child not in kids:
                    kids.add(j.child)
                    changed = True
        return kids

    for j in robot.joints:
        if j.kind == "fixed" or not j.limits:
            continue
        moving = subtree(j.child)
        for v in np.linspace(j.limits[0], j.limits[1], steps):
            if abs(v) < 1e-9:
                continue
            fk = robot.fk({j.name: float(v)})
            posed = {}
            for name, (P, L, r, _) in S.items():
                Q = P.copy()
                mv = np.array([l in moving for l in L])
                for l in set(L[mv]):
                    k = L == l
                    Q[k] = np.array([fk[l].apply(p) for p in P[k]])
                posed[name] = (Q, mv, r)
            # cable (moving part of it) vs static parts, cable (static part) vs moving parts
            for name, (Q, mv, r) in posed.items():
                for pn in parts:
                    pm = own[pn] in moving
                    sel = ~mv if pm else mv
                    if not sel.any():
                        continue
                    X = Q[sel]
                    if pm:  # move the point into the part's rest frame
                        Rr = np.array(fk[own[pn]].R)
                        tt = np.array(fk[own[pn]].t)
                        X = (X - tt) @ Rr
                    lo, hi = box[pn]
                    near = np.all((X > lo - r) & (X < hi + r), axis=1)
                    if not near.any():
                        continue
                    w = igl.fast_winding_number(
                        V[pn], F[pn], np.ascontiguousarray(X[near])
                    )
                    if (np.abs(w) > 0.5).any():
                        key = ("p", name, pn, j.name)
                        if key not in seen:
                            seen.add(key)
                            out.append(
                                _f(
                                    "HRN-007",
                                    "error",
                                    (name, pn),
                                    f"cable runs into the part at {j.name} = {np.degrees(v):.0f}°",
                                    None,
                                    None,
                                    joint=j.name,
                                    angle=float(v),
                                )
                            )
            names = list(posed)
            for i, a in enumerate(names):
                Qa, ma, ra = posed[a]
                for b in names[i + 1 :]:
                    Qb, mb, rb = posed[b]
                    A = Qa[ma] if ma.any() else None
                    B = Qb[~mb] if (~mb).any() else None
                    for X, Y in ((A, Qb[~mb]), (Qa[~ma], Qb[mb] if mb.any() else None)):
                        if X is None or Y is None or not len(X) or not len(Y):
                            continue
                        idx, _ = _pair_clash(X, ra, Y, rb, tol)
                        if len(idx):
                            key = ("c", a, b, j.name)
                            if key not in seen:
                                seen.add(key)
                                out.append(
                                    _f(
                                        "HRN-007",
                                        "error",
                                        (a, b),
                                        f"cables collide at {j.name} = {np.degrees(v):.0f}°",
                                        None,
                                        None,
                                        joint=j.name,
                                        angle=float(v),
                                    )
                                )
    return out


@dataclass(frozen=True)
class EnvBox:
    """Axis-aligned envelope region (rest-pose world mm)."""

    lo: tuple[float, float, float]
    hi: tuple[float, float, float]

    def excess(self, P, r):
        """How far each point's cable surface (centre ± ``r``) sticks out of the box (≤ 0: inside)."""
        lo, hi = np.asarray(self.lo, float), np.asarray(self.hi, float)
        return np.max(np.maximum(lo - (P - r), (P + r) - hi), axis=1)


@dataclass(frozen=True)
class EnvCylinder:
    """Envelope region: within ``radius`` of a joint axis line (optionally between ``span`` along it).
    The shape a cable must keep to cross a joint without sweeping a wide arc."""

    origin: tuple[float, float, float]
    axis: tuple[float, float, float]
    radius: float
    span: tuple[float, float] | None = (
        None  # (s0, s1) along the axis from origin; None = unbounded
    )
    within: "EnvBox | None" = (
        None  # also clipped to this box (e.g. a cover's walls round a joint arc)
    )

    def excess(self, P, r):
        o, a = np.asarray(self.origin, float), _unit(self.axis)
        d = P - o
        t = d @ a
        out = np.linalg.norm(d - np.outer(t, a), axis=1) + r - self.radius
        if self.span is not None:
            out = np.maximum(
                out, np.maximum(self.span[0] - (t - r), (t + r) - self.span[1])
            )
        if self.within is not None:
            out = np.maximum(out, self.within.excess(P, r))
        return out


def check_envelope(h: Harness, tol: float = 0.2) -> list[dict]:
    """HRN-008: a cable leaves its link's declared envelope (``Harness.envelope``), e.g. pokes through a
    fairing / cover or swings outside the arc a neighbouring joint clears. Rest pose; checked per owning link.
    """
    out = []
    if not h.envelopes:
        return out
    for name, (P, L, r, _) in _samples(h).items():
        P = np.asarray(P, float)
        for link, regions in h.envelopes.items():
            k = L == link
            if not k.any() or not regions:
                continue
            ex = np.min(np.stack([reg.excess(P[k], r) for reg in regions]), axis=0)
            bad = np.where(ex > tol)[0]
            if len(bad):
                i = bad[np.argmax(ex[bad])]
                out.append(
                    _f(
                        "HRN-008",
                        "error",
                        (name, link),
                        f"cable leaves the {link} envelope by {ex[i]:.1f} mm over {len(bad) * 1.5:.0f} mm "
                        f"(worst near {np.round(P[k][i], 1).tolist()})",
                        float(ex[i]),
                        tol,
                    )
                )
    return out


def harness_checks(
    h: Harness,
    robot=None,
    meshes=None,
    net: PowerNetwork | None = None,
    series: CurrentSeries | None = None,
    rule: ThermalRule | None = None,
) -> list[dict]:
    out = (
        check_bend(h)
        + check_sweep_validity(h)
        + check_current(h, net, series, rule)
        + check_unverified(h)
        + check_cable_pairs(h)
        + check_envelope(h)
    )
    if robot is not None:
        out += check_joints(h, robot)
    if meshes is not None:
        out += check_parts(h, meshes)
    if robot is not None and meshes is not None:
        out += check_sweep(h, robot, meshes)
    return out
