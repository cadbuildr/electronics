"""Maker boards for the tests. A test that needs a maker package which is not
installed is skipped; every other test in the file still runs."""

from __future__ import annotations

import importlib
from importlib.util import find_spec

import pytest


def _installed(maker: str) -> bool:
    try:
        return find_spec(f"cadbuildr.vendors.{maker}") is not None
    except ModuleNotFoundError:  # no maker package at all
        return False


def needs_maker(*makers: str):
    """Mark: skip the test unless every ``cadbuildr-vendor-<maker>`` is installed."""
    missing = [m for m in makers if not _installed(m)]
    return pytest.mark.skipif(
        bool(missing),
        reason="needs " + ", ".join(f"cadbuildr-vendor-{m}" for m in missing),
    )


def maker_board(maker: str, name: str):
    """The board class ``name``, or a stand-in that skips the test that builds it."""
    if _installed(maker):
        return getattr(importlib.import_module(f"cadbuildr.vendors.{maker}"), name)

    def skip(*args, **kwargs):
        pytest.skip(f"{name} needs cadbuildr-vendor-{maker}")

    return skip
