"""Enclosure hardware: cable glands, PCB spacers, heat-set inserts, button
caps, battery holders, DIN rails and 19-inch rack panels.

Each is a library ``@part`` with typed inputs and ships its interfaces, so
it drops into an enclosure (or any assembly) with ``connect``.
"""

from __future__ import annotations

import math
from typing import ClassVar, Optional, Sequence

from cadbuildr.foundation import (
    Axis,
    Lathe,
    Line,
    Rectangle,
    Sketch,
    Circle,
    Extrusion,
    Hexagon,
    Part,
    Point,
    make_anchor,
)
from cadbuildr.foundation.holes import clearance_diameter
from cadbuildr.foundation.interfaces import (
    Interface,
    NutSeat,
    PlaneFace,
    ScrewHole,
    mate_rule,
)
from cadbuildr.foundation.library import Num, OneOf
from cadbuildr.electronics._library import part  # ids electronics.enclosures:<Class>

from .errors import EnclosureError, FitError
from .features import HEAT_SET, bent_polygon, box, cylinders, plane, rrect, size_d, slab
from .interfaces import DinRailTop, GlandSeat, PanelFeature

BRASS = "#c9a23a"
NYLON_GREY = "#5b6068"
NYLON_BLACK = "#2b2d31"
ALU = "#c4c8ce"
STEEL = "#9aa0a8"
CAP = "#e8e8e8"

# --------------------------------------------------------------------------- #
# Cable glands
# --------------------------------------------------------------------------- #

# Cable glands, from the published sources:
#
# * metric: Lapp SKINTOP ST-M (PA, short thread) [S110]
#   https://media.mmem.com.au/Datasheets/LappKabel/Lapp_Kabel_Skintop_ST-M_Cable_Glands.pdf
#   clamp range, SW (``af``), overall length, thread length. ``height`` above
#   the wall = overall length - thread length (derived). Wall holes: M12 12.2
#   (+/-0.1, Gore, same thread [S112]); M16 / M20 16.2 / 20.2, the top of
#   "16.0 / 20.0 +0.2" (Lapp snippet [S111], unverified); M25 unknown.
# * PG (DIN 40430): OD, hole (top of the range), thread length, example clamp
#   range, pitch [S113][S114]; PG13.5 / PG16 pitch unknown (``p=None``). PG
#   was withdrawn in 2000 for metric EN 50262 [S115]: default to metric.
#
# ``hex`` (flange height) and ``cap`` (dome nut diameter) are drawing values
# only, not in the sources (estimated, pre-map CADbuildr values), as is the
# PG7 / PG9 / PG11 body (SW, cap, height). The PG13.5 / PG16 body is in no
# source, so those rows carry ``af=None``: they cannot be drawn or spaced on
# a wall without your datasheet (``CableGland(thread=, af=, cap=, height=)``).
# M32 is a pre-map estimate kept for back-compat (not in the map, ``src=()``).
GLANDS: dict = {
    "M12": dict(
        d=12.0,
        p=1.5,
        hole=12.2,
        thread=8.0,
        af=15.0,
        hex=4.0,
        cap=15.0,
        height=22.0,
        cable=(3.5, 7.0),
        src=("S110", "S112"),
    ),
    "M16": dict(
        d=16.0,
        p=1.5,
        hole=16.2,
        thread=8.0,
        af=19.0,
        hex=4.5,
        cap=19.0,
        height=26.0,
        cable=(4.5, 10.0),
        src=("S110", "S111"),
    ),
    "M20": dict(
        d=20.0,
        p=1.5,
        hole=20.2,
        thread=9.0,
        af=25.0,
        hex=5.0,
        cap=24.0,
        height=28.0,
        cable=(7.0, 13.0),
        src=("S110", "S111"),
    ),
    "M25": dict(
        d=25.0,
        p=1.5,
        hole=None,
        thread=10.0,
        af=30.0,
        hex=5.5,
        cap=30.0,
        height=30.0,
        cable=(10.0, 17.0),
        src=("S110",),
    ),
    "M32": dict(
        d=32.0,
        p=1.5,
        hole=32.2,
        thread=12.0,
        af=36.0,
        hex=6.0,
        cap=36.0,
        height=33.0,
        cable=(18.0, 25.0),
        src=(),
    ),
    "PG7": dict(
        d=12.5,
        p=1.27,
        hole=12.7,
        thread=7.0,
        af=15.0,
        hex=4.0,
        cap=15.0,
        height=19.0,
        cable=(3.0, 6.5),
        src=("S113", "S114"),
    ),
    "PG9": dict(
        d=15.2,
        p=1.41,
        hole=15.4,
        thread=8.0,
        af=19.0,
        hex=4.5,
        cap=18.0,
        height=21.0,
        cable=(4.0, 8.0),
        src=("S113", "S114"),
    ),
    "PG11": dict(
        d=18.6,
        p=1.41,
        hole=18.8,
        thread=8.0,
        af=22.0,
        hex=5.0,
        cap=21.0,
        height=23.0,
        cable=(5.0, 10.0),
        src=("S113", "S114"),
    ),
    "PG13.5": dict(
        d=20.4,
        p=None,
        hole=20.6,
        thread=8.0,
        af=None,
        hex=None,
        cap=None,
        height=None,
        cable=(6.0, 12.0),
        src=("S113", "S114"),
    ),
    "PG16": dict(
        d=22.5,
        p=None,
        hole=22.7,
        thread=9.0,
        af=None,
        hex=None,
        cap=None,
        height=None,
        cable=(10.0, 14.0),
        src=("S113", "S114"),
    ),
}
# Lapp ST-M long-thread (ISO) variant thread lengths [S110].
GLAND_LONG_THREAD = {"M12": 15.0, "M16": 12.0, "M20": 13.0, "M25": 13.0}
GLAND_SOURCES = {
    "S110": "https://media.mmem.com.au/Datasheets/LappKabel/Lapp_Kabel_Skintop_ST-M_Cable_Glands.pdf",
    "S111": "https://www.soselectronic.com/docs/1/1937/T21%20Thread%20dimensions%20for%20cable%20glands_Tightening%20torques%20and%20installation%20dimensions%20for%20cable%20glands.pdf",
    "S112": "https://kr.gore.com/system/files/2025-04/gore-ptv-screwin-datasheet-en.pdf",
    "S113": "https://viox.com/cable-gland-size-chart/",
    "S114": "https://wikipedia.com/wiki/Panzergewinde",
    "S115": "https://library.e.abb.com/public/9302afd75f1c459093f2d71403e9e356/Info_29.pdf",
}


