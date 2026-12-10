"""pack.check(): Wh, strip / busbar current, creepage, cell gap, vent clearance,
lead glands and the BMS board seated on its pad."""

import math

import pytest

from cadbuildr.electronics.batteries import Busbar, CellPack
from cadbuildr.electronics.batteries.checks import (
    CREEPAGE_400V,
    CREEPAGE_63V,
    energy_wh,
    gland_issues,
    min_net_gap,
    rect_gap,
    required_creepage,
)
from cadbuildr.electronics.batteries.pack import BMS_INSULATION


def _codes(issues, severity):
    return sorted(i["code"] for i in issues if i["severity"] == severity)


def _issue_shape(i):
    return set(i) == {
        "severity",
        "code",
        "interfaces",
        "components",
        "delta",
        "message",
        "fix",
    }


def test_issues_have_the_assembly_check_shape():
    issues = CellPack(cell="18650", series=4, parallel=2).check()
    assert issues and all(_issue_shape(i) for i in issues)
    assert all(i["components"] == ["pack_4s2p_18650"] for i in issues)


def test_energy_against_100_wh_and_20_wh_per_cell():  # [S139]
    assert energy_wh(4, 2, 3.6, 3.5) == pytest.approx(100.8)
    assert energy_wh(4, 2, None, 3.5) is None
    over = CellPack(
        cell="18650", series=4, parallel=2, cell_voltage=3.6, capacity_ah=3.5
    )
    assert "battery.energy" in _codes(over.check(), "warning")
    assert over.energy_wh == pytest.approx(100.8)
    under = CellPack(
        cell="18650", series=4, parallel=2, cell_voltage=3.6, capacity_ah=3.0
    )
    assert "battery.energy" in _codes(under.check(), "info")
    big_cell = CellPack(
        cell="26650", series=1, parallel=1, cell_voltage=3.6, capacity_ah=6.0
    )
    assert "battery.cell_energy" in _codes(big_cell.check(), "warning")
    unknown = CellPack(cell="18650", series=4, parallel=2)
    assert "battery.energy" in _codes(unknown.check(), "info")


def test_strip_current_reported_from_table_b():  # [S76]
    pack = CellPack(cell="18650", series=4, parallel=2, group_current=15.0)
    msg = [i for i in pack.check() if i["code"] == "battery.strip_current"][0]
    assert msg["severity"] == "info" and "acceptable" in msg["message"]
    assert "7.5 A" in msg["message"]


def test_busbar_current_check():  # [S77]
    assert (
        Busbar(model="EVE LF280K", current=200).check()[0]["code"]
        == "battery.busbar_current"
    )
    assert "not checked" in Busbar(model="EVE LF280K").check()[0]["message"]


def test_creepage_rule_and_geometry():  # [S137]
    assert required_creepage(12.8) == CREEPAGE_63V == 1.25
    assert required_creepage(None) == 1.25
    assert required_creepage(96.0) == CREEPAGE_400V == 4.0
    assert rect_gap((0, 0, 1, 1), (2, 0, 3, 1)) == pytest.approx(1.0)
    assert rect_gap((0, 0, 1, 1), (2, 2, 3, 3)) == pytest.approx(math.sqrt(2))
    assert min_net_gap({"a": [(0, 0, 1, 1)], "b": [(2.0, 0, 3, 1)]})[
        0
    ] == pytest.approx(1.0)
    pack = CellPack(cell="18650", series=4, parallel=2)
    for face in ("top", "bottom"):
        gap, a, b = min_net_gap(pack.strip_nets[face])
        # neighbouring groups: pitch - strip width
        assert gap == pytest.approx(pack.pitch - pack.strip[1])
        assert gap >= 1.25
    assert _codes(pack.check(), "error") == []


def test_cell_gap_and_vent_clearance():  # [S145] [S147]
    legacy = CellPack(cell="18650", series=4, parallel=2)
    assert legacy.gap == pytest.approx(1.9)
    assert {"battery.cell_gap", "battery.vent_clearance"} <= set(
        _codes(legacy.check(), "warning")
    )
    good = CellPack(cell="18650", series=4, parallel=2, gap=2.0, plenum=True)
    assert good.vent_clearance == 2.0
    assert _codes(good.check(), "warning") == []


def test_gland_vs_cable_od():  # [S110]
    assert gland_issues([("M16", 4.5, 10.0, 6.0)], "p") == []
    err = gland_issues([("M16", 4.5, 10.0, 11.0)], "p")[0]
    assert err["severity"] == "error" and err["delta"] == {"mm": 1.0}
    assert gland_issues([("M16", 4.5, 10.0, None)], "p")[0]["severity"] == "info"
    assert (
        gland_issues([("M16", 4.5, 10.0, None, True)], "p")[0]["severity"] == "warning"
    )


def _world_bounds(asm):
    import numpy as np
    from cadbuildr.foundation.interference import _walk

    out = {}
    for leaf in _walk(asm)[0]:
        pts = np.vstack([b.corners() for b in leaf.world_boxes])
        out[leaf.path.split("/")[-1]] = (pts.min(0), pts.max(0))
    return out


@pytest.mark.parametrize("plenum", [False, True])
def test_bms_board_rests_on_its_insulating_pad(plenum):
    """Review note: the board floated 1 mm above the strips. It now sits on a
    1 mm pad that sits on the top strips (or the top plenum frame)."""
    pack = CellPack(cell="18650", series=4, parallel=2, plenum=plenum)
    b = _world_bounds(pack)
    below = b["plenum_top" if plenum else "strips_top"][1][2]
    pad_lo, pad_hi = b["bms_pad"]
    assert pad_lo[2] == pytest.approx(below)  # pad on the strips / frame
    assert pad_hi[2] - pad_lo[2] == pytest.approx(BMS_INSULATION)
    assert b["bms"][0][2] == pytest.approx(pad_hi[2])  # board on the pad
    # nothing of the board reaches below the pad (no posts into the holder)
    assert b["bms"][0][2] > b["holder"][1][2]
    assert [i for i in pack.check() if i["code"] in ("loop", "coordinates")] == []
