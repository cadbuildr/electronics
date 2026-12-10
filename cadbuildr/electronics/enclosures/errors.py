"""Named errors: an enclosure that cannot be generated says why, loudly."""

from __future__ import annotations

from cadbuildr.electronics.errors import EnclosureError as _TrayError


class EnclosureError(_TrayError):
    """Base error of cadbuildr.electronics.enclosures (an ``ElectronicsError``,
    and a subclass of the board-tray ``cadbuildr.electronics.EnclosureError``)."""


class ContentsError(EnclosureError):
    """A content item cannot be read (no extents, unknown type...)."""


class FitError(EnclosureError):
    """The contents do not fit the chosen enclosure (series too small, wall
    too thin for a gasket groove, board too wide for the card guides...)."""


__all__ = ["EnclosureError", "ContentsError", "FitError"]