def gland_spec(thread: str, need: Sequence[str] = ()) -> dict:
    """The ``GLANDS`` row of ``thread``; ``UnknownValueError`` when one of the
    ``need`` figures is unknown in the sources (M25 hole, PG body, PG13.5 /
    PG16 pitch)."""
    from cadbuildr.electronics.batteries.errors import UnknownValueError

    if thread not in GLANDS:
        raise EnclosureError(f"Unknown gland {thread!r}; pick one of {list(GLANDS)}")
    g = GLANDS[thread]
    missing = [k for k in need if g.get(k) is None]
    if missing:
        what = {
            "hole": "wall hole",
            "af": "body (SW / cap / height)",
            "p": "thread pitch",
            "height": "body height",
            "cap": "cap diameter",
            "hex": "flange height",
        }
        raise UnknownValueError(
            f"{thread} gland: {', '.join(what.get(k, k) for k in missing)} unknown in the sources"
            f"; pass them from your gland's datasheet (CableGland(thread=..., "
            + ", ".join(f"{k}=..." for k in missing)
            + ")) or use a metric Lapp ST-M size"
        )
    return g


def gland_for(cable_od: float, series: str = "metric") -> str:
    """Smallest sourced gland whose clamp range holds a cable of measured
    outside diameter ``cable_od`` (mm). ``series`` ``metric`` (Lapp ST-M,
    the default: PG is withdrawn [S115]) or ``pg``. Measure the cable (or read
    its datasheet): a gauge name is not an OD."""
    od = float(cable_od)
    pool = [
        (k, g)
        for k, g in GLANDS.items()
        if g["src"] and (k.startswith("PG") == (series == "pg"))
    ]
    if series not in ("metric", "pg"):
        raise EnclosureError(f"series must be 'metric' or 'pg', got {series!r}")
    fits = [k for k, g in pool if g["cable"][0] <= od <= g["cable"][1]]
    if not fits:
        ranges = ", ".join(f"{k} {g['cable'][0]:g}-{g['cable'][1]:g}" for k, g in pool)
        raise FitError(f"no {series} gland clamps a {od:g} mm cable ({ranges} mm)")
    return min(fits, key=lambda k: GLANDS[k]["d"])


def thread_minor(d: float, p: Optional[float], pg: bool) -> float:
    """External thread minor diameter: ISO 68-1 ``d - 1.22687 p`` (60 deg),
    DIN 40430 PG ``d - 1.1918 p`` (80 deg, depth 0.5959 p). Raises
    ``UnknownValueError`` when the pitch is unknown (PG13.5 / PG16)."""
    if p is None:
        from cadbuildr.electronics.batteries.errors import UnknownValueError

        raise UnknownValueError(
            f"thread pitch of the {d:g} mm PG thread is unknown"
        )
    return d - (1.1918 if pg else 1.22687) * p


