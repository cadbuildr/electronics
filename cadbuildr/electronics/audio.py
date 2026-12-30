"""Audio parts: a small round speaker, mono class-D amplifier breakouts
(I2S MAX98357A, analog PAM8302) and an I2S MEMS microphone breakout.

Board positions are the Adafruit EAGLE ``.brd`` coordinates (bottom-left
origin, inch grid) moved to the board centre.

Sources:
- Speaker: Adafruit 3968 (https://www.adafruit.com/product/3968): 40 mm,
  4 ohm, 20 mm deep, 27.3 g. The Open Duck v2 BOM buys a generic 40 mm 4
  ohm 3 W speaker (amazon.fr B086JH2BTD), same envelope.
- MAX98357A: Adafruit 3006 (https://www.adafruit.com/product/3006,
  https://github.com/adafruit/Adafruit-MAX98357-I2S-Amp-Breakout): board
  17.78 x 19.05, 2 x 2.5 holes at (2.54, 16.51) / (15.24, 16.51), 7-pin
  header on y = 2.54 (VIN GND SD GAIN DIN BCLK LRC), 3.5 mm terminal block
  at y = 15.49; 1.2 g. The Open Duck v2 BOM buys the Youmile clone
  (DR-YM-492, amazon.fr B08SM2MR9Z) of this board.
- PAM8302: Adafruit 2130 (https://www.adafruit.com/product/2130,
  https://github.com/adafruit/Adafruit-PAM8302-Mono-Amplifier-PCB): board
  24.13 x 15.24, 2 x 2.2 holes at (21.59, 2.29) / (21.59, 12.95), 5-pin
  header on x = 3.05, terminal block at x = 20.45; 1.4 g.
- SPH0645LM4H mic: Adafruit 3421 (https://www.adafruit.com/product/3421,
  https://github.com/adafruit/Adafruit-I2S-MEMS-Microphone-Breakout-PCB):
  board 16.51 x 12.7, 2 x 2.5 holes at (2.54, 10.16) / (13.97, 10.16),
  bottom sound port at (8.26, 7.82), 6-pin header on y = 2.54; 0.4 g. The
  Open Duck v2 BOM buys this exact board (amazon.fr B06XNL2GBW).

Estimated: the speaker's cone / magnet split (magnet 22 mm, 12 deep) and
tab positions; chip bodies.
"""

from __future__ import annotations

from typing import ClassVar, Dict

from cadbuildr.foundation import Part, make_anchor
from cadbuildr.foundation.library import OneOf, assembly, part

from ._shapes import box, cyl, face, port
from .components.module_parts import Chip
from .components import PinHeader, ScrewTerminal
from .errors import ElectronicsError
from .interfaces import ConnectorPort
from .pcb import PCB
from .purchase import Purchase, bom_of

__all__ = ["AMPLIFIERS", "AudioAmplifier", "I2SMicrophone", "SPEAKERS", "Speaker"]

SPEAKERS: Dict[str, Dict] = {
    "40 mm 4 ohm 3 W": dict(
        d=40.0,
        depth=20.0,
        magnet_d=22.0,
        rim=2.5,
        purchase=Purchase(
            part_number="3968",
            designation="Speaker 40 mm round, 4 ohm, 3-5 W",
            manufacturer="Adafruit",
            vendor="Adafruit",
            url="https://www.adafruit.com/product/3968",
            unit_cost=4.95,
            mass_g=27.3,
            sources=(
                "https://www.adafruit.com/product/3968",
                "https://www.amazon.fr/dp/B086JH2BTD",
            ),
            category="Audio",
        ),
    ),
}


