"""Manufacturing styles (strategies): how a fitted cavity becomes parts."""

from __future__ import annotations

from typing import Any, Dict

from ..errors import EnclosureError
from .base import Shell, Style
from .extruded import EXTRUDED_SERIES, ExtrudedBox
from .flatpack import FlatPackBox
from .printed import PrintedShell
from .rack import RackShell
from .sheet_metal import SheetMetalShell

STYLES: Dict[str, Any] = {
    "printed": PrintedShell,
    "sheet_metal": SheetMetalShell,
    "flatpack": FlatPackBox,
    "extruded": ExtrudedBox,
    "rack": RackShell,
}


def make_style(style: Any, **kwargs: Any) -> Style:
    """A style instance from an instance, a class or a name in :data:`STYLES`.

    ``**kwargs`` are the inputs of that style's class, for example
    ``make_style("printed", vents="hex")``.
    """
    if isinstance(style, Style):
        if kwargs:
            raise EnclosureError("pass options to the style instance, not make_style")
        return style
    if isinstance(style, type) and issubclass(style, Style):
        return style(**kwargs)
    if isinstance(style, str) and style in STYLES:
        return STYLES[style](**kwargs)
    raise EnclosureError(
        f"Unknown enclosure style {style!r}; pick one of {list(STYLES)}"
    )


__all__ = [
    "EXTRUDED_SERIES",
    "ExtrudedBox",
    "FlatPackBox",
    "PrintedShell",
    "RackShell",
    "STYLES",
    "SheetMetalShell",
    "Shell",
    "Style",
    "make_style",
]