@part(
    category="Hardware/Cable glands",
    name="Cable gland",
    standard="Lapp SKINTOP ST-M nylon gland, ISO 261 metric / DIN 40430 PG thread",
    configurations={
        "M16 (4.5-10 mm cable)": dict(thread="M16"),
        "PG7": dict(thread="PG7"),
    },
)
class CableGland(Part):
    """Nylon cable gland: threaded body through the wall, hex flange with an
    O-ring groove, dome compression nut with the seal insert, open bore.

    Frame: ``seat`` at the origin (flange underside, against the wall's outer
    face), the thread along +Z into the wall, hex and dome nut above (-Z
    side). ``GlandSeat`` on ``seat`` mates a wall's ``GlandHole``.

    The thread is cosmetic (axisymmetric V rings at the real pitch with the
    real major / minor diameters; a plain cylinder when the pitch is unknown,
    PG13.5 / PG16); a helical thread would need the kernel's ``Thread``
    sweep, which no viewer kernel renders reliably on nylon parts here.

    Sourced: thread, thread length, clamp range, SW and overall
    length of the metric ST-M sizes [S110]. Drawing-only estimates: hex
    height and dome diameter. ``af`` / ``cap`` / ``height`` / ``hex``
    override the table (required for PG13.5 / PG16, whose body is unknown:
    ``UnknownValueError`` without them). ``self.cable`` is the clamp range.

    Example::

        from cadbuildr.electronics.enclosures import CableGland

        CableGland(thread="M16")

    Args:
        thread: thread size (the wall hole follows the GLANDS table).
        color: grey or black nylon.
        af: width across the flats of the hex (mm); needed for PG13.5 / PG16.
        cap: dome nut diameter (mm); needed for PG13.5 / PG16.
        height: height above the wall (mm); needed for PG13.5 / PG16.
        hex: height of the hex flange (mm); needed for PG13.5 / PG16.
    """

    GLANDS: ClassVar[dict] = GLANDS

    def __init__(
        self,
        thread: OneOf[GLANDS] = "M16",
        color: OneOf[["grey", "black"]] = "grey",
        af: Optional[float] = None,
        cap: Optional[float] = None,
        height: Optional[float] = None,
        hex: Optional[float] = None,
    ):
        color = pick("color", color, ['grey', 'black'])
        given = {
            k: v
            for k, v in dict(af=af, cap=cap, height=height, hex=hex).items()
            if v is not None
        }
        g = dict(gland_spec(thread))
        g.update({k: float(v) for k, v in given.items()})
        if any(g[k] is None for k in ("af", "cap", "height", "hex")):
            gland_spec(
                thread, need=[k for k in ("af", "cap", "height", "hex") if g[k] is None]
            )
        self.thread, self.spec, self.cable = thread, g, g["cable"]
        pg = thread.startswith("PG")
        r_maj = g["d"] / 2.0
        r_min = (thread_minor(g["d"], g["p"], pg) if g["p"] else g["d"]) / 2.0
        rb = g["cable"][1] / 2.0 + 0.3  # bore: the largest cable
        if rb >= min(r_min, r_maj) - 0.8:
            raise EnclosureError(f"{thread}: bore {2 * rb} mm leaves no thread wall")
        L, p, hh, H = g["thread"], g["p"], g["hex"], g["height"]
        rc, dr = g["cap"] / 2.0, min(g["cap"] / 2.0 - rb - 1.0, 3.0)
        self.thread_diameters = (g["d"], 2 * r_min if g["p"] else None)

        # body of revolution: thread rings, flange core, dome nut (one profile)
        s = Sketch(self.xz())
        pen = s.pencil
        pen.move_to(rb, L)
        if p:
            pen.line_to(r_min, L)
            z = L
            while z - p > 1e-6:
                pen.line_to(r_maj, z - p / 2.0)
                pen.line_to(r_min, z - p)
                z -= p
            pen.line_to(r_min, 0.0)
        else:  # pitch unknown: plain cylinder at the major diameter
            pen.line_to(r_maj, L)
            pen.line_to(r_maj, 0.0)
        pen.line_to(rc * 0.9, 0.0)
        pen.line_to(rc * 0.9, -hh)
        pen.line_to(rc, -hh)
        pen.line_to(rc, -(H - dr))
        pen.arc_to(rc - dr, -H, dr)
        pen.line_to(rb, -H)
        shape = pen.close()
        self.add_operation(Lathe(shape, Axis(Line(s.origin, Point(s, 0.0, 1.0)))))
        # hex flange around the core, bore through it
        sk = Sketch(self.xy())
        self.add_operation(
            Extrusion(
                Hexagon(center=Point(sk, 0.0, 0.0), radius=g["af"] / math.sqrt(3.0)),
                0.0,
                -hh,
            )
        )
        cylinders(self, [(0.0, 0.0)], rb, -hh - 0.01, 0.01, cut=True)
        # O-ring groove in the flange underside (the seal against the wall)
        ro = (g["hole"] or g["d"]) / 2.0 + 1.6
        s2 = Sketch(self.xz())
        groove = Rectangle.from_center_and_sides(Point(s2, ro, -0.4), 1.6, 0.8)
        self.add_operation(
            Lathe(groove, Axis(Line(s2.origin, Point(s2, 0.0, 1.0))), cut=True)
        )
        self.paint(NYLON_GREY if color == "grey" else NYLON_BLACK)
        seat = self.add_anchor(make_anchor("seat", (0.0, 0.0, 0.0)))
        self.add_interface(GlandSeat(thread=thread, max_wall=g["thread"]), seat)
        self.add_anchor(make_anchor("cable_in", (0.0, 0.0, -g["height"]), z_down=True))

    def holds(self, cable_od: float) -> bool:
        """True when a cable of outside diameter ``cable_od`` is in the clamp range."""
        return self.cable[0] <= float(cable_od) <= self.cable[1]


# --------------------------------------------------------------------------- #
# Membrane (pressure-equalisation) and degassing vents
# --------------------------------------------------------------------------- #

# Gore PolyVent screw-in vents [S112]
# https://kr.gore.com/system/files/2025-04/gore-ptv-screwin-datasheet-en.pdf ;
# M12 envelope 15.55 x dia 17 [S121] https://uk.rs-online.com/web/p/enclosure-ventilation/2821505 .
# ``airflow`` ml/min at 70 mbar; ``torque`` N.m; ``hole`` the wall hole.
# Unknown in the sources: the M6 envelope, every thread length, the housing
# chamfer size the M12 needs.
MEMBRANE_VENTS: dict = {
    "M6": dict(
        thread="M6x0.75",
        hole=6.2,
        hole_tol=0.1,
        sw=10.0,
        torque=(0.2, 0.4),
        airflow=300.0,
        envelope=None,
        oring=None,
        chamfer=False,
        src=("S112",),
    ),
    "M12": dict(
        thread="M12x1.5",
        hole=12.2,
        hole_tol=0.1,
        sw=16.0,
        torque=(0.6, 0.8),
        airflow=450.0,
        envelope=(15.55, 17.0),
        oring=(10.0, 2.0),
        chamfer=True,
        src=("S112", "S121"),
    ),
}
# Gore High Airflow M12 4000 ml/min (PRO 7600) [S112]: same hole, envelope unknown.
MEMBRANE_VENT_HIGH_AIRFLOW_M12 = (4000.0, 7600.0)

# Degassing (thermal-runaway) vents. No product dimension is
# public (the 16 mm hole in the Gore tests is a fixture [S123][S124]), so
# the wall hole must come from your vent's datasheet.
DEGASSING_VENTS: dict = {
    "Gore MultiVent": dict(
        opens_mbar=50.0,
        flow_l_s=50.0,
        at_mbar=180.0,
        reseals=True,
        equalise_l_h=1200.0,
        equalise_at_mbar=100.0,
        hole=None,
        src=("S122",),
    ),
    "Gore dual-function evacuation vent": dict(
        opens_mbar=150.0,
        opens_tol_mbar=50.0,
        flow_l_s=30.0,
        ip="IP68",
        hole=None,
        src=("S123", "S124"),
    ),
}


def membrane_vent_spec(size: str) -> dict:
    if size not in MEMBRANE_VENTS:
        raise EnclosureError(
            f"Unknown membrane vent {size!r}; pick one of {list(MEMBRANE_VENTS)}"
        )
    return MEMBRANE_VENTS[size]


