"""Electromechanical parts: crystals, tactile buttons, rotary encoders, slide switches, buzzers."""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation import make_anchor
from cadbuildr.foundation.interfaces import Shaft, ShaftEnd
from cadbuildr.foundation.library import Num, OneOf, part
from cadbuildr.stdlib.choices import pick

from ..constants import COLORS, CRYSTAL_FREQUENCIES, TACTILE_SIZES
from .._solids import (
    add_box,
    add_box_y,
    add_cylinder_x,
    add_cylinder_z,
    add_lead_z,
    add_pin_z,
    add_revolved_z,
)
from ..errors import FootprintError
from ..footprint import ElectronicComponent, Footprint, Pad, two_pad


@part(category="Electromechanical/Crystals", name="HC-49 crystal", standard="HC-49/U")
class Crystal(ElectronicComponent):
    """HC-49 quartz crystal — a low metal can lying on its side.

    Example::

        from cadbuildr.electronics import Crystal

        Crystal(frequency="16MHz", lead_spacing=4.88)

    Frame (default inputs, mm): ``seat`` at (0, 0, 0), facing -Z.

    Args:
        frequency: nominal frequency, for the BOM only, or any other text (it
            only names the part in the BOM).
        lead_spacing: hole-to-hole pitch.
    """

    def __init__(
        self,
        frequency: OneOf[CRYSTAL_FREQUENCIES] = "16MHz",
        lead_spacing: Num(min=3.5, max=6.0, step=0.01) = 4.88,
    ):
        super().__init__()
        self.frequency = frequency
        self.lead_spacing = lead_spacing
        axis_z = 2.2
        add_cylinder_x(self, 2.0, 11.0, cz=axis_z)
        # Flatten the can a touch with a top plate for the classic HC-49 look.
        add_box(self, 11.0, 4.5, 0.6, z0=axis_z + 1.6)
        self.paint(COLORS.metal_shell)
        for sx in (-1, 1):
            add_lead_z(self, sx * lead_spacing / 2.0, 0.0, radius=0.25, depth=3.0)
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name="HC49",
            pads=two_pad(self.lead_spacing, drill=0.8),
            courtyard=(13.0, 5.5),
        )


@part(
    category="Electromechanical/Switches",
    name="Tactile push button",
    standard="6x6 / 12x12 mm THT",
)
class TactileButton(ElectronicComponent):
    """Through-hole tactile push button (4 legs).

    Anchor ``actuator`` sits on top of the plunger (+Z up): align a keycap
    or an enclosure button hole to it.

    Example::

        from cadbuildr.electronics import TactileButton

        TactileButton(size="6x6")

    Args:
        size: switch body size.
    """

    SIZES: ClassVar[dict] = TACTILE_SIZES

    def __init__(self, size: OneOf[SIZES] = "6x6"):
        super().__init__()
        if size not in self.SIZES:
            raise FootprintError(
                f"Unknown tactile switch size {size!r}; pick {list(self.SIZES)}"
            )
        s = self.SIZES[size]
        self.size = size
        body, height = s["body"], s["height"]
        b2 = body / 2.0

        # Moulded plastic base + slightly inset stamped metal top cover.
        add_box(self, body, body, height - 0.45, z0=0.0)
        add_box(self, body - 0.2, body - 0.2, 0.45, z0=height - 0.45)
        # Four corner heat-stake bosses (classic Omron B3F tactile switch).
        boss_off = b2 - 0.75
        for sx in (-1, 1):
            for sy in (-1, 1):
                add_cylinder_z(
                    self, 0.45, 0.25, cx=sx * boss_off, cy=sy * boss_off, z0=height
                )
        # Circular plunger bezel collar + stepped round actuator cap.
        cap_r = s["cap_d"] / 2.0
        add_cylinder_z(self, cap_r + 0.35, 0.35, z0=height)
        add_cylinder_z(self, cap_r, s["cap_h"], z0=height)

        px, py = s["pad_x"] / 2.0, s["pad_y"] / 2.0
        self._pads = [
            Pad(-px, -py, drill=1.0, pad_diameter=1.8, name="1"),
            Pad(px, -py, drill=1.0, pad_diameter=1.8, name="2"),
            Pad(-px, py, drill=1.0, pad_diameter=1.8, name="3"),
            Pad(px, py, drill=1.0, pad_diameter=1.8, name="4"),
        ]
        # Side-exiting bent gull/THT legs from the housing edge out to each pad.
        for pad in self._pads:
            sx = 1.0 if pad.x > 0 else -1.0
            add_box(
                self,
                abs(pad.x) - b2 + 0.5,
                0.7,
                0.35,
                cx=sx * (b2 + abs(pad.x)) / 2.0,
                cy=pad.y,
                z0=0.4,
            )
            add_pin_z(self, pad.x, pad.y, 0.55, top=0.75, bottom=-3.0)
        self.paint(COLORS.plastic_black)
        self.add_port(
            f"button-{size}",
            s["cap_d"],
            s["cap_d"],
            (0.0, 0.0, height + s["cap_h"]),
            (0.0, 0.0, 1.0),
            name="actuator",
        )
        self.add_seat()

    def footprint(self) -> Footprint:
        name = (
            "SW_TACT_6MM"
            if self.size.startswith("6x6")
            else f"SW_TACT_{self.size.split('x')[0]}MM"
        )
        c = self.SIZES[self.size]["pad_x"] + 0.5
        return Footprint(name=name, pads=self._pads, courtyard=(c, c))


