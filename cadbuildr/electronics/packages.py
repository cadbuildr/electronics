"""Catalog-driven package configurables: one library item per package family,
whose ``package`` input is a ``OneOf`` table read from ``data/packages.json``.

Adding a row to the JSON adds an option (and a named configuration) to the
matching item — no code. Every item is a :class:`GeneratedComponent`, so the
body and the IPC-7351 land pattern come from the same dimensions::

    pcb.place(SmallOutlinePackage("TSSOP-20"), "U2", 10, 0)
    pcb.place(SOTPackage("SOT-23-5"), "U3", 0, 8)
    pcb.place(CatalogPart("AMS1117-3.3"), "U4", -10, 0)     # MPN -> SOT-223
"""

from __future__ import annotations

from typing import Any, ClassVar

from cadbuildr.foundation.library import OneOf, part

from .catalog import Catalog
from .errors import UnknownPackage, UnknownPart
from .families import GeneratedComponent

_CATALOG = Catalog.load()


def _table(family: str) -> dict[str, dict[str, Any]]:
    """``{code: {description, ipc_name, kicad_fp, ...}}`` of one family."""
    return {
        code: {
            "description": pkg.description,
            "ipc_name": pkg.ipc_name,
            "kicad_fp": pkg.kicad_fp,
            "jedec": pkg.jedec,
            "pins": pkg.dims.get("pins"),
            "mounting": pkg.mounting,
        }
        for code, pkg in _CATALOG.packages_of(family).items()
    }


CHIP = _table("chip")
GULLWING_DUAL = _table("gullwing_dual")
GULLWING_QUAD = _table("gullwing_quad")
NOLEAD = _table("nolead")
DIP_PACKAGES = _table("dip")
SOT = _table("sot")
TO = _table("to")
PARTS: dict[str, dict[str, Any]] = {
    mpn: {
        "package": p.package,
        "manufacturer": p.manufacturer,
        "category": p.category,
        **p.attrs,
    }
    for mpn, p in _CATALOG.parts.items()
}


class _CatalogPackage(GeneratedComponent):
    """Shared constructor: resolve ``package`` in ``TABLE`` and build it."""

    TABLE: ClassVar[dict] = {}

    def _build(self, package: str) -> None:
        if package not in self.TABLE:
            raise UnknownPackage(
                f"{type(self).__name__}: unknown package {package!r}; pick one of {list(self.TABLE)}"
            )
        pkg = _CATALOG.package(package)
        GeneratedComponent.__init__(self, pkg.family, pkg.dims)
        self.package = package


@part(
    category="Passives/Chip (SMD)",
    name="Chip package (R / C / diode)",
    standard="EIA / IPC-7351B RESC, CAPC, SOD",
)
class ChipPackage(_CatalogPackage):
    """Two-terminal SMD chip: 0402-2512 resistors, MLCC capacitors, SOD-123 / SMA diodes.

    Example::

        from cadbuildr.electronics import ChipPackage

        ChipPackage(package="R_0805")

    Frame (default inputs, mm): ``seat`` at (0, 0, 0), facing -Z.

    Args:
        package: catalog package code.
    """

    TABLE: ClassVar[dict] = CHIP

    def __init__(self, package: OneOf[CHIP] = "R_0805"):
        self._build(package)


@part(
    category="ICs/Surface-mount",
    name="Small-outline package (SOIC / TSSOP / MSOP)",
    standard="JEDEC MS-012 / MO-153 / MO-187",
)
class SmallOutlinePackage(_CatalogPackage):
    """Dual gull-wing IC package with an IPC-7351B land pattern.

    Example::

        from cadbuildr.electronics import SmallOutlinePackage

        SmallOutlinePackage(package="SOIC-8")

    Frame (default inputs, mm): ``seat`` at (0, 0, 0), facing -Z.

    Args:
        package: catalog package code.
    """

    TABLE: ClassVar[dict] = GULLWING_DUAL

    def __init__(self, package: OneOf[GULLWING_DUAL] = "SOIC-8"):
        self._build(package)


@part(
    category="ICs/Surface-mount",
    name="Quad flat package (TQFP / LQFP)",
    standard="JEDEC MS-026",
)
class QuadFlatPackage(_CatalogPackage):
    """Quad gull-wing IC package with an IPC-7351B land pattern.

    Example::

        from cadbuildr.electronics import QuadFlatPackage

        QuadFlatPackage(package="TQFP-32")

    Frame (default inputs, mm): ``seat`` at (0, 0, 0), facing -Z.

    Args:
        package: catalog package code.
    """

    TABLE: ClassVar[dict] = GULLWING_QUAD

    def __init__(self, package: OneOf[GULLWING_QUAD] = "TQFP-32"):
        self._build(package)


