"""0.3.0 layout: old import names, the sub-library item ids, no import cycle."""

import importlib
import subprocess
import sys
import warnings

import pytest


@pytest.mark.parametrize(
    "old, new, sub",
    [
        ("cadbuildr.batteries", "cadbuildr.electronics.batteries", "cells"),
        ("cadbuildr.enclosures", "cadbuildr.electronics.enclosures", "styles.printed"),
    ],
)
def test_old_import_names_point_at_the_new_modules(old, new, sub):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        old_mod = importlib.import_module(old)
    assert old_mod is importlib.import_module(new)
    assert importlib.import_module(f"{old}.{sub}") is importlib.import_module(
        f"{new}.{sub}"
    )
    assert (
        any(issubclass(w.category, DeprecationWarning) for w in caught)
        or old in sys.modules
    )


def test_old_names_share_classes():
    from cadbuildr.batteries import CellPack as OldPack
    from cadbuildr.electronics.batteries import CellPack
    from cadbuildr.electronics.enclosures import CellPack as EnclosurePack
    from cadbuildr.enclosures import Enclosure as OldEnclosure
    from cadbuildr.electronics.enclosures import Enclosure

    assert OldPack is CellPack is EnclosurePack
    assert OldEnclosure is Enclosure


@pytest.mark.parametrize(
    "first",
    [
        "cadbuildr.electronics.enclosures",
        "cadbuildr.electronics.batteries",
        "cadbuildr.enclosures",
        "cadbuildr.electronics",
    ],
)
def test_imports_in_any_order_without_a_cycle(first):
    code = (
        f"import {first}\n"
        "import cadbuildr.electronics as e\n"
        "from cadbuildr.electronics.enclosures import BoardEnclosure\n"
        "from cadbuildr.electronics.batteries import CylindricalCell\n"
        "e.PCB\n"
    )
    subprocess.run([sys.executable, "-W", "ignore", "-c", code], check=True)


def test_sub_library_items_get_scoped_ids():
    from cadbuildr.electronics.batteries import CellPack, CylindricalCell
    from cadbuildr.electronics.enclosures import BoardEnclosure

    assert (
        CylindricalCell.__library_item__.id == "electronics.batteries:CylindricalCell"
    )
    assert CellPack.__library_item__.id == "electronics.batteries:CellPack"
    assert BoardEnclosure.__library_item__.id == "electronics.enclosures:BoardEnclosure"


def test_sub_library_errors_are_electronics_errors():
    from cadbuildr.electronics import ElectronicsError
    from cadbuildr.electronics import EnclosureError as TrayError
    from cadbuildr.electronics.batteries import BatteryError
    from cadbuildr.electronics.enclosures import EnclosureError, FitError

    assert issubclass(BatteryError, ElectronicsError)
    assert issubclass(FitError, EnclosureError)
    assert issubclass(EnclosureError, TrayError)
    assert issubclass(EnclosureError, ValueError)
