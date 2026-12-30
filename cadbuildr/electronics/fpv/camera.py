"""19 mm "micro" FPV cameras (:data:`CAMERAS`), modelled after real SKUs.

Camera frame: optical axis +X, the body's centre on the origin, the
19 x 19 face in the YZ plane. Interfaces ``side_left`` / ``side_right``
(``PlaneFace`` on the +Y / -Y body faces, at the M2 side holes) bolt to a
frame's camera side plates; the plates' tilt sets the camera angle.
Figures: ``[Sn]``.
"""

from __future__ import annotations

import math
from typing import Dict

from cadbuildr.foundation import Assembly, Part, make_anchor
from cadbuildr.foundation.interfaces import PlaneFace
from cadbuildr.foundation.library import OneOf

from .._library import assembly, part
from ._geom import box, cyl, hole, rbox

__all__ = ["CAMERAS", "CameraBody", "CameraLens", "MicroCamera"]

#: ``body`` = width x height of the square face, ``length`` overall incl.
#: the lens [S98]; ``*_EST`` = drawn from product photos.
CAMERAS: Dict[str, Dict] = {
    "caddx-ratel-2": dict(
        name="Caddx Ratel 2 (2.1 mm lens)",
        body=19.0,  # 19 x 19 x 20 mm [S98]
        length=20.0,
        lens_mm=2.1,  # 2.1 mm lens, 165 deg FOV [S98]
        mass_g=5.9,  # [S98]
        body_color="#1c1d20",
        accent_color="#c8102e",  # Ratel 2 red lens ring option [S98]
        body_len_EST=13.0,  # aluminium housing; lens the rest of the length
        lens_d_EST=14.0,  # lens holder ring
        barrel_d_EST=11.0,
        side_hole_EST=(-1.5, 0.0),  # M2 side hole (x, z) from the centre
    ),
}


def camera_spec(sku: str) -> Dict:
    if sku not in CAMERAS:
        raise KeyError(f"Unknown camera {sku!r}; known: {sorted(CAMERAS)}")
    return dict(CAMERAS[sku], sku=sku)


@part(category="FPV/Camera internals", name="Camera body")
class CameraBody(Part):
    """Aluminium housing: rounded 19 mm square body, rear connector socket,
    M2 holes in both sides.

    Example::

        from cadbuildr.electronics.fpv import CameraBody

        CameraBody(sku="caddx-ratel-2")

    Args:
        sku: camera model (a key of ``CAMERAS``).
    """

    def __init__(self, sku: OneOf[list(CAMERAS)] = "caddx-ratel-2"):
        c = camera_spec(sku)
        b, L = c["body"], c["body_len_EST"]
        x0 = -c["length"] / 2.0
        # the body runs along +X: a rounded square in the YZ plane
        rbox(self, 0.0, 0.0, b, b, 2.0, x0, x0 + L, plane="yz")
        # rear connector socket and the cooling grooves
        box(self, 0.0, 0.0, 9.0, 3.2, x0 - 1.2, x0 + 0.01, plane="yz")
        for z in (-5.0, 0.0, 5.0):
            box(self, 9.5, z, 0.6, 1.0, x0 + 3.0, x0 + L - 3.0, cut=True, plane="yz")
            box(self, -9.5, z, 0.6, 1.0, x0 + 3.0, x0 + L - 3.0, cut=True, plane="yz")
        hx, hz = c["side_hole_EST"]
        # M2 side holes, through the side walls only (xz sketch: extrudes -Y)
        hole(self, hx, hz, 2.0, -b / 2 - 0.1, -b / 2 + 1.5, plane="xz")
        hole(self, hx, hz, 2.0, b / 2 - 1.5, b / 2 + 0.1, plane="xz")
        self.paint(c["body_color"])


@part(category="FPV/Camera internals", name="Camera lens")
class CameraLens(Part):
    """Lens holder ring, lens barrel and the front glass (dark).

    Example::

        from cadbuildr.electronics.fpv import CameraLens

        CameraLens(sku="caddx-ratel-2")

    Args:
        sku: camera model (a key of ``CAMERAS``).
    """

    def __init__(self, sku: OneOf[list(CAMERAS)] = "caddx-ratel-2"):
        c = camera_spec(sku)
        x0 = -c["length"] / 2.0 + c["body_len_EST"]
        x1 = c["length"] / 2.0
        cyl(self, 0.0, 0.0, c["lens_d_EST"], x0 - 0.01, x0 + 2.5, plane="yz")
        cyl(self, 0.0, 0.0, c["barrel_d_EST"], x0 + 2.49, x1, plane="yz")
        # knurled grip ring
        for k in range(12):
            a = 2 * math.pi * k / 12
            y, z = 7.0 * math.cos(a), 7.0 * math.sin(a)
            cyl(self, y, z, 1.2, x0 + 0.3, x0 + 2.2, cut=True, plane="yz")
        hole(self, 0.0, 0.0, 6.0, x1 - 1.2, x1, plane="yz")
        self.paint(c["accent_color"])


@part(category="FPV/Camera internals", name="Camera glass")
class CameraGlass(Part):
    """The lens' front element, set 1 mm into the barrel.

    Example::

        from cadbuildr.electronics.fpv.camera import CameraGlass

        CameraGlass(sku="caddx-ratel-2")

    Args:
        sku: camera model (a key of ``CAMERAS``).
    """

    def __init__(self, sku: OneOf[list(CAMERAS)] = "caddx-ratel-2"):
        c = camera_spec(sku)
        x1 = c["length"] / 2.0
        cyl(self, 0.0, 0.0, 6.2, x1 - 1.4, x1 - 0.9, plane="yz")
        self.paint("#16324f")


@assembly(
    category="FPV",
    name="Micro FPV camera (real SKU)",
    configurations={"Caddx Ratel 2": dict(sku="caddx-ratel-2")},
)
class MicroCamera(Assembly):
    """A 19 mm micro FPV camera (:data:`CAMERAS`): body, lens and glass.

    Example::

        from cadbuildr.electronics.fpv import MicroCamera

        MicroCamera(sku="caddx-ratel-2")

    Interfaces (default inputs, mm): ``side_left`` PlaneFace at (-1.5, 9.5, 0),
    facing +Y; ``side_right`` PlaneFace at (-1.5, -9.5, 0), facing -Y.

    Args:
        sku: :data:`CAMERAS` key.
    """

    def __init__(self, sku: OneOf[list(CAMERAS)] = "caddx-ratel-2"):
        c = camera_spec(sku)
        body = CameraBody(sku)
        self.ground(body)
        self.ground(CameraLens(sku))
        self.ground(CameraGlass(sku))
        hx, hz = c["side_hole_EST"]
        for name, y in (("side_left", c["body"] / 2), ("side_right", -c["body"] / 2)):
            a = body.add_anchor(
                make_anchor(
                    name,
                    (hx, y, hz),
                    z_axis=(0.0, 1.0 if y > 0 else -1.0, 0.0),
                    x_axis=(1.0, 0.0, 0.0),
                )
            )
            body.add_interface(PlaneFace(name="camera_side"), a)
            self.expose(body.interface(name), name)
        self.sku, self.spec, self.name_ = sku, c, c["name"]
        self.size = (c["length"], c["body"], c["body"])
