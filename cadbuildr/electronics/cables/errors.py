"""Named errors of :mod:`cadbuildr.electronics.cables` (all ``ElectronicsError``)."""

from __future__ import annotations

from ..errors import ElectronicsError


class CableError(ElectronicsError):
    """Base class of every error the cables sub-library raises on bad input."""


class UnknownSection(CableError, KeyError):
    """A cable section name the catalogue does not know."""

    def __str__(self) -> str:
        return str(self.args[0]) if self.args else ""


class UnknownConnector(CableError, KeyError):
    """A cable-side connector kind the catalogue does not know."""

    def __str__(self) -> str:
        return str(self.args[0]) if self.args else ""


class RouteError(CableError):
    """A route that cannot be built (fewer than two points, a waypoint that
    doubles back on itself, an endpoint that cannot be resolved)."""


class MateError(CableError):
    """A cable plug offered to a port of another kind."""


__all__ = [
    "CableError",
    "UnknownSection",
    "UnknownConnector",
    "RouteError",
    "MateError",
]
