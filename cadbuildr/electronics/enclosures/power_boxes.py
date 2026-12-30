"""Power enclosures generated around what goes inside: a blade-fuse rack
and a sealed-lead-acid battery box.

* ``FuseRack(ways, size, mount)`` — a ``FuseBlock`` in a printed case with a
  window over every fuse (pull and swap fuses with the lid on), a feed gland
  and an output gland, mounted on a DIN rail, a wall or a T-slot profile.
* ``SLABatteryBox(count, model, columns, style)`` — ``count`` 12 V SLA
  blocks laid out in a grid, held down by the lid, vented (lead-acid
  batteries vent hydrogen when overcharged, so the box is never sealed),
  with a gland for the main leads. A box larger than a printer bed takes
  the ``flatpack`` (laser-cut) or ``sheet_metal`` style.

Both are plain ``Enclosure`` subclasses: ``check()``, ``bom()``,
``summary()`` and the outside mounting interfaces behave as for any
generated case.
"""

from __future__ import annotations

from typing import Any, Dict, List

from cadbuildr.foundation.library import Num, OneOf
from cadbuildr.electronics._library import assembly

from ..batteries.cells import SLA, SLABlock
from ..fuses import BLADE_FUSES, FUSE_BLOCK_WAYS, FuseBlock
from .enclosure import Enclosure, MOUNTS, SLOT_MOUNTS
from .errors import EnclosureError
from .styles import make_style

GLAND_THREADS = ["none", "M12", "M16", "M20", "M25"]


def _printed_mount(mount: str) -> Dict[str, Any]:
    if mount not in MOUNTS:
        raise EnclosureError(f"Unknown mount {mount!r}; pick one of {MOUNTS}")
    return dict(
        ears=mount == "wall",
        din="TS35x7.5" if mount == "din" else None,
        slot=mount if mount in SLOT_MOUNTS else None,
    )


@assembly(
    category="Enclosures",
    name="Blade fuse rack",
    standard="N-way ISO 8820-3 fuse block in a printed case",
    configurations={
        "6-way on DIN rail": dict(ways=6, size="regular", mount="din"),
        "4-way mini, wall": dict(ways=4, size="mini", mount="wall"),
        "12-way on 2020 slot": dict(ways=12, size="regular", mount="2020"),
    },
)
class FuseRack(Enclosure):
    """A blade fuse block in a printed case: a lid window over each fuse,
    a feed gland on -X and an output gland on -Y, mounted on a DIN rail, a
    wall or a T-slot profile.

    Example::

        from cadbuildr.electronics.enclosures import FuseRack

        FuseRack(ways=6, size="regular", mount="din")

    Other interfaces (default inputs, mm): ``rim`` PlaneFace at (0, 0, 48.5),
    facing +Z.

    Args:
        ways: fused circuits.
        size: blade fuse size.
        rating: rating of every way, A (``ratings`` overrides it).
        mount: ``din``, ``wall``, ``2020`` / ``3030`` / ``4040`` or ``none``.
        closure: lid closure (``screws`` / ``snap``).
        bosses: ``self_tap`` pilots or heat-set ``insert`` holes.
        feed_gland: gland thread for the feed cable (``none`` = no gland).
        out_gland: gland thread for the output loom.
        wall: wall thickness, mm.
        ratings: per-way ratings (A); 0 leaves a way empty.
    """

    def __init__(
        self,
        ways: OneOf[list(FUSE_BLOCK_WAYS)] = 6,
        size: OneOf[list(BLADE_FUSES)] = "regular",
        rating: Num(min=1, max=80, step=0.5) = 10,
        mount: OneOf[MOUNTS] = "din",
        closure: OneOf[["screws", "snap"]] = "screws",
        bosses: OneOf[["self_tap", "insert"]] = "insert",
        feed_gland: OneOf[GLAND_THREADS] = "M16",
        out_gland: OneOf[GLAND_THREADS] = "M20",
        wall: Num(min=1.6, max=5, step=0.2) = 2.4,
        ratings: Any = None,
    ):
        block = FuseBlock(ways=ways, size=size, ratings=ratings or [rating])
        style = make_style(
            "printed",
            wall=float(wall),
            closure=closure,
            bosses=bosses,
            **_printed_mount(mount),
        )
        glands: List[Any] = []
        if feed_gland != "none":
            glands.append(("-x", feed_gland))
        if out_gland != "none":
            glands.append(("-y", out_gland))
        super().__init__(
            contents=[block],
            style=style,
            clearance=2.0,
            headroom=2.0,
            glands=glands,
            name=f"{ways}-way fuse rack",
        )
        self.block, self.mount = block, mount

    def bom(self) -> List[Dict[str, Any]]:
        return super().bom() + self.block.bom()


