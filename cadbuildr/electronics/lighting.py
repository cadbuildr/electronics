"""Light parts for robot faces and projectors: a 1 W power-LED emitter, a
clear acrylic diffuser disc and an LED reflector cup.

Frames: optical axis +Z, the part's mounting face on ``z = 0``.

Sources:
- 1 W emitter: Open Duck v2 BOM (amazon.fr B07C97WKHD, 1 W warm-white
  bare emitter, 3.6 V, pack of 50): dome 7 mm, 15 mm across the leads
  (product drawing). Adafruit 518 is the same emitter on a 20 mm star.
- Diffuser: Open Duck v2 BOM (amazon.fr B0C4H3PT7W, FINGERINSPIRE
  KY-FG0001-10-EU18, 60 pcs): clear acrylic discs 30 x 2 mm.
- Reflector: Open Duck v2 BOM (AliExpress 1005004447866125, 1 W LED
  reflector cup). The listing could not be read; the 20 mm cup is the common
  1 W emitter reflector size.

Estimated: emitter body (8.5 x 5.5 mm), lead width; every reflector size
(20 mm mouth, 12 mm deep, 8.6 mm seat) and the masses.
"""

from __future__ import annotations

from typing import ClassVar, Dict

from cadbuildr.foundation import Part, make_anchor
from cadbuildr.foundation.library import Num, OneOf, part

from ._shapes import box, cyl, face
from .errors import ElectronicsError
from .purchase import Purchase, bom_of

__all__ = ["AcrylicDisc", "LEDReflector", "PowerLED", "POWER_LED_COLORS"]

POWER_LED_COLORS = {
    "warm white": "#ffe3a8",
    "white": "#f4f8ff",
    "red": "#e53935",
    "blue": "#3d7bff",
}


@part(
    category="LEDs",
    name="1 W power LED emitter",
    standard="1 W bare emitter (8 mm body, 7 mm dome, gull-wing leads)",
    configurations={k: dict(color=k) for k in POWER_LED_COLORS},
)
class PowerLED(Part):
    """1 W bare LED emitter: round body with a dome lens and two gull-wing
    leads on opposite sides (along X). ``base`` (``PlaneFace``, -Z) is the
    heat slug that sits on a star or a printed seat; ``emit`` is the dome
    top, +Z along the beam; ``lead_a`` / ``lead_c`` the lead tips.

    Example::

        from cadbuildr.electronics import PowerLED

        PowerLED(color="warm white")

    Args:
        color: emitter colour (BOM and paint).
    """

    def __init__(self, color: OneOf[list(POWER_LED_COLORS)] = "warm white"):
        if color not in POWER_LED_COLORS:
            raise ElectronicsError(
                f"Unknown colour {color!r}; pick {list(POWER_LED_COLORS)}"
            )
        body_d, body_h, dome_d, dome_h, span = 8.5, 2.5, 7.0, 3.0, 15.0
        cyl(self, 0.0, 0.0, body_d, 0.0, body_h)
        cyl(self, 0.0, 0.0, dome_d, body_h - 0.01, body_h + dome_h)
        box(self, 0.0, 0.0, span, 1.2, 0.6, 0.9)  # leads
        self.paint(POWER_LED_COLORS[color])
        self.color_name = color
        face(self, "base", (0.0, 0.0, 0.0), z_axis=(0.0, 0.0, -1.0))
        self.add_anchor(make_anchor("emit", (0.0, 0.0, body_h + dome_h)))
        for name, x in (("lead_a", span / 2.0), ("lead_c", -span / 2.0)):
            self.add_anchor(
                make_anchor(
                    name,
                    (x, 0.0, 0.75),
                    z_axis=(1.0 if x > 0 else -1.0, 0.0, 0.0),
                    x_axis=(0.0, 1.0, 0.0),
                )
            )

    def __bom__(self):
        return bom_of(
            Purchase(
                part_number=f"LED-1W-{self.color_name.upper().replace(' ', '')}",
                designation=f"1 W power LED emitter, {self.color_name}, 3.6 V",
                manufacturer="generic",
                vendor="Amazon FR (upstream BOM)",
                url="https://www.amazon.fr/dp/B07C97WKHD",
                unit_cost=None,
                mass_g=0.3,
                category="LEDs",
                extra={
                    "upstream_price_eur": 0.2,
                    "pack": 50,
                    "alt_us": "Adafruit 518 (on a 20 mm star), $3.95 https://www.adafruit.com/product/518",
                },
            )
        )