#: TT Electronics EN11 styles: height from the board to the mounting face, push
#: switch, bushing thread ("" = plain)
ENCODER_STYLES: dict[str, dict] = {
    "HSB": dict(height=6.2, switch=True, thread=""),
    "HNB": dict(height=5.0, switch=False, thread=""),
    "HSM": dict(height=6.6, switch=True, thread="M7x0.75"),
    "HNM": dict(height=5.4, switch=False, thread="M7x0.75"),
}
#: bushing code -> its length and, per shaft length, the length of the flat
ENCODER_BUSHINGS: dict[str, dict] = {
    "A": dict(length=5.0, flats={12: 5.0, 15: 7.0, 20: 10.0, 25: 12.0, 30: 12.0}),
    "B": dict(length=7.0, flats={15: 5.0, 20: 10.0, 25: 12.0, 30: 12.0}),
}
ENCODER_SHAFTS = (12, 15, 20, 25, 30)


@part(
    category="Electromechanical/Switches",
    name="Rotary encoder",
    standard="TT Electronics EN11, 11 mm, top adjust",
)
class RotaryEncoder(ElectronicComponent):
    """11 mm rotary encoder standing on the board, with a flatted 6 mm shaft
    (TT Electronics EN11, data sheet issue H:
    https://www.ttelectronics.com/TTElectronics/media/ProductFiles/Datasheet/EN11.pdf).

    Frame: shaft axis on Z, the three signal pins (A C B) at -Y, the two
    switch pins (D E) at +Y. ``shaft`` is a ``Shaft`` on the mounting face,
    ``shaft_end`` the ``ShaftEnd`` a knob stops on, ``bushing`` a ``Shaft`` for
    the panel hole and ``actuator`` the opening a lid needs over the shaft.

    From the data sheet: body outline and height, bushing, shaft, flat, pins
    and board holes. Estimated: the split of the body into metal frame and
    plastic, its lug width and the neck under the shaft of the switch types.

    Example::

        from cadbuildr.electronics import RotaryEncoder

        RotaryEncoder(style="HSB", bushing="A", shaft_length=15)

    Args:
        style: ``HSB`` (push switch, plain bushing), ``HNB`` (no switch, plain),
            ``HSM`` / ``HNM`` (the same with an M7x0.75 bushing).
        bushing: ``A`` 5 mm or ``B`` 7 mm long.
        shaft_length: from the mounting face to the tip.
        detents: ``1`` (20 detents, 20 pulses), ``0`` (none, 20 pulses),
            ``2`` (none, 15 pulses) or ``3`` (30 detents, 15 pulses).
    """

    STYLES: ClassVar[dict] = ENCODER_STYLES
    WIDTH, SWITCH_SIDE, SIGNAL_SIDE = 11.7, 7.25, 6.5
    SHAFT_D, FLAT, BUSHING_D, STROKE = 6.0, 4.5, 7.0, 0.5
    FRAME = 2.0  # metal frame under the mounting face

    def __init__(
        self,
        style: OneOf[ENCODER_STYLES] = "HSB",
        bushing: OneOf[ENCODER_BUSHINGS] = "A",
        shaft_length: OneOf[ENCODER_SHAFTS] = 15,
        detents: OneOf[("0", "1", "2", "3")] = "1",
    ):
        style = pick("style", style, ENCODER_STYLES, FootprintError)
        super().__init__()
        if style not in self.STYLES or bushing not in ENCODER_BUSHINGS or str(detents) not in "0123":
            raise FootprintError(f"Unknown EN11 encoder {style!r} / {bushing!r} / {detents!r}")
        s, b = self.STYLES[style], ENCODER_BUSHINGS[bushing]
        length = int(shaft_length)
        if length not in b["flats"]:
            raise FootprintError(f"Bushing {bushing} comes with shafts {list(b['flats'])}, not {length}")
        self.part_number = f"EN11-{style}{detents}{bushing}F{length}"
        self.style, self.bushing, self.shaft_length, self.detents = style, bushing, length, str(detents)
        top = self.mounting_height = s["height"]
        self.tip = top + length
        w, up, low = self.WIDTH, self.SWITCH_SIDE, self.SIGNAL_SIDE
        cy = (up - low) / 2.0
        add_box(self, w - 0.8, up + low - 1.0, top - self.FRAME + 0.1, cy=cy, z0=0.0)
        add_box(self, w, up + low, self.FRAME, cy=cy, z0=top - self.FRAME)
        for sx in (-1, 1):  # the frame's lugs, soldered in the slots beside the shaft
            add_box(self, 0.6, 2.0, top + 1.8, cx=sx * (w / 2.0 - 0.3), z0=-1.8)
        r, h = self.SHAFT_D / 2.0, b["length"]
        add_cylinder_z(self, self.BUSHING_D / 2.0, h, z0=top)
        neck = top + h + (0.7 if s["switch"] else 0.0)
        if s["switch"]:
            add_cylinder_z(self, 1.75, 0.8, z0=top + h - 0.05)
        add_revolved_z(self, [(0.0, neck - 0.01), (r, neck - 0.01), (r, self.tip - 1.0), (r - 1.0, self.tip), (0.0, self.tip)])
        flat = b["flats"][length]
        add_box(self, 2 * r + 1, 2.0, flat + 1.0, cy=self.FLAT - r + 1.0, z0=self.tip - flat, cut=True)

        self._pads = [Pad(x, -7.5, drill=1.1, pad_diameter=1.8, name=n) for x, n in ((-2.5, "A"), (0.0, "C"), (2.5, "B"))]
        if s["switch"]:
            self._pads += [Pad(x, 7.0, drill=1.1, pad_diameter=1.8, name=n) for x, n in ((-2.5, "D"), (2.5, "E"))]
        for pad in self._pads:  # bent terminals, 3.5 mm below the board face
            edge = -low if pad.y < 0 else up
            y0, y1 = sorted((pad.y + (-0.2 if pad.y < 0 else 0.2), edge - (-0.8 if pad.y < 0 else 0.8)))
            add_box(self, 0.9, y1 - y0, 0.4, cx=pad.x, cy=(y0 + y1) / 2.0, z0=1.0)
            add_box(self, 0.9, 0.4, 4.9, cx=pad.x, cy=pad.y, z0=-3.5)
        self.paint(COLORS.metal_shell)

        shaft = self.add_anchor(make_anchor("shaft", (0.0, 0.0, top), z_axis=(0, 0, 1), x_axis=(1, 0, 0)))
        self.add_interface(Shaft(d=self.SHAFT_D), shaft, group="shaft")
        neck_ = self.add_anchor(make_anchor("bushing", (0.0, 0.0, top), z_axis=(0, 0, 1), x_axis=(1, 0, 0)))
        self.add_interface(Shaft(d=self.BUSHING_D), neck_, group="mount")
        end = self.add_anchor(make_anchor("shaft_end", (0.0, 0.0, self.tip), z_axis=(0, 0, 1), x_axis=(1, 0, 0)))
        self.add_interface(ShaftEnd(d=self.SHAFT_D), end, group="shaft")
        self.add_port("encoder-6", self.BUSHING_D, self.BUSHING_D, (0.0, 0.0, self.tip), (0.0, 0.0, 1.0), name="actuator")
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name=f"ENCODER_EN11_{self.style}",
            pads=self._pads,
            courtyard=(self.WIDTH + 1.0, 16.5),
        )

    def __bom__(self) -> dict:
        return {
            "part_number": self.part_number,
            "designation": f"Rotary encoder {self.part_number}",
            "procurement": "buy",
            "extra": {"manufacturer": "TT Electronics"},
        }