@part(
    category="ICs/Surface-mount",
    name="QFN / DFN package",
    standard="JEDEC MO-220 / MO-229",
)
class QFNPackage(_CatalogPackage):
    """No-lead IC package (lands under the body edge + exposed thermal pad).

    Example::

        from cadbuildr.electronics import QFNPackage

        QFNPackage(package="QFN-32_5x5")

    Frame (default inputs, mm): ``seat`` at (0, 0, 0), facing -Z.

    Args:
        package: catalog package code.
    """

    TABLE: ClassVar[dict] = NOLEAD

    def __init__(self, package: OneOf[NOLEAD] = "QFN-32_5x5"):
        self._build(package)


@part(
    category="ICs/Through-hole",
    name="Dual in-line package",
    standard="JEDEC MS-001 / MS-011",
)
class DualInlinePackage(_CatalogPackage):
    """Through-hole DIP with IPC-7251 holes and annular pads.

    Example::

        from cadbuildr.electronics import DualInlinePackage

        DualInlinePackage(package="DIP-8")

    Frame (default inputs, mm): ``seat`` at (0, 0, 0), facing -Z.

    Args:
        package: catalog package code.
    """

    TABLE: ClassVar[dict] = DIP_PACKAGES

    def __init__(self, package: OneOf[DIP_PACKAGES] = "DIP-8"):
        self._build(package)


@part(
    category="Semiconductors/Transistors & regulators",
    name="SOT package",
    standard="JEDEC TO-236 / MO-178 / TO-261",
)
class SOTPackage(_CatalogPackage):
    """Small-outline transistor (SOT-23-3/5/6, SOT-223): MOSFETs, BJTs, LDOs.

    Example::

        from cadbuildr.electronics import SOTPackage

        SOTPackage(package="SOT-23-3")

    Frame (default inputs, mm): ``seat`` at (0, 0, 0), facing -Z.

    Args:
        package: catalog package code.
    """

    TABLE: ClassVar[dict] = SOT

    def __init__(self, package: OneOf[SOT] = "SOT-23-3"):
        self._build(package)


@part(
    category="Semiconductors/Transistors & regulators",
    name="TO package (TO-92 / TO-220)",
    standard="JEDEC TO-92 / TO-220AB",
)
class TOPackage(_CatalogPackage):
    """Through-hole transistor outline. A TO-220 carries ``tab_hole``
    (``ScrewHole`` M3, group ``heatsink``) for a heatsink screw.

    Example::

        from cadbuildr.electronics import TOPackage

        TOPackage(package="TO-220-3")

    Frame (default inputs, mm): ``tab_hole`` ScrewHole at (0, 2.25, 12.8),
    facing +Y.

    Args:
        package: catalog package code.
    """

    TABLE: ClassVar[dict] = TO

    def __init__(self, package: OneOf[TO] = "TO-220-3"):
        self._build(package)


@part(category="Catalog", name="Catalog part (by MPN)")
class CatalogPart(GeneratedComponent):
    """A real part by manufacturer part number: MPN -> package -> generated
    body + land pattern (rows of ``data/parts.csv``).

    Example::

        from cadbuildr.electronics import CatalogPart

        CatalogPart(mpn="NE555P")

    Frame (default inputs, mm): ``seat`` at (0, 0, 0), facing -Z.

    Args:
        mpn: manufacturer part number.
    """

    PARTS: ClassVar[dict] = PARTS

    def __init__(self, mpn: OneOf[PARTS] = "NE555P"):
        row = _CATALOG.parts.get(mpn)
        if row is None:
            raise UnknownPart(f"Unknown part {mpn!r}; pick one of {list(self.PARTS)}")
        pkg = _CATALOG.package(row.package)
        GeneratedComponent.__init__(self, pkg.family, pkg.dims)
        self.package = row.package
        self.mpn = mpn
        self.value = str(row.attrs.get("value", ""))
        color = row.color()
        if color:
            self.paint(color)


__all__ = [
    "ChipPackage",
    "SmallOutlinePackage",
    "QuadFlatPackage",
    "QFNPackage",
    "DualInlinePackage",
    "SOTPackage",
    "TOPackage",
    "CatalogPart",
]