@assembly(
    category="Enclosures",
    name="SLA battery box",
    standard="n x 12 V sealed lead-acid blocks in a vented case",
    configurations={
        "1 x 7 Ah printed": dict(count=1, model="Yuasa NP7-12", style="printed"),
        "2 x 7 Ah printed": dict(count=2, model="Yuasa NP7-12", columns=1),
        "6 x 7 Ah laser-cut (UPS)": dict(count=6, model="Yuasa NP7-12", columns=2, style="flatpack"),
    },
)
class SLABatteryBox(Enclosure):
    """``count`` 12 V SLA blocks in a vented box generated around them.

    Example::

        from cadbuildr.electronics.enclosures import SLABatteryBox

        SLABatteryBox(count=1, model="Yuasa NP7-12", style="printed")

    Interfaces (default inputs, mm): ``rim`` PlaneFace at (0, 0, 104.5), facing
    +Z.

    Args:
        count: number of blocks.
        model: SLA block (``SLA`` table; blocks of the same envelope swap).
        columns: blocks per row (rows stack along Y).
        style: ``printed``, ``flatpack`` or ``sheet_metal``.
        mount: printed mounting (``wall``, ``2020``...; ``none``).
        gland: gland thread for the main leads.
        gap: spacing between blocks, mm (air for cooling).
        wall: wall / panel thickness (0 = the style's default).
    """

    def __init__(
        self,
        count: Num(min=1, max=12, step=1) = 2,
        model: OneOf[list(SLA)] = "Yuasa NP7-12",
        columns: Num(min=1, max=6, step=1) = 1,
        style: OneOf[["printed", "flatpack", "sheet_metal"]] = "printed",
        mount: OneOf[MOUNTS] = "none",
        gland: OneOf[GLAND_THREADS] = "M20",
        gap: Num(min=2, max=30, step=1) = 6,
        wall: Num(min=0, max=8, step=0.2) = 0,
    ):
        count, columns = int(count), int(columns)
        if count < 1:
            raise EnclosureError("an SLA box holds at least one block")
        blocks = [SLABlock(model=model) for _ in range(count)]
        kwargs: Dict[str, Any] = {"vents": "slots"}
        if wall:
            kwargs["wall"] = float(wall)
        if style == "printed":
            kwargs.update(side_vents=True, bosses="insert", **_printed_mount(mount))
            if not wall:
                kwargs["wall"] = 3.0
        elif mount != "none":
            raise EnclosureError(f"mount {mount!r} is a printed-style option")
        super().__init__(
            contents=blocks,
            style=make_style(style, **kwargs),
            arrange="grid",
            columns=min(columns, count),
            gap=float(gap),
            clearance=2.0,
            standoff=0.0 if style == "printed" else 3.0,
            headroom=4.0,
            glands=[] if gland == "none" else [("-x", gland)],
            name=f"{count} x {model} battery box",
        )
        self.blocks, self.model, self.mount = blocks, model, mount
        spec = SLA[model]
        self.mass_kg = (count * spec.mass_kg[0], count * spec.mass_kg[1])
        self.voltage_v = 12.0

    def bom(self) -> List[Dict[str, Any]]:
        return super().bom() + [
            {"item": f"12 V SLA block {self.model}", "qty": len(self.blocks), "category": "Batteries"}
        ]


__all__ = ["FuseRack", "GLAND_THREADS", "SLABatteryBox"]