@part(
    category="Electromechanical/Switches",
    name="Slide switch (SPDT)",
    standard="SS12D00-style, 2.54 mm",
)
class SlideSwitch(ElectronicComponent):
    """SPDT slide switch with the lever out of local -Y (``port``: cut a slot
    in the enclosure wall there).

    Example::

        from cadbuildr.electronics import SlideSwitch

        SlideSwitch()
    """

    def __init__(self):
        super().__init__()
        # Stamped metal outer housing + recessed front actuator slot on -Y.
        add_box(self, 8.6, 3.5, 3.5, z0=0.0)
        add_box_y(self, 5.2, 1.8, -1.77, -0.8, cz=1.85, cut=True)
        # Side mounting tabs.
        for sx in (-1, 1):
            add_box(self, 0.8, 2.2, 0.4, cx=sx * 4.5, z0=0.0)
        # Sliding actuator lever with grip grooves.
        add_box(self, 1.6, 2.6, 1.5, cx=-1.0, cy=-2.9, z0=1.1)
        for gx in (-1.35, -0.65):
            add_box(self, 0.22, 2.0, 0.25, cx=gx, cy=-3.1, z0=2.4, cut=True)
        # Three flat THT solder lugs dropping below the board.
        self._pads = [
            Pad(x, 0.0, drill=0.9, pad_diameter=1.6, name=str(i + 1))
            for i, x in enumerate((-2.54, 0.0, 2.54))
        ]
        for pad in self._pads:
            add_box(self, 0.65, 0.35, 3.0, cx=pad.x, cy=pad.y, z0=-3.0)
        self.paint(COLORS.metal_shell)
        self.add_port("slide-switch", 4.5, 2.0, (0.0, -1.75, 2.5), (0.0, -1.0, 0.0))
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name="SW_SLIDE_SPDT", pads=self._pads, courtyard=(9.0, 4.5))