@part(
    category="Audio",
    name="Speaker",
    standard="Round full-range speaker (40 mm)",
    configurations={k: dict(model=k) for k in SPEAKERS},
)
class Speaker(Part):
    """Round speaker, cone up: the rim (front face) at ``z = 0`` with the
    cone below it and the magnet at the back (-Z).

    Interfaces: ``front`` ``PlaneFace`` on the rim (+Z = where the sound
    goes; it lands on the back of a grille); ``back`` on the magnet;
    ``terminals`` ``ConnectorPort`` kind ``solder-tab`` on the rim edge.

    Example::

        from cadbuildr.electronics import Speaker

        Speaker(model="40 mm 4 ohm 3 W")

    Args:
        model: ``SPEAKERS`` key.
    """

    TABLE: ClassVar[Dict] = SPEAKERS

    def __init__(self, model: OneOf[SPEAKERS] = "40 mm 4 ohm 3 W"):
        if model not in self.TABLE:
            raise ElectronicsError(
                f"Unknown speaker {model!r}; pick {list(self.TABLE)}"
            )
        s = self.TABLE[model]
        d, depth = s["d"], s["depth"]
        cyl(self, 0.0, 0.0, d, -s["rim"], 0.0)  # rim / frame
        cyl(
            self, 0.0, 0.0, d - 2.0 * s["rim"], -depth + 12.0, -s["rim"] + 0.01
        )  # basket
        cyl(self, 0.0, 0.0, s["magnet_d"], -depth, -depth + 12.01)  # magnet
        cyl(self, 0.0, 0.0, d - 2.0 * s["rim"] - 1.0, -1.5, 0.01, cut=True)  # cone dish
        box(
            self, d / 2.0 - 4.0, 0.0, 4.0, 6.0, -s["rim"] - 0.8, -s["rim"] + 0.01
        )  # tab block
        self.paint("#202024")
        self.model, self.diameter, self.depth = model, d, depth
        face(self, "front", (0.0, 0.0, 0.0))
        face(self, "back", (0.0, 0.0, -depth), z_axis=(0.0, 0.0, -1.0))
        port(
            self,
            "terminals",
            "solder-tab",
            6.0,
            0.8,
            (d / 2.0, 0.0, -s["rim"] - 0.4),
            (1.0, 0.0, 0.0),
        )

    def __bom__(self):
        return bom_of(self.TABLE[self.model]["purchase"])


AMPLIFIERS: Dict[str, Dict] = {
    "MAX98357A": dict(
        board=(17.78, 19.05),
        holes=((2.54, 16.51), (15.24, 16.51)),
        hole_d=2.5,
        header=dict(n=7, at=(8.89, 2.54), rot=0),
        terminal=dict(at=(8.84, 15.49), rot=180),
        chip=(3.0, 3.0, 0.8, (8.89, 9.0)),
        color="#1d4f91",
        purchase=Purchase(
            part_number="3006",
            designation="I2S 3 W class-D mono amplifier breakout, MAX98357A",
            manufacturer="Adafruit",
            vendor="Adafruit",
            url="https://www.adafruit.com/product/3006",
            unit_cost=5.95,
            mass_g=1.2,
            sources=("https://github.com/adafruit/Adafruit-MAX98357-I2S-Amp-Breakout",),
            category="Audio",
        ),
    ),
    "PAM8302": dict(
        board=(24.13, 15.24),
        holes=((21.59, 2.29), (21.59, 12.95)),
        hole_d=2.2,
        header=dict(n=5, at=(3.05, 7.62), rot=90),
        terminal=dict(at=(20.45, 7.54), rot=90),
        chip=(3.0, 3.0, 1.1, (11.0, 7.62)),
        color="#1d4f91",
        purchase=Purchase(
            part_number="2130",
            designation="Mono 2.5 W class-D audio amplifier breakout, PAM8302",
            manufacturer="Adafruit",
            vendor="Adafruit",
            url="https://www.adafruit.com/product/2130",
            unit_cost=3.95,
            mass_g=1.4,
            sources=(
                "https://github.com/adafruit/Adafruit-PAM8302-Mono-Amplifier-PCB",
            ),
            category="Audio",
        ),
    ),
}


