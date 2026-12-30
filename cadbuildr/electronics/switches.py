"""Switches bought as finished parts: Omron SS subminiature and D2F ultra
subminiature basic switches (foot-contact / limit switches) and a panel-mount
mini slide power switch.

Microswitch frame (:class:`MicroSwitch`): body 19.8 (X) x 6.4 (Y) x 10.2 (Z),
centred on X/Y, bottom on ``z = 0``, the COM terminal at the -X end, the
actuator on top. The two mounting holes run through the body along Y.

Sources:
- Omron SS catalogue B032-E1-11C
  (https://media.e-sonic.com/productfiles/mf-om/en-ss.pdf): body 19.8 x 6.4
  x 10.2; 2 x 2.35 (+0.075/-0.05) holes 9.5 +/-0.1 apart, 2.9 below the top
  and 5.1 from the COM end; pin plunger 3.2 wide; operating position (OP)
  8.4 +/-0.5 above the hole axis, pretravel 0.6, overtravel 0.4 (SS-10);
  hinge lever GL 14.5 long, OP 8.8 +/-0.8, free position 13.6 max, 3.6
  wide; solder terminals 0.5 thick with a 1.6 hole, COM 1.6 from the end
  then 8.8 to NO and 7.3 to NC; mass ~1.6 g.
- Omron D2F datasheet
  (https://omronfs.omron.com/en_US/ecb/products/pdf/en-d2f.pdf): body 12.8 x
  5.8, top 5.0 above the hole axis, holes 6.5 apart (one round 2.0, one 2.2
  wide), 1.5 above the bottom and 3.15 from the COM end; plunger 1.2 x 2.9;
  OP 5.5 above the hole axis, pretravel 0.5, overtravel 0.25; terminals 0.4
  thick, 0.9 wide, 3.5 long, 5.08 apart; mass ~0.5 g. The plunger stands
  over the hole pair's COM side as drawn: 1.2 from the COM hole (read off).
- Open Duck Mini v2 ``power_switch.stl`` (the designer's model of the
  upstream power switch, measured): 23.4 x 7.4 x 16.8 overall, 15.6 x 7.4
  body under a 23.4 x 7.4 x 1 flange with two screw ears, 5.4 x 3.8 knob
  6 tall, terminals 4 below the body.
- C&K SS series data sheet (https://www.ckswitches.com/media/1430/ss.pdf),
  SS-12D1305-G 2: frame 9 x 3.6 x 3.5, lever 1.5 wide and 2 tall, travel 2,
  terminals 0.5 x 0.3 x 3 at 2.5 pitch.

Estimated: the plunger's X position (centred over the NO terminal), plunger
thickness (2.6), terminal width (3.2) and length (6.4), the hinge-lever
pivot; the slide switch's ear holes (M2, 19 mm apart), knob travel (3 mm)
and terminal pitch.
"""

from __future__ import annotations

from typing import ClassVar, Dict

from cadbuildr.foundation import Part, make_anchor
from cadbuildr.foundation.library import OneOf, part

from ._shapes import box, face, hole, poly, port, screw_hole
from .errors import ElectronicsError
from .purchase import Purchase, bom_of

__all__ = [
    "FRAME_SLIDE_SWITCHES",
    "FrameSlideSwitch",
    "MICROSWITCHES",
    "MicroSwitch",
    "PanelSlideSwitch",
    "SLIDE_SWITCHES",
]

L, W, H = 19.8, 6.4, 10.2
HOLE_D, HOLE_PITCH, HOLE_BELOW_TOP, HOLE_FROM_COM = 2.35, 9.5, 2.9, 5.1
TERM_FROM_COM = (1.6, 1.6 + 8.8, 1.6 + 8.8 + 7.3)  # COM, NO, NC


def _shape(**k) -> Dict:
    """Body and terminal sizes of a switch family (mm, from the COM end / the top)."""
    base = dict(
        body=(L, W, H),
        hole_d=HOLE_D,
        hole_pitch=HOLE_PITCH,
        hole_below_top=HOLE_BELOW_TOP,
        hole_from_com=HOLE_FROM_COM,
        terms=TERM_FROM_COM,
        term=(3.2, 0.5, 6.4, 1.6),  # width, thickness, length, wire hole
        plunger=(TERM_FROM_COM[1], 3.2, 2.6),  # from the COM end, X, Y
        op=8.4,
        actuators=("pin", "hinge-lever"),
        port="solder-tab",
    )
    return {**base, **k}