@part(
    category="Electromechanical/Audio",
    name="Buzzer",
    configurations={
        "12 mm": dict(diameter=12.0, height=9.5),
        "9 mm": dict(diameter=9.0, height=5.5),
    },
)
class Buzzer(ElectronicComponent):
    """Round magnetic / piezo buzzer on two pins; ``port`` is the sound hole (+Z).

    Example::

        from cadbuildr.electronics import Buzzer

        Buzzer(diameter=12.0, height=9.5)

    Args:
        diameter: body diameter.
        height: body height above the board.
        lead_spacing: pin pitch.
    """

    def __init__(
        self,
        diameter: Num(min=6.0, max=30.0, step=0.5) = 12.0,
        height: Num(min=3.0, max=15.0, step=0.5) = 9.5,
        lead_spacing: Num(min=2.54, max=15.0, step=0.01) = 7.6,
    ):
        super().__init__()
        if lead_spacing >= diameter:
            raise FootprintError(
                f"Buzzer lead_spacing {lead_spacing} must be < diameter {diameter}"
            )
        self.diameter, self.height, self.lead_spacing = diameter, height, lead_spacing
        add_cylinder_z(self, diameter / 2.0, height, z0=0.0)
        self.paint(COLORS.plastic_black)
        for sx in (-1, 1):
            add_lead_z(self, sx * lead_spacing / 2.0, 0.0, radius=0.3, depth=3.0)
        self.add_port("buzzer", 2.0, 2.0, (0.0, 0.0, float(height)), (0.0, 0.0, 1.0))
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name=f"BUZZER_{self.diameter:g}MM",
            pads=two_pad(self.lead_spacing, drill=0.9),
            courtyard=(self.diameter + 0.5, self.diameter + 0.5),
        )


__all__ = ["Crystal", "TactileButton", "RotaryEncoder", "SlideSwitch", "Buzzer"]
