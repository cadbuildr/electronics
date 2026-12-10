"""Cell designations: the IEC 61960-3 form and the common trade codes.

IEC 61960-3 (paywalled; public summary [S1]
https://en.wikipedia.org/wiki/Battery_nomenclature) uses
``N1 A1 A2 A3 N2/N3/N4-N5``:

- N1 cells in series (multi-cell batteries only)
- A1 negative electrode: ``I`` Li-ion, ``L`` Li metal or alloy
- A2 positive electrode: ``C`` cobalt, ``N`` nickel, ``M`` manganese,
  ``V`` vanadium, ``T`` titanium. ``F`` (LiFePO4, "IFR") is not in the
  public summary; it is a vendor label [S2], accepted and flagged.
- A3 shape: ``R`` cylindrical, ``P`` prismatic
- N2 max diameter (R) or max thickness (P), N3 max width (P only),
  N4 max overall height, mm; N5 parallel count, only when > 1.

Examples [S1]: ``ICR19/66`` (cylinder 19 x 66), ``ICP9/35/48``.

Trade codes (maker names, not the IEC form, and rounded [S6]):
- cylindrical ``DDLL0`` (18650 = 18 x 65, trailing 0 for round) [S3];
  ``DDLL`` without the 0 (4680) is also used;
- pouch ``TTWWLL``: thickness in 0.1 mm, width, length in mm
  (503450 = 5.0 x 34 x 50 [S4]; LP803040 = 8 x 30 x 40 [S5]).

IEC figures are **maximum** envelopes; trade figures are **nominal**.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from .errors import DesignationError

NEGATIVE = {"I": "Li-ion", "L": "Li metal or alloy"}
POSITIVE = {
    "C": "cobalt",
    "N": "nickel",
    "M": "manganese",
    "V": "vanadium",
    "T": "titanium",
}
VENDOR_POSITIVE = {"F": "LiFePO4 (vendor label, not IEC) [S2]"}
SHAPE = {"R": "cylindrical", "P": "prismatic"}


@dataclass(frozen=True)
class Designation:
    """A parsed designation. ``shape`` is ``cylindrical`` / ``prismatic`` /
    ``pouch``; ``diameter`` (cylindrical) or ``thickness`` + ``width``
    (prismatic, pouch) and ``height`` (length) in mm. ``is_max`` is True for
    IEC (maximum envelope) and False for trade codes (nominal, rounded)."""

    code: str
    shape: str
    height: float
    is_max: bool
    diameter: Optional[float] = None
    thickness: Optional[float] = None
    width: Optional[float] = None
    series: int = 1
    parallel: int = 1
    negative: Optional[str] = None
    positive: Optional[str] = None
    vendor_code: bool = False


_IEC = re.compile(
    r"^(\d*)([IL])([A-Z])([RP])(\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)(?:/(\d+(?:\.\d+)?))?(?:-(\d+))?$"
)


def parse(code: str) -> Designation:
    """Parse an IEC 61960-3 designation or a trade code; DesignationError
    when it is neither."""
    c = code.strip().upper().replace(" ", "")
    m = _IEC.match(c)
    if m:
        n1, a1, a2, a3, x, y, z, n5 = m.groups()
        vendor = a2 in VENDOR_POSITIVE
        if a2 not in POSITIVE and not vendor:
            raise DesignationError(
                f"{code!r}: unknown positive electrode letter {a2!r}; pick {list(POSITIVE)}"
            )
        common = dict(
            code=code,
            is_max=True,
            series=int(n1) if n1 else 1,
            parallel=int(n5) if n5 else 1,
            negative=NEGATIVE[a1],
            positive=POSITIVE.get(a2) or VENDOR_POSITIVE[a2],
            vendor_code=vendor,
        )
        if a3 == "R":
            if z is not None:
                raise DesignationError(
                    f"{code!r}: a cylindrical (R) designation has two figures, D/H"
                )
            return Designation(
                shape="cylindrical", diameter=float(x), height=float(y), **common
            )
        if z is None:
            raise DesignationError(
                f"{code!r}: a prismatic (P) designation has three figures, T/W/H"
            )
        return Designation(
            shape="prismatic",
            thickness=float(x),
            width=float(y),
            height=float(z),
            **common,
        )
    m = re.match(r"^(?:LP)?(\d+)$", c)
    if not m:
        raise DesignationError(
            f"{code!r} is neither IEC 61960-3 (e.g. ICR19/66, ICP9/35/48) nor a trade code (18650, 503450)"
        )
    digits = m.group(1)
    if c.startswith("LP") or len(digits) == 6:
        if len(digits) != 6:
            raise DesignationError(f"{code!r}: a pouch code is TTWWLL (6 digits)")
        return Designation(
            code=code,
            shape="pouch",
            thickness=int(digits[:2]) / 10.0,
            width=float(digits[2:4]),
            height=float(digits[4:]),
            is_max=False,
        )
    if len(digits) == 5 and digits.endswith("0"):
        return Designation(
            code=code,
            shape="cylindrical",
            diameter=float(digits[:2]),
            height=float(digits[2:4]),
            is_max=False,
        )
    if len(digits) == 4:
        return Designation(
            code=code,
            shape="cylindrical",
            diameter=float(digits[:2]),
            height=float(digits[2:]),
            is_max=False,
        )
    raise DesignationError(
        f"{code!r}: trade codes are DDLL0 / DDLL (cylindrical) or TTWWLL (pouch)"
    )


__all__ = ["Designation", "NEGATIVE", "POSITIVE", "SHAPE", "parse"]