SS = _shape()
D2F = _shape(
    body=(12.8, 5.8, 6.5),
    hole_d=2.0,
    hole_pitch=6.5,
    hole_below_top=5.0,
    hole_from_com=3.15,
    terms=(1.32, 6.4, 11.48),
    term=(0.9, 0.4, 3.5, None),
    plunger=(4.35, 1.2, 2.9),
    op=5.5,
    actuators=("pin",),
    port="solder-pads",
)

# model -> operating force class, pretravel, overtravel, price row
MICROSWITCHES: Dict[str, Dict] = {
    "SS-10": dict(
        pt=0.6,
        ot=0.4,
        force_n=0.98,
        purchase=Purchase(
            part_number="SS-10",
            designation="Omron SS-10 subminiature basic switch, pin plunger, 10.1 A",
            manufacturer="Omron",
            vendor="DigiKey",
            url="https://www.digikey.com/en/products/detail/omron-electronics-inc-emc-div/SS-10/369860",
            sku="39-SS-10-ND",
            unit_cost=2.94,
            mass_g=1.6,
            sources=("https://media.e-sonic.com/productfiles/mf-om/en-ss.pdf",),
            category="Switches/Microswitches",
        ),
    ),
    "SS-5": dict(
        pt=0.6,
        ot=0.5,
        force_n=0.98,
        purchase=Purchase(
            part_number="SS-5",
            designation="Omron SS-5 subminiature basic switch, pin plunger, 5 A",
            manufacturer="Omron",
            vendor="DigiKey",
            sku="SW868-ND",
            url="https://www.digikey.com/en/products/detail/omron-electronics-inc-emc-div/SS-5/369869",
            unit_cost=2.05,
            mass_g=1.6,
            sources=("https://media.e-sonic.com/productfiles/mf-om/en-ss.pdf",),
            category="Switches/Microswitches",
        ),
    ),
    "D2F-01": dict(
        shape=D2F,
        pt=0.5,
        ot=0.25,
        force_n=1.47,
        purchase=Purchase(
            part_number="D2F-01",
            designation="Omron D2F-01 ultra subminiature basic switch, pin plunger, 0.1 A",
            manufacturer="Omron",
            vendor="DigiKey",
            url="https://www.digikey.com/en/products/detail/aratas-formerly-omron-components/D2F-01/83260",
            sku="SW501-ND",
            unit_cost=1.55,
            mass_g=0.5,
            checked="2026-12-27",
            sources=("https://omronfs.omron.com/en_US/ecb/products/pdf/en-d2f.pdf",),
            category="Switches/Microswitches",
        ),
    ),
}
ACTUATORS = ("pin", "hinge-lever")


