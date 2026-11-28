"""Named errors: everything the library raises on bad input derives from
:class:`ElectronicsError` (a ``ValueError``), so callers can catch the family
and agents get a message that names the fix."""

from __future__ import annotations


class ElectronicsError(ValueError):
    """Base class of every error ``cadbuildr.electronics`` raises on bad input."""


class PlacementError(ElectronicsError):
    """A ``PCB.place`` call that cannot be honoured (duplicate ref, bad side,
    a component placed twice)."""


class FootprintError(ElectronicsError):
    """A component whose land pattern cannot be built from its inputs (odd pin
    count for a dual-row package, unknown size...)."""


class UnknownPackage(ElectronicsError, KeyError):
    """A package code the catalog does not know."""

    def __str__(self) -> str:  # KeyError would repr() the message
        return str(self.args[0]) if self.args else ""


class UnknownPart(ElectronicsError, KeyError):
    """A manufacturer part number the catalog does not know."""

    def __str__(self) -> str:
        return str(self.args[0]) if self.args else ""


class EnclosureError(ElectronicsError):
    """An enclosure that cannot be built around the given board."""


__all__ = [
    "ElectronicsError",
    "PlacementError",
    "FootprintError",
    "UnknownPackage",
    "UnknownPart",
    "EnclosureError",
]
