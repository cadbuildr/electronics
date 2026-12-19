"""Old import path: these boards live in their maker's vendor package
(see :mod:`cadbuildr.electronics.boards`)."""

from ._moved import resolve


def __getattr__(name):
    return resolve(name, __name__)


__all__ = ['FeatherWing', 'StemmaQTBreakout', 'QwiicBreakout', 'SensorChip', 'SENSORS']