@assembly(
    category="Modules/Audio",
    name="Audio amplifier breakout",
    standard="Adafruit mono class-D amplifier (MAX98357A I2S / PAM8302)",
    configurations={k: dict(model=k) for k in AMPLIFIERS},
)
class AudioAmplifier(PCB):
    """Mono class-D amplifier breakout: ``mount_1`` / ``mount_2``, the
    input header (``port_J1``, pins down) and the speaker terminal block
    (``port_J2``, wires enter from the board edge).

    Example::

        from cadbuildr.electronics import AudioAmplifier

        AudioAmplifier(model="MAX98357A")

    Other interfaces (default inputs, mm): ``top`` PlaneFace at (0, 0, 1.6),
    facing +Z; ``bottom`` PlaneFace at (0, 0, 0), facing -Z;
    ``mount_<n>_under`` ScrewHole (n = 1 to 2), facing -Z.

    Args:
        model: ``MAX98357A`` (I2S in, what the Pi drives directly) or
            ``PAM8302`` (analog in).
        headers: solder the input header.
    """

    TABLE: ClassVar[Dict] = AMPLIFIERS

    def __init__(self, model: OneOf[AMPLIFIERS] = "MAX98357A", headers: bool = True):
        if model not in self.TABLE:
            raise ElectronicsError(
                f"Unknown amplifier {model!r}; pick {list(self.TABLE)}"
            )
        a = self.TABLE[model]
        w, h = a["board"]
        super().__init__(w, h, color=a["color"], name=f"Amplifier {model}")
        self.model = model
        c = lambda x, y: (x - w / 2.0, y - h / 2.0)  # noqa: E731
        hx, hy = c(*a["header"]["at"])
        if headers:
            self.place(
                PinHeader(positions=a["header"]["n"]),
                ref="J1",
                x=hx,
                y=hy,
                rotation=a["header"]["rot"],
                side="bottom",
            )
        tx, ty = c(*a["terminal"]["at"])
        self.place(
            ScrewTerminal(2, pitch=3.5),
            ref="J2",
            x=tx,
            y=ty,
            rotation=a["terminal"]["rot"],
        )
        cl, cw, ch, cat = a["chip"]
        self.place(Chip(cl, cw, ch), ref="U1", x=c(*cat)[0], y=c(*cat)[1])
        for x, y in a["holes"]:
            self.mounting_hole(*c(x, y), diameter=a["hole_d"])

    def __bom__(self):
        return bom_of(self.TABLE[self.model]["purchase"], explode=False)


@assembly(
    category="Modules/Audio",
    name="I2S MEMS microphone breakout",
    standard="Adafruit I2S MEMS microphone (SPH0645LM4H), 16.5 x 12.7 mm",
)
class I2SMicrophone(PCB):
    """Adafruit I2S MEMS microphone breakout (SPH0645LM4H, bottom port):
    ``mount_1`` / ``mount_2``, the 6-pin header (``port_J1``) and
    ``sound``: a ``ConnectorPort`` kind ``acoustic`` on the underside at the
    sound hole (-Z out): the hole in the shell lines up with it.

    Example::

        from cadbuildr.electronics import I2SMicrophone

        I2SMicrophone(headers=True)

    Other interfaces (default inputs, mm): ``top`` PlaneFace at (0, 0, 1.6),
    facing +Z; ``mount_<n>_under`` ScrewHole (n = 1 to 2), facing -Z.

    Args:
        headers: solder the header (pins down).
    """

    PURCHASE: ClassVar[Purchase] = Purchase(
        part_number="3421",
        designation="Adafruit I2S MEMS microphone breakout, SPH0645LM4H",
        manufacturer="Adafruit",
        vendor="Adafruit",
        url="https://www.adafruit.com/product/3421",
        unit_cost=6.95,
        mass_g=0.4,
        sources=(
            "https://github.com/adafruit/Adafruit-I2S-MEMS-Microphone-Breakout-PCB",
        ),
        category="Audio",
    )

    def __init__(self, headers: bool = True):
        w, h = 16.51, 12.7
        super().__init__(w, h, color="black", name="I2S MEMS microphone SPH0645")
        c = lambda x, y: (x - w / 2.0, y - h / 2.0)  # noqa: E731
        if headers:
            self.place(
                PinHeader(positions=6), ref="J1", x=0.0, y=c(0, 2.54)[1], side="bottom"
            )
        sx, sy = c(8.26, 7.82)
        self.place(Chip(3.5, 2.65, 0.98, color="#b8bcc2"), ref="U1", x=sx, y=sy)
        for x, y in ((2.54, 10.16), (13.97, 10.16)):
            self.mounting_hole(*c(x, y), diameter=2.5)
        self.board.add_operations(
            self.board.drill_operations(
                self.board.add_anchor(
                    make_anchor("sound_hole", (sx, sy, self.thickness))
                ),
                1.0,
            )
        )
        node = self.board.add_interface(
            ConnectorPort(kind="acoustic", width=1.0, height=1.0),
            self.board.add_anchor(make_anchor("sound", (sx, sy, 0.0), z_down=True)),
        )
        self.expose(node, "sound", group="ports")

    def __bom__(self):
        return bom_of(self.PURCHASE, explode=False)