@part(
    category="Hardware/Vents",
    name="Membrane vent",
    standard="Gore PolyVent Standard screw-in vent (M12 x 1.5)",
    configurations={"M12": dict(size="M12")},
)
class MembraneVent(Part):
    """A screw-in membrane vent: equalises the pressure of a sealed case
    without letting water or dust in (no airflow). Drawn as the sourced
    envelope (dia 17 x 15.55 mm for the M12 [S121]) standing on the wall's
    outer face; the thread length is unknown and is not drawn.

    Frame: ``seat`` at the origin (underside on the wall's outer face, +Z
    into the wall), the body on -Z. ``VentSeat`` on ``seat`` mates a
    ``VentHole``. ``self.spec`` carries hole 12.2 +/-0.1, SW 16, 0.7 +/-0.1
    N.m, 450 ml/min at 70 mbar and the 10 x 2 O-ring [S112]. The M6 envelope
    is unknown: ``MembraneVent(size="M6")`` raises ``UnknownValueError``
    (its wall hole, 6.2 mm, can still be cut).

    Args:
        size: ``M12`` (``M6``: envelope unknown).
    """

    def __init__(self, size: OneOf[["M12", "M6"]] = "M12"):
        from cadbuildr.electronics.batteries.errors import UnknownValueError
        from .interfaces import VentSeat

        v = membrane_vent_spec(size)
        if v["envelope"] is None:
            raise UnknownValueError(
                f"Gore PolyVent {size}: envelope unknown in the sources; "
                f"the {v['hole']} mm wall hole is known, the body is not"
            )
        self.size, self.spec = size, v
        h, d = v["envelope"]
        cylinders(self, [(0.0, 0.0)], d / 2.0, -h, 0.0)
        self.paint(NYLON_BLACK)
        seat = self.add_anchor(make_anchor("seat", (0.0, 0.0, 0.0)))
        self.add_interface(VentSeat(size=size), seat)


# --------------------------------------------------------------------------- #
# Spacers / standoffs and inserts
# --------------------------------------------------------------------------- #

SPACERS: dict = {
    # across flats, tapped bore
    "M2": dict(af=4.0, bore=1.6),
    "M2.5": dict(af=5.0, bore=2.05),
    "M3": dict(af=5.5, bore=2.5),
    "M4": dict(af=7.0, bore=3.3),
}


@part(
    category="Hardware/Standoffs",
    name="PCB spacer",
    standard="Hex F-F spacer (brass / nylon)",
    configurations={
        "M3 x 6": dict(size="M3", length=6),
        "M2.5 x 5": dict(size="M2.5", length=5),
    },
)
class Spacer(Part):
    """Female-female hex spacer along +Z from 0 (``bottom``) to ``length`` (``top``).

    Example::

        from cadbuildr.electronics.enclosures import Spacer

        Spacer(size="M3", length=6)

    Args:
        size: thread size.
        length: body length.
        material: brass or nylon (colour only), or any other text (it only names
            the part in the BOM).
    """

    SIZES: ClassVar[dict] = SPACERS

    def __init__(
        self,
        size: OneOf[SPACERS] = "M3",
        length: Num(min=2, max=60, step=0.5) = 6,
        material: OneOf[["brass", "nylon"]] = "brass",
    ):
        if size not in self.SIZES:
            raise EnclosureError(
                f"Unknown spacer size {size!r}; pick {list(self.SIZES)}"
            )
        if length <= 0:
            raise EnclosureError(f"Spacer length must be > 0 (got {length})")
        s = self.SIZES[size]
        self.size, self.length, self.material = size, float(length), material
        sk = plane(self, (0.0, 0.0, 0.0))
        self.add_operation(
            Extrusion(
                Hexagon(center=Point(sk, 0.0, 0.0), radius=s["af"] / math.sqrt(3.0)),
                float(length),
            )
        )
        cylinders(
            self, [(0.0, 0.0)], s["bore"] / 2.0, -0.01, float(length) + 0.01, cut=True
        )
        self.paint(BRASS if material == "brass" else "#efefe8")
        top = self.add_anchor(make_anchor("top", (0.0, 0.0, float(length))))
        bottom = self.add_anchor(make_anchor("bottom", (0.0, 0.0, 0.0), z_down=True))
        self.add_interface(NutSeat(size=size), top)
        self.add_interface(NutSeat(size=size), bottom)


@part(
    category="Hardware/Inserts",
    name="Heat-set insert",
    standard="Brass knurled insert for 3D prints",
)
class HeatSetInsert(Part):
    """Brass heat-set insert; ``top`` (+Z, flush with the boss top) is a
    ``NutSeat`` a screw seats against through the part above.

    Example::

        from cadbuildr.electronics.enclosures import HeatSetInsert

        HeatSetInsert(size="M3")

    Args:
        size: thread size (the boss hole follows HEAT_SET).
    """

    SIZES: ClassVar[dict] = HEAT_SET

    def __init__(self, size: OneOf[HEAT_SET] = "M3"):
        if size not in self.SIZES:
            raise EnclosureError(
                f"Unknown insert size {size!r}; pick {list(self.SIZES)}"
            )
        h = self.SIZES[size]
        cylinders(self, [(0.0, 0.0)], h["hole"] / 2.0 + 0.15, -h["length"], 0.0)
        cylinders(
            self, [(0.0, 0.0)], size_d(size) / 2.0, -h["length"] - 0.01, 0.01, cut=True
        )
        self.paint(BRASS)
        self.size = size
        self.add_interface(
            NutSeat(size=size), self.add_anchor(make_anchor("top", (0.0, 0.0, 0.0)))
        )

    def __bom__(self):
        """M3 is the ruthex RX-M3x5.7 class insert most printed robots buy
        (OD 4.6, 4.0 mm hole, 5.7 long; this model is 5.0 long, the
        generic table value); other sizes get a generic line."""
        h = self.SIZES[self.size]
        out = {
            "part_number": f"HEATSET-{self.size}",
            "designation": f"Brass heat-set insert {self.size} for 3D prints ({h['hole']:g} mm hole)",
            "procurement": "buy",
            "category": "Fasteners/Inserts",
            "material": "brass",
        }
        if self.size == "M3":
            out.update(
                part_number="RX-M3x5.7",
                designation="ruthex RX-M3x5.7 brass heat-set insert (4.0 mm hole)",
                vendors=[
                    {
                        "vendor": "3DJake (ruthex)",
                        "sku": "RUT-GE-M3x57-001",
                        "url": "https://www.3djake.com/ruthex/threaded-insert-m3-100-pieces",
                        "pack_size": 100,
                        "unit_cost": 8.15,
                        "currency": "USD",
                    }
                ],
                unit_cost=0.0815,
                currency="USD",
                mass_kg=0.0005,
                mass_source="estimate",
                extra={
                    "sources": [
                        "https://www.3djake.com/ruthex/threaded-insert-m3-100-pieces",
                        "https://uk.rs-online.com/web/p/threaded-inserts/2040616",
                    ],
                    "upstream": "https://www.amazon.fr/dp/B09ZPF48VK",
                    "price_checked": "2026-12-09",
                },
            )
        return out


