"""Cable geometry: the plug on each end and the swept cable body.

* :class:`CablePlug` — the cable-side connector of ``kind`` (a housing block
  behind its mating face). It exposes :class:`CablePlugFace` (mates the
  device's ``ConnectorPort`` of the same kind, rigid, frames coincide) or,
  for ``dupont-<n>``, a ``HeaderSocket`` that mates a ``PinHeader``'s
  ``HeaderPins``. Anchor ``cable`` (+Z = the way the cable leaves) is where
  the conductors come out of the back.
* :class:`CableBody` — the cable itself: its section swept along the
  filleted route (a ``Sweep`` of a circle / rectangle along a ``Spline3D``
  through the route's samples), in the coordinates of the part's parent.

Both carry ``__bom__`` (``cadbuildr-bom`` contract): plugs are bought by
housing part number; bulk cable is a ``stock`` piece with its cut length;
an assembly cable (USB, FFC) is bought by its stock length.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

from cadbuildr.foundation import (
    Circle,
    Extrusion,
    Part,
    Point,
    Rectangle,
    Sketch,
    StringParameter,
    make_anchor,
)
from cadbuildr.foundation.gen.models import Point3D, Spline3D, Sweep
from cadbuildr.foundation.helpers import plane_from_normal
from cadbuildr.foundation.interfaces import Interface, mate_rule

from .._library import part
from ..interfaces import ConnectorPort, HeaderSocket
from .catalog import PlugSpec, Section, plug
from .errors import RouteError
from .route import Path, dedupe, dist, spine_points


class CablePlugFace(Interface):
    """Mating face of a cable plug: anchor at the face centre, +Z back along
    the plug (out of the device's mouth), +X along the width, +Y up — the
    same frame as the ``ConnectorPort`` it plugs into."""

    PARAMS = ("kind", "width", "height")
    ROLE = "male"


@mate_rule(CablePlugFace, ConnectorPort, joint="rigid", flip=False)
def plug_in_port(plug_face, port, ctx):
    """A cable plug pushed into a device connector of the same kind."""
    if plug_face.kind and port.kind:
        ctx.require(
            str(plug_face.kind).lower() == str(port.kind).lower(),
            f"a {plug_face.kind!r} plug does not fit a {port.kind!r} port",
        )
    return None


def _name(component: Any, text: str) -> None:
    component.name = StringParameter(value=str(text))


@part(category="Cables/Connectors", name="Cable plug")
class CablePlug(Part):
    """Cable-side connector for a device port of ``kind`` (see
    :func:`cadbuildr.electronics.cables.plug`).

    Origin on the mating face; the housing runs ``depth`` along +Z behind it
    (``dupont-<n>``: along -Z, because a ``HeaderSocket`` faces the pins).
    An elbow plug has its arm along +Y, and the cable leaves there.

    Args:
        kind: connector kind, the same string as the device's ``ConnectorPort``
            (``jst-ph-3``, ``feetech-3p``, ``xt30``, ``usb-c``, ``ffc-15-1.0``...).
    """

    def __init__(self, kind: str = "jst-ph-3"):
        spec = plug(kind)
        self.spec: PlugSpec = spec
        sign = -1.0 if spec.mates == "header" else 1.0
        z0, z1 = (0.0, spec.depth) if sign > 0 else (-spec.depth, 0.0)
        s = Sketch(self.xy())
        body = Rectangle.from_center_and_sides(
            Point(s, 0.0, 0.0), spec.width, spec.height
        )
        self.add_operation(Extrusion(body, end=z1, start=z0))
        if spec.kind.startswith("ffc-"):
            # blue stiffener on the back of the contact end
            s2 = Sketch(self.xy())
            st = Rectangle.from_center_and_sides(
                Point(s2, 0.0, spec.height / 2.0 + 0.1), spec.width, 0.2
            )
            self.add_operation(Extrusion(st, end=z1, start=z0))
        if spec.elbow:
            s3 = Sketch(self.xy())
            arm = Rectangle.from_2_points(
                Point(s3, -spec.width / 2.0, 0.0), Point(s3, spec.width / 2.0, spec.elbow)
            )
            self.add_operation(
                Extrusion(arm, end=spec.depth, start=spec.depth - spec.height)
            )
        self.paint(spec.color)
        mate = self.add_anchor(make_anchor("mate", (0.0, 0.0, 0.0)))
        if spec.mates == "header":
            self.add_interface(
                HeaderSocket(rows=1, positions=spec.pins, pitch=2.54), mate
            )
        else:
            self.add_interface(
                CablePlugFace(kind=spec.port_kind, width=spec.width, height=spec.height),
                mate,
            )
        aside, behind = spec.leaves
        self.add_anchor(
            make_anchor(
                "cable",
                (0.0, aside, sign * behind),
                z_axis=(0.0, 1.0, 0.0) if spec.elbow else (0.0, 0.0, sign),
            )
        )
        self._bom: Dict[str, Any] = {}

    def __bom__(self) -> Optional[dict]:
        s = self.spec
        if s.moulded:
            return {"exclude": True}  # part of the assembly cable it ends
        info = {
            "part_number": s.housing_pn or s.kind,
            "designation": s.description,
            "category": "Electronics/Cable connectors",
            "procurement": "buy",
            "mass_kg": round(
                s.width * s.height * (s.depth + s.elbow) * 0.6e-6 * 1.3, 6
            ),
            "mass_source": "estimate",
            "extra": {"kind": s.kind, "crimps": s.crimps, "crimp_pn": s.crimp_pn},
        }
        if s.unit_cost is not None:
            info.update(unit_cost=s.unit_cost, currency="USD")
        info.update(self._bom)
        return info


class CableBody(Part):
    """A cable: ``section`` swept along a filleted :class:`~.route.Path`
    (coordinates of the part's parent: add it at the origin). Built by
    :class:`~cadbuildr.electronics.cables.Harness`; ``width_axis`` orients a
    flat section's width at the route start. A rolled stretch is a tube (a
    solid rod where it bends)."""

    def __init__(
        self,
        section: Section,
        path: Path,
        *,
        width_axis: Optional[Sequence[float]] = None,
        od_extra: float = 0.0,
        color: Optional[str] = None,
        bom: Optional[Dict[str, Any]] = None,
    ):
        pts = dedupe(path.samples, tol=1e-3)
        if len(pts) < 2:
            raise RouteError("a cable body needs a route longer than 1 micron")
        self.section, self.path = section, path
        self.length = path.length
        plane = plane_from_normal(
            self,
            origin=pts[0],
            normal=path.start_tangent,
            x_dir=None if path.rolled else width_axis,
            name="cable_start",
        )
        sk = Sketch(plane)
        if path.rolled:
            profile = Circle(Point(sk, 0.0, 0.0), section.rolled[0] / 2.0)
        elif section.shape == "round":
            profile = Circle(Point(sk, 0.0, 0.0), float(section.od) / 2.0 + od_extra)
        else:
            profile = Rectangle.from_center_and_sides(
                Point(sk, 0.0, 0.0), float(section.width), float(section.thickness)
            )
        if len(pts) == 2 or (len(pts) > 2 and path.bends == () and _straight(pts)):
            # a straight run: an extrusion is exact and cheaper than a sweep
            run = dist(pts[0], pts[-1])
            self.add_operation(Extrusion(profile, end=run))
            if path.rolled and section.rolled[1] > 0:
                bore = Circle(Point(Sketch(plane), 0.0, 0.0), section.rolled[1] / 2.0)
                self.add_operation(
                    Extrusion(bore, start=-0.1, end=run + 0.1, cut=True)
                )
        else:
            spline = Spline3D(
                points=[Point3D(x=p[0], y=p[1], z=p[2]) for p in spine_points(path)],
                start_tangent=Point3D(*path.start_tangent),
                end_tangent=Point3D(*path.end_tangent),
            )
            self.add_operation(Sweep(profile, spline, frenet=False))
        self.paint(color or section.color)
        self._bom = dict(bom or {})

    def __bom__(self) -> Optional[dict]:
        return dict(self._bom) or None


def _straight(pts) -> bool:
    from .route import cross, norm, sub, unit

    d = unit(sub(pts[-1], pts[0]))
    return all(norm(cross(sub(p, pts[0]), d)) < 1e-6 for p in pts[1:-1])


__all__ = ["CableBody", "CablePlug", "CablePlugFace", "plug_in_port"]