@part(
    category="Switches",
    name="Microswitch",
    standard="Omron SS (19.8 x 6.4 x 10.2) and D2F (12.8 x 5.8 x 6.5) basic switches",
    configurations={
        "SS-10 pin plunger": dict(model="SS-10"),
        "SS-10GL hinge lever": dict(model="SS-10", actuator="hinge-lever"),
        "SS-5 pin plunger": dict(model="SS-5"),
        "D2F-01 pin plunger": dict(model="D2F-01"),
    },
)
class MicroSwitch(Part):
    """Omron SS-5 / SS-10 / D2F-01 basic switch (foot contact, limit
    switch): body, two through mounting holes, pin plunger or hinge lever,
    three solder terminals.

    Anchors / interfaces:

    * ``mount_1`` / ``mount_2`` -> ``ScrewHole(M2)`` on the +Y face (the
      hole runs to -Y through the body; Omron gives M2.3, M2 is the nearest
      metric screw); ``mount_1_under`` / ``mount_2_under`` on the -Y face;
    * ``side`` / ``back``: ``PlaneFace`` on the +Y / -Y body faces (the
      faces that lie flat on a bracket);
    * ``actuator``: free position of the actuator tip (+Z up); ``operate``:
      the tip at the operating position; ``self.travel`` = pretravel and
      ``self.overtravel`` (mm) for the pocket that presses it;
    * ``term_com`` / ``term_no`` / ``term_nc``: ``ConnectorPort`` kind
      ``solder-tab`` (``solder-pads`` on the D2F's PCB pins) at the terminal
      tips (-Z), where wires land.

    Example::

        from cadbuildr.electronics import MicroSwitch

        MicroSwitch(model="SS-10")

    Args:
        model: ``SS-10`` (10.1 A), ``SS-5`` (5 A) or ``D2F-01`` (0.1 A).
        actuator: ``pin`` plunger or ``hinge-lever`` (GL, SS only).
    """

    TABLE: ClassVar[Dict] = MICROSWITCHES

    def __init__(
        self,
        model: OneOf[MICROSWITCHES] = "SS-10",
        actuator: OneOf[list(ACTUATORS)] = "pin",
    ):
        if model not in self.TABLE:
            raise ElectronicsError(
                f"Unknown microswitch {model!r}; pick {list(self.TABLE)}"
            )
        if actuator not in ACTUATORS:
            raise ElectronicsError(
                f"actuator must be one of {ACTUATORS}, got {actuator!r}"
            )
        spec = self.TABLE[model]
        shape = spec.get("shape", SS)
        if actuator not in shape["actuators"]:
            raise ElectronicsError(f"{model} has no {actuator!r} actuator here")
        self.model, self.actuator_kind = model, actuator
        L, W, H = shape["body"]
        x0 = -L / 2.0  # COM end
        hz = H - shape["hole_below_top"]
        first = x0 + shape["hole_from_com"]
        holes = (first, first + shape["hole_pitch"])
        # body + the two through holes (along Y)
        box(self, 0.0, 0.0, L, W, 0.0, H, r=0.4)
        for hx in holes:
            hole(self, hx, hz, shape["hole_d"], -W / 2.0, W / 2.0, plane="xz")
        # actuator
        at, plunger_x, plunger_y = shape["plunger"]
        px = x0 + at
        if actuator == "pin":
            op = hz + shape["op"]
            free = op + spec["pt"]
            box(self, px, 0.0, plunger_x, plunger_y, H - 0.01, free)
            self.travel, self.overtravel = spec["pt"], spec["ot"]
            tip_x = px
        else:  # hinge lever GL: pivot at the NC end, tip toward COM
            op, free = hz + 8.8, 13.6
            box(self, px, 0.0, 3.2, 2.6, H - 0.01, H + 1.0)  # plunger under the lever
            pivot_x = L / 2.0 - 1.0
            tip_x = pivot_x - 14.5
            t = 0.5
            poly(
                self,
                [
                    (pivot_x, H + 0.6),
                    (tip_x, free - t),
                    (tip_x, free),
                    (pivot_x, H + 0.6 + t),
                ],
                -1.8,
                1.8,
                plane="xz",
            )
            self.travel, self.overtravel = free - op, 0.4
        self.paint("#1b1b1d")
        # terminals hang below the body, solder tabs with a wire hole
        term_w, term_t, term_l, wire_hole = shape["term"]
        tips = []
        for name, d in zip(("com", "no", "nc"), shape["terms"]):
            tx = x0 + d
            box(self, tx, 0.0, term_w, term_t, -term_l, 0.01)
            if wire_hole:
                hole(self, tx, 1.8 - term_l, wire_hole, -0.3, 0.3, plane="xz")
            tips.append((name, tx))
        self.operating_height, self.free_height = float(op), float(free)

        face(
            self,
            "side",
            (0.0, W / 2.0, H / 2.0),
            z_axis=(0.0, 1.0, 0.0),
            x_axis=(1.0, 0.0, 0.0),
        )
        face(
            self,
            "back",
            (0.0, -W / 2.0, H / 2.0),
            z_axis=(0.0, -1.0, 0.0),
            x_axis=(1.0, 0.0, 0.0),
        )
        for i, hx in enumerate(holes, start=1):
            screw_hole(
                self,
                f"mount_{i}",
                (hx, W / 2.0, hz),
                "M2",
                W,
                z_axis=(0.0, 1.0, 0.0),
                x_axis=(1.0, 0.0, 0.0),
            )
            screw_hole(
                self,
                f"mount_{i}_under",
                (hx, -W / 2.0, hz),
                "M2",
                W,
                z_axis=(0.0, -1.0, 0.0),
                x_axis=(1.0, 0.0, 0.0),
                group="mount_under",
            )
        self.add_anchor(make_anchor("actuator", (tip_x, 0.0, free)))
        self.add_anchor(make_anchor("operate", (tip_x, 0.0, op)))
        for name, tx in tips:
            port(
                self,
                f"term_{name}",
                shape["port"],
                term_w,
                term_t,
                (tx, 0.0, -term_l),
                (0.0, 0.0, -1.0),
            )
        self.size = (L, W, H)

    def __bom__(self):
        p = self.TABLE[self.model]["purchase"]
        if self.actuator_kind == "hinge-lever":
            return bom_of(
                p,
                part_number=p.part_number + "GL",
                designation=p.designation.replace("pin plunger", "hinge lever"),
            )
        return bom_of(p)