@part(
    category="Hardware/Buttons",
    name="Button cap",
    standard="Printed plunger for a 6 mm tact switch",
)
class ButtonCap(Part):
    """A plunger that reaches from a lid down to a tactile switch.

    Frame: the cap top at ``z = 0`` is flush with the lid's outer face; the
    plunger runs down to ``-reach`` (the switch actuator). A collar under the
    lid keeps it captive. ``press`` (the plunger tip, +Z down) carries a
    ``PanelFeature``-compatible window mate through the lid opening.

    Example::

        from cadbuildr.electronics.enclosures import ButtonCap

        ButtonCap(diameter=5, reach=8, lid=2)

    Args:
        diameter: cap diameter (the lid hole is this + 0.4).
        reach: lid outer face to the switch actuator.
        lid: lid thickness (the collar sits under it).
    """

    def __init__(
        self,
        diameter: Num(min=3, max=15, step=0.5) = 5,
        reach: Num(min=2, max=40, step=0.5) = 8,
        lid: Num(min=1, max=6, step=0.2) = 2,
    ):
        if reach <= lid + 0.5:
            raise FitError(
                f"button cap reach {reach} must exceed the lid ({lid}) + 0.5 mm"
            )
        d = float(diameter)
        cylinders(self, [(0.0, 0.0)], d / 2.0, -float(lid) - 0.01, 0.0)
        cylinders(self, [(0.0, 0.0)], d / 2.0 + 1.5, -float(lid) - 1.2, -float(lid))
        cylinders(
            self,
            [(0.0, 0.0)],
            max(d / 2.0 - 1.0, 1.0),
            -float(reach),
            -float(lid) - 1.19,
        )
        self.paint(CAP)
        self.diameter, self.reach = d, float(reach)
        self.add_anchor(make_anchor("tip", (0.0, 0.0, -float(reach)), z_down=True))
        top = self.add_anchor(make_anchor("cap", (0.0, 0.0, 0.0)))
        self.add_interface(PanelFeature(kind="button", width=d, height=d), top)


# --------------------------------------------------------------------------- #
# Battery holders
# --------------------------------------------------------------------------- #

# Cylindrical cells: diameter, length, nominal voltage. Moved to
# ``cadbuildr.electronics.batteries.cells.CELLS`` (re-exported here): pocket envelopes
# never smaller than any sourced datasheet max of the size (18650 35E
# 65.25 long, 21700 Molicel P45B 21.55 wide; see that module).
from cadbuildr.electronics.batteries.cells import (
    CELLS,
)  # noqa: E402  (back-compat re-export)
from cadbuildr.stdlib.choices import pick


@part(
    category="Batteries",
    name="Battery holder",
    standard="Side-by-side cylindrical cell tray",
    configurations={
        "2 x AA": dict(cell="AA", count=2),
        "4 x AA": dict(cell="AA", count=4),
        "1 x 18650": dict(cell="18650", count=1),
    },
)
class BatteryHolder(Part):
    """Open tray holding ``count`` cylindrical cells side by side (cells along
    X), with spring-contact end walls and two M3 mounting holes.

    Frame: centred in XY, z = 0 the underside (``bottom`` ``PlaneFace``).
    Interfaces ``mount_1/2`` (top, group ``mount``) and ``mount_1/2_under``
    (group ``mount_under``) take an enclosure's bosses — so an enclosure
    holding it grows around it and puts a boss under each hole.

    Example::

        from cadbuildr.electronics.enclosures import BatteryHolder

        BatteryHolder(cell="AA", count=2)

    Other interfaces (default inputs, mm): ``mount_<n>_under`` ScrewHole (n = 1
    to 2), facing -Z; ``mount_2`` ScrewHole at (14.12, 0, 1.6), facing +Z.

    Args:
        cell: cell type.
        count: cells side by side.
        base: tray floor thickness.
    """

    CELLS: ClassVar[dict] = CELLS

    def __init__(
        self,
        cell: OneOf[CELLS] = "AA",
        count: Num(min=1, max=8, step=1, unit=None, integer=True) = 2,
        base: Num(min=1, max=4, step=0.2) = 1.6,
    ):
        if cell not in self.CELLS:
            raise EnclosureError(f"Unknown cell {cell!r}; pick {list(self.CELLS)}")
        count = int(count)
        if count < 1:
            raise EnclosureError("count must be >= 1")
        c = self.CELLS[cell]
        d, ln = c["d"], c["l"]
        wall, end = 1.2, 3.0
        w = ln + 2 * end
        h = count * (d + 0.6) + 2 * wall
        t = float(base)
        self.cell, self.count, self.voltage = cell, count, c["v"] * count
        self.size = (w, h, t + d * 0.75)
        slab(self, w, h, 0.0, t, r=1.5)
        for sx in (-1, 1):  # contact end walls
            slab(self, end, h, t - 0.01, t + d * 0.9, cx=sx * (w / 2.0 - end / 2.0))
        for sy in (-1, 1):  # low side rails
            slab(self, w, wall, t - 0.01, t + d * 0.5, cy=sy * (h / 2.0 - wall / 2.0))
        for x in (-w / 4.0, w / 4.0):
            cylinders(
                self,
                [(x, 0.0)],
                clearance_diameter(3.0) / 2.0,
                -0.01,
                t + 0.01,
                cut=True,
            )
        self.paint(NYLON_BLACK)
        # cells, lying along X
        y0 = -(count - 1) * (d + 0.6) / 2.0
        for i in range(count):
            y = y0 + i * (d + 0.6)
            s = plane(
                self,
                (-ln / 2.0, y, t + d / 2.0 + 0.2),
                (1.0, 0.0, 0.0),
                (0.0, 1.0, 0.0),
            )
            self.add_operation(Extrusion(Circle(Point(s, 0.0, 0.0), d / 2.0), ln))
        self.add_interface(
            PlaneFace(name="bottom"),
            self.add_anchor(make_anchor("bottom", z_down=True)),
        )
        for i, x in enumerate((-w / 4.0, w / 4.0), start=1):
            self.add_interface(
                ScrewHole(size="M3", depth=t),
                self.add_anchor(make_anchor(f"mount_{i}", (x, 0.0, t))),
                group="mount",
            )
            self.add_interface(
                ScrewHole(size="M3", depth=t),
                self.add_anchor(
                    make_anchor(f"mount_{i}_under", (x, 0.0, 0.0), z_down=True)
                ),
                group="mount_under",
            )


