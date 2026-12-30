"""What holds a harness together: ties, tie mounts, braided sleeve, heat shrink.

Bought parts with vendor sizes. Every number names its source; ``est.`` marks
the ones no vendor page states.

* :class:`CableTie` - Panduit Pan-Ty PLT1M (2.5 x 1.1 mm, bundles 1.5 to 22 mm).
* :class:`TieMount` - Panduit ABM1M adhesive mount (12.7 x 12.7 x 3.8 mm).
* :class:`BraidedSleeve` - Techflex Flexo PET over a bundle, sized by :func:`sleeve_for`.
* :class:`HeatShrink` - a shrunk collar on a splice or a sleeve end.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, Optional, Sequence, Tuple

from cadbuildr.foundation import (
    Arc,
    Circle,
    CustomClosedShape,
    Extrusion,
    Line,
    Part,
    Point,
    Rectangle,
    Sketch,
    make_anchor,
)

from .._library import part
from .errors import CableError
from .parts import swept

INCH = 25.4


@dataclass(frozen=True)
class SleeveSpec:
    """A braided sleeve: the bundle diameters it closes on, mm."""

    part_number: str
    min_d: float
    max_d: float
    g_per_m: float
    wall: float = 0.025 * INCH
    vendor: str = "Techflex"


#: Techflex Flexo PET data sheet (08-01-23), sizing chart; wall 0.025 in.
SLEEVES: Tuple[SleeveSpec, ...] = tuple(
    SleeveSpec(pn, lo * INCH, hi * INCH, lb * 453.592 / 30.48)
    for pn, lo, hi, lb in (
        ("PTN0.13BK", 3 / 32, 1 / 4, 0.20),
        ("PTN0.25BK", 1 / 8, 7 / 16, 0.30),
        ("PTN0.38BK", 3 / 16, 1 / 2, 0.57),
        ("PTN0.50BK", 1 / 4, 3 / 4, 0.77),
    )
)

#: Panduit PLT1M-C0: 99 long, 2.5 wide, 1.1 thick, bundles 1.5 to 22.
#: Head 4.6 x 3.9 from the sibling PLT1M-M; head length est.
TIE = dict(
    pn="PLT1M-C0",
    width=2.5,
    thickness=1.1,
    min_d=1.5,
    max_d=22.0,
    length=99.0,
    head_w=4.6,
    head_h=3.9,
    head_l=4.2,
)
#: Panduit ABM1M-A-C0: 0.50 x 0.50 x 0.15 in, takes ties up to 2.5 mm wide.
MOUNT = dict(pn="ABM1M-A-C0", side=12.7, height=3.8, base=1.6)

#: Harness practice used by the checks and the layout helpers (house rules,
#: after NASA-STD-8739.4 and IPC/WHMA-A-620; the paid tables are not copied).
PRACTICE = dict(
    tie_every=60.0,  # ties along a bare bundle, mm
    breakout_tie=8.0,  # a tie this close on each side of a branch, mm
    plug_free=12.0,  # no tie closer to a plug than this, so the crimps are not pulled
)


def bundle_diameter(ods: Sequence[float]) -> float:
    """Diameter of round cables tied together: 1.15 x the root of the sum of
    squares (a random lay), exact for one cable."""
    if len(ods) == 1:
        return float(ods[0])
    return 1.15 * math.sqrt(sum(d * d for d in ods))


def sleeve_for(diameter: float) -> SleeveSpec:
    """The smallest Flexo PET that opens over ``diameter`` and still grips it."""
    for s in SLEEVES:
        if s.min_d <= diameter <= 0.9 * s.max_d:
            return s
    raise CableError(f"no braided sleeve for a {diameter:.1f} mm bundle")


def _bom(pn: str, what: str, vendor: str, **kw: Any) -> Dict[str, Any]:
    return dict(
        part_number=pn,
        designation=what,
        category="Electronics/Cable hardware",
        procurement="buy",
        extra={"manufacturer": vendor},
        **kw,
    )


@part(category="Cables/Hardware", name="Cable tie", standard="Panduit PLT1M")
class CableTie(Part):
    """A cable tie closed on a bundle. Origin on the bundle's axis, +Z along
    it; the head sits on +Y, its tail cut flush.

    Example::

        from cadbuildr.electronics.cables import CableTie

        CableTie(diameter=6.0, stretch=0.0)

    Args:
        diameter: bundle diameter, mm (1.5 to 22).
        stretch: how much longer the loop is along Y than across, mm: 0 is a
            round loop, more is two half circles with straight sides, as on a
            flat bundle or through the slots of a printed saddle.
    """

    def __init__(self, diameter: float = 6.0, stretch: float = 0.0):
        around = diameter + 2.0 * stretch / math.pi  # round loop of the same length
        if stretch < 0 or diameter < TIE["min_d"] or around > TIE["max_d"]:
            raise CableError(f"a {TIE['pn']} tie does not close on {around:.1f} mm")
        r, t, w = diameter / 2.0, TIE["thickness"], TIE["width"]
        self._loop(r + t, stretch, w / 2)
        h = Sketch(self.xy())
        top = stretch / 2.0 + r
        self.add_operation(
            Extrusion(
                Rectangle.from_center_and_sides(
                    Point(h, 0, top + TIE["head_h"] / 2.0), TIE["head_l"], TIE["head_h"]
                ),
                start=-TIE["head_w"] / 2,
                end=TIE["head_w"] / 2,
            )
        )
        self._loop(r, stretch, TIE["head_w"], cut=True)
        self.paint("#17181a")
        self.add_anchor(make_anchor("bundle", (0.0, 0.0, 0.0)))

    def _loop(self, r: float, stretch: float, half: float, cut: bool = False) -> None:
        s = Sketch(self.xy())
        if stretch < 1e-6:
            shape = Circle(Point(s, 0, 0), r)
        else:
            y = stretch / 2.0
            a, b, c, d = Point(s, r, -y), Point(s, r, y), Point(s, -r, y), Point(s, -r, -y)
            shape = CustomClosedShape(
                [
                    Line(a, b),
                    Arc(b, Point(s, 0, y + r), c),
                    Line(c, d),
                    Arc(d, Point(s, 0, -y - r), a),
                ]
            )
        self.add_operation(Extrusion(shape, start=-half, end=half, cut=cut))

    def __bom__(self) -> Dict[str, Any]:
        return _bom(TIE["pn"], "Cable tie 99 x 2.5 mm, black", "Panduit")


@part(category="Cables/Hardware", name="Adhesive tie mount", standard="Panduit ABM1M")
class TieMount(Part):
    """Adhesive cable tie mount. Origin on the glued face, +Z off the wall;
    the tie passes through along X or Y. Bridge and slots are drawn from
    photos (est.), the outside sizes are Panduit's.

    Example::

        from cadbuildr.electronics.cables import TieMount

        TieMount()
    """

    def __init__(self) -> None:
        a, h, b = MOUNT["side"], MOUNT["height"], MOUNT["base"]
        s = Sketch(self.xy())
        self.add_operation(
            Extrusion(Rectangle.from_center_and_sides(Point(s, 0, 0), a, a), end=b)
        )
        t = Sketch(self.xy())
        self.add_operation(
            Extrusion(
                Rectangle.from_center_and_sides(Point(t, 0, 0), 7.0, 7.0),
                start=b - 0.01,
                end=h,
            )
        )
        for w, l in ((3.0, 7.2), (7.2, 3.0)):
            c = Sketch(self.xy())
            self.add_operation(
                Extrusion(
                    Rectangle.from_center_and_sides(Point(c, 0, 0), w, l),
                    start=b - 0.01,
                    end=h - 0.9,
                    cut=True,
                )
            )
        self.paint("#17181a")
        self.add_anchor(make_anchor("wall", (0.0, 0.0, 0.0), z_down=True))
        self.add_anchor(make_anchor("cable", (0.0, 0.0, h)))

    def __bom__(self) -> Dict[str, Any]:
        return _bom(MOUNT["pn"], "Adhesive tie mount 12.7 x 12.7 mm, black", "Panduit")


class BraidedSleeve(Part):
    """Braided sleeve over a bundle of ``diameter`` along a route."""

    def __init__(
        self,
        points: Sequence[Sequence[float]],
        diameter: float,
        spec: Optional[SleeveSpec] = None,
    ):
        self.spec = spec or sleeve_for(diameter)
        swept(self, points, diameter / 2.0 + self.spec.wall)
        self.length = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
        self.paint("#232427")

    def __bom__(self) -> Dict[str, Any]:
        s = self.spec
        info = _bom(
            s.part_number,
            "Braided PET sleeve, black",
            s.vendor,
            mass_kg=round(self.length * s.g_per_m * 1e-6, 6),
            mass_source="catalogue",
        )
        info.update(
            procurement="stock", stock=s.part_number, cut_length=round(self.length, 1)
        )
        return info


class HeatShrink(Part):
    """Heat shrink over ``diameter`` along a short route (splice, sleeve end)."""

    def __init__(
        self,
        points: Sequence[Sequence[float]],
        diameter: float,
        color: str = "#101113",
        wall: float = 0.5,
    ):
        swept(self, points, diameter / 2.0 + wall)
        self.length = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
        self.bore = diameter
        self.paint(color)

    def __bom__(self) -> Dict[str, Any]:
        info = _bom(
            "HEAT-SHRINK-2:1", f"Heat shrink 2:1 on {self.bore:.1f} mm", "generic"
        )
        info.update(
            procurement="stock",
            stock="HEAT-SHRINK-2:1",
            cut_length=round(self.length, 1),
        )
        return info


class Ferrule(Part):
    """Crimped wire ferrule on a wire of ``od``: the collar over the insulation
    and the tinned sleeve that goes into the terminal. ``points`` starts at the
    terminal and runs back along the wire."""

    def __init__(
        self, points: Sequence[Sequence[float]], od: float, color: str = "#c4231f"
    ):
        swept(self, points, od / 2.0 + 0.45)
        self.od = od
        self.paint(color)

    def __bom__(self) -> Dict[str, Any]:
        return _bom(
            "FERRULE", f"Insulated wire ferrule for {self.od:.1f} mm wire", "generic"
        )


class SolderJoint(Part):
    """The solder between a pad and one wire (house shape, est.)."""

    def __init__(self, points: Sequence[Sequence[float]], od: float):
        swept(self, points, od * 0.5 + 0.25)
        self.paint("#c9ccd1")

    def __bom__(self) -> Dict[str, Any]:
        return {"exclude": True}


__all__ = [
    "BraidedSleeve",
    "CableTie",
    "Ferrule",
    "HeatShrink",
    "MOUNT",
    "PRACTICE",
    "SLEEVES",
    "SleeveSpec",
    "SolderJoint",
    "TIE",
    "TieMount",
    "bundle_diameter",
    "sleeve_for",
]