SLIDE_SWITCHES: Dict[str, Dict] = {
    "Open Duck mini slide": dict(
        flange=(23.4, 7.4, 1.0),
        body=(15.6, 7.4, 6.0),
        knob=(5.4, 3.8, 6.0),
        terms=(9.2, 4.6, 4.0),
        ear_pitch=19.0,
        travel=3.0,
        purchase=Purchase(
            part_number="B0CH3JCQM5",
            designation="Panel mini slide switch, 2 position, 2 screw ears (Open Duck power switch)",
            manufacturer="generic",
            vendor="Amazon FR (upstream BOM)",
            url="https://www.amazon.fr/dp/B0CH3JCQM5",
            unit_cost=None,
            mass_g=3.0,
            sources=(
                "https://github.com/apirrone/Open_Duck_Mini/tree/v2/mini_bdx/robots/open_duck_mini_v2",
            ),
            category="Switches/Power",
            extra={
                "upstream_price_eur": 4.49,
                "mass_note": "estimate",
                "alt_us": "E-Switch 500SSP1S1M1QEA, DigiKey EG2473-ND, $5.01 (check the outline)",
            },
        ),
    ),
}


@part(
    category="Switches",
    name="Panel slide switch",
    standard="Panel-mount mini slide switch with two screw ears",
)
class PanelSlideSwitch(Part):
    """Mini slide power switch that mounts from inside a wall: the flange
    with two screw ears sits under the wall, the knob pokes out through a
    slot.

    Frame: flange top face on ``z = 0`` (``seat`` PlaneFace, +Z out through
    the wall), knob above, body and terminals below (inside). Anchors:
    ``seat``; ``ear_1`` / ``ear_2`` ScrewHole(M2) on the flange underside
    (the screw comes from inside); ``knob`` at the knob top;
    ``terminals`` ConnectorPort ``solder-tab`` (-Z). ``self.cutout`` =
    (w, h) slot the wall needs (knob + travel + 0.4 clearance).

    Example::

        from cadbuildr.electronics import PanelSlideSwitch

        PanelSlideSwitch(model="Open Duck mini slide")

    Args:
        model: ``SLIDE_SWITCHES`` key.
    """

    TABLE: ClassVar[Dict] = SLIDE_SWITCHES

    def __init__(self, model: OneOf[SLIDE_SWITCHES] = "Open Duck mini slide"):
        if model not in self.TABLE:
            raise ElectronicsError(
                f"Unknown slide switch {model!r}; pick {list(self.TABLE)}"
            )
        s = self.TABLE[model]
        self.model = model
        fw, fd, ft = s["flange"]
        bw, bd, bh = s["body"]
        kw, kd, kh = s["knob"]
        tw, td, th = s["terms"]
        box(self, 0.0, 0.0, fw, fd, -ft, 0.0, r=1.0)
        box(self, 0.0, 0.0, bw, bd, -ft - bh, -ft + 0.01)
        box(self, 0.0, 0.0, kw, kd, -0.01, kh)
        box(self, 0.0, 0.0, tw, td, -ft - bh - th, -ft - bh + 0.01)
        p = s["ear_pitch"] / 2.0
        for x in (-p, p):
            hole(self, x, 0.0, 2.2, -ft, 0.0)
        self.paint("#1c1c1f")
        face(self, "seat", (0.0, 0.0, 0.0))
        for i, x in enumerate((-p, p), start=1):
            screw_hole(
                self,
                f"ear_{i}",
                (x, 0.0, -ft),
                "M2",
                ft,
                z_axis=(0.0, 0.0, -1.0),
                group="ears",
            )
        self.add_anchor(make_anchor("knob", (0.0, 0.0, kh)))
        port(
            self,
            "terminals",
            "solder-tab",
            tw,
            td,
            (0.0, 0.0, -ft - bh - th),
            (0.0, 0.0, -1.0),
        )
        self.cutout = (kw + s["travel"] + 0.4, kd + 0.4)
        self.travel = s["travel"]

    def __bom__(self):
        return bom_of(self.TABLE[self.model]["purchase"])


