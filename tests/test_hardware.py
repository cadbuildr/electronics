"""Standoffs."""

import pytest

from cadbuildr.electronics import ElectronicsError, RoundStandoff


def test_round_standoff_seats_on_a_screw_hole_and_refuses_a_thin_wall():
    post = RoundStandoff("M2", 6)
    assert (post.length, post.d, post.bore) == (6.0, 3.0, 1.6)
    assert post.interface("top") is not None and post.interface("bottom") is not None
    assert RoundStandoff("M2", 6, d=3.5).d == 3.5
    with pytest.raises(ElectronicsError):
        RoundStandoff("M2", 6, d=2.0)