# --------------------------------------------------------------------------- #
# DIN rail
# --------------------------------------------------------------------------- #

# EN 60715 top-hat rails: width, height, sheet thickness.
DIN_RAILS: dict = {
    "TS35x7.5": dict(w=35.0, h=7.5, t=1.0),
    "TS35x15": dict(w=35.0, h=15.0, t=1.5),
}


@part(
    category="DIN rail",
    name="DIN rail",
    standard="EN 60715 top hat",
    configurations={"TS35 x 7.5, 200 mm": dict(profile="TS35x7.5", length=200)},
)
class DinRail(Part):
    """Top-hat DIN rail along X, base on z = 0, flanges at ``z = h``; bent
    profile (inner radius = t).


    ``front`` (+Z, ``DinRailTop``) takes DIN-rail devices; mounting slots
    every 25 mm in the base (``ScrewHole`` group ``mount``, +Z up at the base).

    Example::

        from cadbuildr.electronics.enclosures import DinRail

        DinRail(profile="TS35x7.5", length=200)

    Other interfaces (default inputs, mm): ``slot_<n>`` ScrewHole (n = 1 to 7),
    facing +Z.

    Args:
        profile: rail profile.
        length: rail length.
    """

    RAILS: ClassVar[dict] = DIN_RAILS

    def __init__(
        self,
        profile: OneOf[DIN_RAILS] = "TS35x7.5",
        length: Num(min=30, max=2000, step=5) = 200,
    ):
        if profile not in self.RAILS:
            raise EnclosureError(
                f"Unknown DIN rail {profile!r}; pick {list(self.RAILS)}"
            )
        r = self.RAILS[profile]
        w, h, t, L = r["w"], r["h"], r["t"], float(length)
        base = 27.0 if profile.startswith("TS35") else w - 8.0
        # Hat profile in YZ, extruded along X; the four bends have inner
        # radius = t (Estimated: EN 60715 fixes the outline, not the radius).
        s = plane(self, (-L / 2.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
        pts = [
            (-w / 2, h),
            (-base / 2, h),
            (-base / 2, 0.0),
            (base / 2, 0.0),
            (base / 2, h),
            (w / 2, h),
            (w / 2, h - t),
            (base / 2 - t, h - t),
            (base / 2 - t, t),
            (-base / 2 + t, t),
            (-base / 2 + t, h - t),
            (-w / 2, h - t),
        ]
        self.add_operation(
            Extrusion(bent_polygon(s, pts, (1, 2, 3, 4, 7, 8, 9, 10), t, t), L)
        )
        n = max(1, int((L - 10.0) // 25.0))
        x0 = -(n - 1) * 25.0 / 2.0
        sk = plane(self, (0.0, 0.0, 0.0))
        slots = [rrect(sk, x0 + i * 25.0, 0.0, 15.0, 5.2, 2.6) for i in range(n)]
        self.add_operation(Extrusion(slots, t + 0.01, -0.01, cut=True))
        self.paint(STEEL)
        self.profile, self.length = profile, L
        self.add_interface(
            DinRailTop(profile=profile),
            self.add_anchor(make_anchor("front", (0.0, 0.0, h))),
        )
        for i in range(n):
            a = self.add_anchor(make_anchor(f"slot_{i + 1}", (x0 + i * 25.0, 0.0, t)))
            self.add_interface(ScrewHole(size="M5", depth=t), a, group="mount")


# --------------------------------------------------------------------------- #
# 19-inch rack panel
# --------------------------------------------------------------------------- #

RACK_U = 44.45  # EIA-310
RACK_WIDTHS = {"19in": 482.6, "10in": 254.0}
RACK_HOLE_PITCH = {"19in": 465.1, "10in": 236.5}


@part(
    category="Rack",
    name="Rack panel",
    standard="EIA-310 19-inch / 10-inch",
    configurations={
        "1U 19in": dict(units=1),
        "2U 19in": dict(units=2),
        "1U 10in": dict(units=1, width="10in"),
    },
)
class RackPanel(Part):
    """Flat 19-inch (or 10-inch) rack front panel with EIA-310 ear slots.

    Frame: panel in XY, centred, front face at ``z = thickness`` (+Z toward
    the operator), back at z = 0. Height ``units * 44.45 - 0.8`` mm. Ear holes
    (slots 10 x 6.5) at EIA-310 positions: ``ScrewHole`` group ``rack`` on the
    front face. ``back`` (``PlaneFace``, -Z) is where an enclosure mounts.

    Example::

        from cadbuildr.electronics.enclosures import RackPanel

        RackPanel(units=1)

    Other interfaces (default inputs, mm): ``rack_<n>`` ScrewHole (n = 1 to 4),
    facing +Z.

    Args:
        units: rack units (U).
        width: 19-inch or 10-inch rack.
        thickness: panel thickness.
    """

    WIDTHS: ClassVar[dict] = RACK_WIDTHS

    def __init__(
        self,
        units: Num(min=1, max=8, step=1, unit=None, integer=True) = 1,
        width: OneOf[RACK_WIDTHS] = "19in",
        thickness: Num(min=1.5, max=6, step=0.5) = 3,
    ):
        units = int(units)
        if units < 1:
            raise EnclosureError("units must be >= 1")
        if width not in RACK_WIDTHS:
            raise EnclosureError(
                f"Unknown rack width {width!r}; pick {list(RACK_WIDTHS)}"
            )
        W = RACK_WIDTHS[width]
        H = units * RACK_U - 0.8
        t = float(thickness)
        self.units, self.width, self.height, self.thickness = units, W, H, t
        slab(self, W, H, 0.0, t, r=1.0)
        pitch = RACK_HOLE_PITCH[width]
        holes = []
        bottom = -H / 2.0 - 0.4
        for u in range(units):
            for dz in (6.35, 38.1):  # outer holes of each U
                holes.append(bottom + u * RACK_U + dz)
        sk = plane(self, (0.0, 0.0, 0.0))
        shapes = [
            rrect(sk, sx * pitch / 2.0, y, 10.0, 6.5, 3.25)
            for sx in (-1, 1)
            for y in holes
        ]
        self.add_operation(Extrusion(shapes, t + 0.01, -0.01, cut=True))
        self.paint(ALU)
        k = 0
        for sx in (-1, 1):
            for y in holes:
                k += 1
                a = self.add_anchor(make_anchor(f"rack_{k}", (sx * pitch / 2.0, y, t)))
                self.add_interface(ScrewHole(size="M6", depth=t), a, group="rack")
        self.add_interface(
            PlaneFace(name="back"), self.add_anchor(make_anchor("back", z_down=True))
        )
        self.add_anchor(make_anchor("front", (0.0, 0.0, t)))


# --------------------------------------------------------------------------- #
# Self-clinching nuts and PCB edge supports (sheet-metal / flat-pack styles)
# --------------------------------------------------------------------------- #


class ClinchHole(Interface):
    """A punched hole for a self-clinching nut (+Z out of the sheet face the
    nut's shank ends flush with); ``sheet`` = sheet thickness."""

    PARAMS = ("size", "sheet")
    ROLE = "female"
    AXISYMMETRIC = True


class ClinchSeat(Interface):
    """Shank end of a self-clinching nut (+Z along the nut, into the sheet)."""

    PARAMS = ("size", "min_sheet")
    ROLE = "male"
    AXISYMMETRIC = True


@mate_rule(ClinchSeat, ClinchHole, equal=["size"])
def nut_clinched(seat, hole, ctx):
    """A self-clinching nut pressed into a punched hole of its size."""
    if seat.min_sheet is not None and hole.sheet is not None:
        ctx.require(
            float(hole.sheet) + 1e-6 >= float(seat.min_sheet),
            f"sheet {hole.sheet} mm is thinner than a {seat.size} clinch nut needs "
            f"({seat.min_sheet} mm)",
        )
    return None


# PEM type S (-0 shank code) self-clinching nuts, steel: mounting hole and
# minimum sheet from the PEM S bulletin (S-M2.5-0 / S-M3-0: hole 4.22, S-M4-0:
# hole 5.41; min sheet 0.8 mm). Estimated: collar diameter, collar height and
# shank length (typical catalogue proportions).
CLINCH_NUTS: dict = {
    "M2.5": dict(
        hole=4.22, min_sheet=0.8, shank=0.76, collar=6.35, height=1.5, minor=2.05
    ),
    "M3": dict(
        hole=4.22, min_sheet=0.8, shank=0.76, collar=6.35, height=1.5, minor=2.46
    ),
    "M4": dict(
        hole=5.41, min_sheet=0.8, shank=0.76, collar=7.92, height=2.0, minor=3.24
    ),
}


@part(
    category="Hardware/Inserts",
    name="Self-clinching nut",
    standard="PEM type S, -0 shank",
)
class ClinchNut(Part):
    """Self-clinching nut: shank pressed into a punched hole (flush with the
    far face), knurled collar and threaded body on the near face.

    Frame: ``seat`` (``ClinchSeat``) at z = 0 = the flush shank end, the nut
    along +Z; ``thread`` (``NutSeat``, +Z down) at z = 0 for the screw that
    comes through from the far side.

    Estimated: collar diameter / height, shank length, the knurl (modelled as
    the collar's outer diameter).

    Example::

        from cadbuildr.electronics.enclosures.hardware import ClinchNut

        ClinchNut(size="M3")

    Args:
        size: thread size.
    """

    SIZES: ClassVar[dict] = CLINCH_NUTS

    def __init__(self, size: OneOf[CLINCH_NUTS] = "M3"):
        if size not in self.SIZES:
            raise EnclosureError(
                f"Unknown clinch nut {size!r}; pick {list(self.SIZES)}"
            )
        c = self.SIZES[size]
        self.size, self.spec = size, c
        a, h = c["shank"], c["height"]
        cylinders(self, [(0.0, 0.0)], c["hole"] / 2.0 - 0.02, 0.0, a + 0.01)
        cylinders(self, [(0.0, 0.0)], c["collar"] / 2.0, a, a + 0.6)
        cylinders(self, [(0.0, 0.0)], c["hole"] / 2.0 + 0.4, a + 0.59, a + h)
        cylinders(self, [(0.0, 0.0)], c["minor"] / 2.0, -0.01, a + h + 0.01, cut=True)
        self.paint("#8e959c")
        seat = self.add_anchor(make_anchor("seat", (0.0, 0.0, 0.0)))
        self.add_interface(ClinchSeat(size=size, min_sheet=c["min_sheet"]), seat)

    def bom_line(self) -> dict:
        return {"item": f"Self-clinching nut S-{self.size}-0", "category": "Fasteners"}


class SupportHole(Interface):
    """A floor hole a snap-in PCB support locks into (+Z out of the floor top)."""

    PARAMS = ("d",)
    ROLE = "female"


class SupportPeg(Interface):
    """The barbed peg under a snap-in PCB support (+Z down, into the hole)."""

    PARAMS = ("d",)
    ROLE = "male"


@mate_rule(SupportPeg, SupportHole, equal=["d"])
def support_in_hole(peg, hole, ctx):
    """A snap-in PCB support locked in its floor hole."""
    return None


@part(
    category="Hardware/Standoffs",
    name="PCB edge support",
    standard="Snap-in nylon PCB edge support",
)
class PCBEdgeSupport(Part):
    """Snap-in nylon support that holds a board by its edge (for boards
    without mounting holes): barbed peg into a 4 mm floor hole, round
    column, a slot at ``height`` that takes the board edge from +X.

    Estimated: every dimension (typical edge-support proportions).

    Example::

        from cadbuildr.electronics.enclosures.hardware import PCBEdgeSupport

        PCBEdgeSupport(height=6, board=1.6, sheet=1.0)

    Args:
        height: floor top to the board underside (slot floor).
        board: board thickness the slot takes.
        sheet: floor thickness (peg length).
    """

    def __init__(
        self,
        height: Num(min=2, max=40, step=0.5) = 6,
        board: Num(min=0.8, max=3.2, step=0.1) = 1.6,
        sheet: Num(min=0.5, max=6, step=0.1) = 1.0,
    ):
        h, b = float(height), float(board)
        if h < 2.0:
            raise EnclosureError(f"edge support height {h} mm below 2 mm")
        # barbed peg (cone) through the floor
        s = Sketch(self.xz())
        pen = s.pencil
        pen.move_to(0.0, 0.0)
        pen.line_to(1.9, 0.0)
        pen.line_to(1.9, -float(sheet))
        pen.line_to(2.4, -float(sheet) - 0.3)
        pen.line_to(1.2, -float(sheet) - 2.5)
        pen.line_to(0.0, -float(sheet) - 2.5)
        self.add_operation(Lathe(pen.close(), Axis(Line(s.origin, Point(s, 0.0, 1.0)))))
        box(
            self, (-0.5, -3.0, -float(sheet) - 2.6), (0.5, 3.0, -0.3), cut=True
        )  # split
        cylinders(self, [(0.0, 0.0)], 3.0, -0.01, h + b + 2.0)  # column + jaw
        box(self, (0.5, -3.5, h), (3.5, 3.5, h + b + 0.15), cut=True)  # edge slot
        self.paint("#efefe8")
        self.height, self.board = h, b
        peg = self.add_anchor(make_anchor("peg", (0.0, 0.0, 0.0), z_down=True))
        self.add_interface(SupportPeg(d=4.0), peg)

    def bom_line(self) -> dict:
        return {
            "item": f"Snap-in PCB edge support, {self.height:g} mm",
            "category": "Fasteners",
        }


# --------------------------------------------------------------------------- #
# BOM lines
# --------------------------------------------------------------------------- #


def _line(item: str, category: str) -> dict:
    return {"item": item, "category": category}


CableGland.bom_line = lambda self: _line(  # type: ignore[attr-defined]
    f"Cable gland {self.thread}, nylon, cable {self.spec['cable'][0]:g}-{self.spec['cable'][1]:g} mm, with lock nut",
    "Cable glands",
)
MembraneVent.bom_line = lambda self: _line(  # type: ignore[attr-defined]
    f"Membrane vent {self.spec['thread']} (Gore PolyVent class), hole {self.spec['hole']:g} mm"
    + (
        f", {self.spec['oring'][0]:g} x {self.spec['oring'][1]:g} O-ring"
        if self.spec["oring"]
        else ""
    ),
    "Vents",
)
Spacer.bom_line = lambda self: _line(  # type: ignore[attr-defined]
    f"Hex spacer F-F {self.size} x {self.length:g} ({self.material})", "Fasteners"
)
HeatSetInsert.bom_line = lambda self: _line(f"Heat-set insert {self.size}", "Fasteners")  # type: ignore[attr-defined]
ButtonCap.bom_line = lambda self: _line(  # type: ignore[attr-defined]
    f"Button cap d{self.diameter:g} x {self.reach:g} (printed)", "Printed parts"
)
BatteryHolder.bom_line = lambda self: _line(  # type: ignore[attr-defined]
    f"Battery holder {self.count} x {self.cell}", "Batteries"
)
DinRail.bom_line = lambda self: _line(  # type: ignore[attr-defined]
    f"DIN rail {self.profile}, {self.length:g} mm", "DIN rail"
)
RackPanel.bom_line = lambda self: _line(  # type: ignore[attr-defined]
    f"Rack panel {self.units}U, {self.width:g} mm", "Rack"
)


__all__ = [
    "CLINCH_NUTS",
    "ClinchHole",
    "ClinchNut",
    "ClinchSeat",
    "PCBEdgeSupport",
    "SupportHole",
    "SupportPeg",
    "BatteryHolder",
    "ButtonCap",
    "CELLS",
    "CableGland",
    "DEGASSING_VENTS",
    "GLAND_LONG_THREAD",
    "GLAND_SOURCES",
    "MEMBRANE_VENTS",
    "MembraneVent",
    "gland_for",
    "gland_spec",
    "membrane_vent_spec",
    "DIN_RAILS",
    "DinRail",
    "GLANDS",
    "HeatSetInsert",
    "RACK_U",
    "RackPanel",
    "Spacer",
]