@part(
    category="Optics",
    name="Acrylic diffuser disc",
    standard="Clear cast acrylic disc",
    configurations={"30 x 2 mm": dict(diameter=30, thickness=2)},
)
class AcrylicDisc(Part):
    """A clear (or frosted) acrylic disc: eye lens / LED diffuser. Bottom
    face on ``z = 0`` (``back``, -Z), ``front`` on top.

    Example::

        from cadbuildr.electronics import AcrylicDisc

        AcrylicDisc(diameter=30, thickness=2)

    Args:
        diameter: disc diameter.
        thickness: disc thickness.
    """

    def __init__(
        self,
        diameter: Num(min=5, max=100, step=1) = 30.0,
        thickness: Num(min=1, max=6, step=0.5) = 2.0,
    ):
        d, t = float(diameter), float(thickness)
        cyl(self, 0.0, 0.0, d, 0.0, t)
        self.paint("#d9eef7")
        self.diameter, self.thickness = d, t
        face(self, "back", (0.0, 0.0, 0.0), z_axis=(0.0, 0.0, -1.0))
        face(self, "front", (0.0, 0.0, t))

    def __bom__(self):
        return bom_of(
            Purchase(
                part_number=f"ACRYLIC-DISC-{self.diameter:g}x{self.thickness:g}",
                designation=f"Clear acrylic disc {self.diameter:g} x {self.thickness:g} mm",
                manufacturer="FINGERINSPIRE (KY-FG0001-10-EU18)",
                vendor="Amazon FR (upstream BOM)",
                url="https://www.amazon.fr/dp/B0C4H3PT7W",
                unit_cost=None,
                mass_g=round(
                    3.14159 * (self.diameter / 2) ** 2 * self.thickness * 1.18e-3, 2
                ),
                category="Optics",
                extra={
                    "upstream_price_eur": 0.16,
                    "pack": 60,
                    "mass_note": "PMMA 1.18 g/cm3",
                },
            ),
            material="PMMA",
        )


REFLECTORS: Dict[str, Dict] = {
    "20 mm 1 W cup": dict(mouth=20.0, depth=12.0, seat=8.6, wall=0.8),
}


@part(
    category="Optics",
    name="LED reflector cup",
    standard="Aluminised reflector cup for a 1 W emitter",
    configurations={k: dict(model=k) for k in REFLECTORS},
)
class LEDReflector(Part):
    """Reflector cup: a cone from the ``seat`` (the emitter sits in it, at
    ``z = 0``, +Z along the beam) to the ``mouth`` at ``z = depth``. Drawn
    as a stepped shell (three rings) around an open cone.

    Example::

        from cadbuildr.electronics import LEDReflector

        LEDReflector(model="20 mm 1 W cup")

    Args:
        model: ``REFLECTORS`` key.
    """

    TABLE: ClassVar[Dict] = REFLECTORS

    def __init__(self, model: OneOf[REFLECTORS] = "20 mm 1 W cup"):
        if model not in self.TABLE:
            raise ElectronicsError(
                f"Unknown reflector {model!r}; pick {list(self.TABLE)}"
            )
        r = self.TABLE[model]
        steps = 3
        for i in range(steps):
            z0 = r["depth"] * i / steps
            z1 = r["depth"] * (i + 1) / steps
            d_in = r["seat"] + (r["mouth"] - r["seat"]) * (i + 1) / steps
            cyl(self, 0.0, 0.0, d_in + 2 * r["wall"], z0 - (0.01 if i else 0.0), z1)
            cyl(self, 0.0, 0.0, d_in, z0 - 0.02, z1 + 0.02, cut=True)
        self.paint("#d7dade")
        self.model, self.mouth, self.depth = model, r["mouth"], r["depth"]
        face(self, "seat", (0.0, 0.0, 0.0), z_axis=(0.0, 0.0, -1.0))
        face(self, "mouth", (0.0, 0.0, r["depth"]))

    def __bom__(self):
        return bom_of(
            Purchase(
                part_number="LED-REFLECTOR-20MM-1W",
                designation="LED reflector cup 20 mm for 1 W emitter",
                manufacturer="generic",
                vendor="AliExpress (upstream BOM)",
                url="https://www.aliexpress.com/item/1005004447866125.html",
                unit_cost=None,
                mass_g=1.0,
                category="Optics",
                extra={
                    "upstream_price_eur": 2.0,
                    "geometry": "estimate (listing unreadable)",
                },
            )
        )