FRAME_SLIDE_SWITCHES: Dict[str, Dict] = {
    "SS-12D1305-G 2": dict(
        frame=(9.0, 3.6, 3.5),
        lever=(1.5, 1.5, 2.0),
        slot=3.6,
        travel=2.0,
        pin=(0.5, 0.3, 3.0),
        pitch=2.5,
        purchase=Purchase(
            part_number="SS-12D1305-G 2",
            designation="C&K SS series miniature slide switch, 1P2T, vertical",
            manufacturer="C&K",
            vendor="C&K",
            url="https://www.ckswitches.com/media/1430/ss.pdf",
            unit_cost=None,
            mass_g=None,
            sources=("https://www.ckswitches.com/media/1430/ss.pdf",),
            category="Switches/Power",
        ),
    ),
}


@part(
    category="Switches",
    name="Miniature slide switch",
    standard="C&K SS series, 1P2T, 9 x 3.6 x 3.5 mm frame",
)
class FrameSlideSwitch(Part):
    """Miniature slide switch without screw ears: a steel frame, the lever out
    of its face and three terminals out of its back.

    Frame: the face the lever comes out of on ``z = 0`` (+Z out), the lever
    slides along X. Anchors: ``front`` PlaneFace; ``knob`` at the lever top;
    ``terminals`` ConnectorPort ``solder-tab`` (-Z) between the middle
    terminal and the one at +X, where a pair of wires lands.

    Example::

        from cadbuildr.electronics import FrameSlideSwitch

        FrameSlideSwitch(model="SS-12D1305-G 2", on=False)

    Args:
        model: ``FRAME_SLIDE_SWITCHES`` key.
        on: the lever is at its +X end.
    """

    TABLE: ClassVar[Dict] = FRAME_SLIDE_SWITCHES

    def __init__(
        self, model: OneOf[FRAME_SLIDE_SWITCHES] = "SS-12D1305-G 2", on: bool = False
    ):
        if model not in self.TABLE:
            raise ElectronicsError(
                f"Unknown slide switch {model!r}; pick {list(self.TABLE)}"
            )
        s = self.TABLE[model]
        self.model, self.travel = model, s["travel"]
        fw, fd, fh = s["frame"]
        lw, ld, lh = s["lever"]
        pw, pd, pl = s["pin"]
        box(self, 0.0, 0.0, fw, fd, -fh, 0.0)
        x = s["travel"] / 2.0 * (1.0 if on else -1.0)
        box(self, x, 0.0, lw, ld, -0.01, lh)
        for i in (-1, 0, 1):
            box(self, i * s["pitch"], 0.0, pw, pd, -fh - pl, -fh + 0.01)
        self.paint("#c4c8cc")
        face(self, "front", (0.0, 0.0, 0.0))
        self.add_anchor(make_anchor("knob", (x, 0.0, lh)))
        port(
            self,
            "terminals",
            "solder-tab",
            s["pitch"] + pw,
            pd,
            (s["pitch"] / 2.0, 0.0, -fh - pl),
            (0.0, 0.0, -1.0),
        )

    def __bom__(self):
        return bom_of(self.TABLE[self.model]["purchase"])
