"""Battery packs: cell data, CellPack in a sealed screwless case, CellTray, test fixture."""

import pytest

from cadbuildr.electronics.enclosures import (
    CellPack,
    CellTestFixture,
    CellTray,
    Enclosure,
    EnclosureError,
    PouchCell,
    PrintedShell,
)
from cadbuildr.electronics.enclosures.battery import BMS_PARTS, BMS_PCB, TC_GROOVE
from cadbuildr.electronics.enclosures.hardware import CELLS


def test_26650_cell_data():
    c = CELLS["26650"]
    assert 26.0 <= c["d"] <= 26.6 and 65.0 <= c["l"] <= 66.0


def test_cell_pack_4s4p_size_and_voltage():
    pack = CellPack(cell="26650", series=4, parallel=4)
    W, D, H = pack.size
    assert W == pytest.approx(D)  # 4 x 4 grid
    assert W > 4 * CELLS["26650"]["d"]
    assert H > CELLS["26650"]["l"] + BMS_PCB + BMS_PARTS
    assert pack.voltage == pytest.approx(12.8)
    assert BMS_PCB + BMS_PARTS == pytest.approx(5.0)  # the 5 mm balancer board
    assert [i for i in pack.check() if i["severity"] == "error"] == []


def test_sealed_screwless_pack_case():
    pack = CellPack(cell="26650", series=4, parallel=4, gap=2.0, plenum=True)
    case = Enclosure(
        contents=[pack],
        style=PrintedShell(closure="snap", gasket=1.5, wall=4.0),
        glands=[("+x", "M16"), ("+x", "M16"), ("-x", "M12")],
    )
    # snap hooks over a gasket: load unchecked
    codes = sorted({i["code"] for i in case.check() if i["severity"] != "info"})
    assert codes == ["seal.snap_gasket_load"]
    # the pack reports its lead glands (no OD given: a note)
    assert len(pack.lead_glands) == 3
    assert any(i["code"] == "battery.gland_cable_od" for i in case.check())
    W, D, _ = pack.size
    assert case.fit.inner[0] >= W and case.fit.inner[1] >= D
    items = [b["item"] for b in case.bom()]
    assert any("Gasket cord 1.5" in i for i in items)
    assert not any("screw" in k for k in case.parts)  # screwless


def test_cell_tray_clearance():
    tray = CellTray(cell="18650", columns=4, rows=5, clearance=1.0)
    assert tray.pockets == 20
    assert tray.pocket_d == pytest.approx(CELLS["18650"]["d"] + 1.0)


def test_unknown_cell_fails_loudly():
    with pytest.raises(EnclosureError, match="Unknown cell"):
        CellTray(cell="99999")


def test_fixture_clears_the_cell_and_has_groove():
    f = CellTestFixture(length=260, height=100, thickness=60)
    assert f.groove == TC_GROOVE
    assert f.bolt_length >= 2 * 12 + 60 + 6.5
    assert [i for i in f.check() if i["severity"] != "info"] == []
    with pytest.raises(EnclosureError, match="rods"):
        CellTestFixture(margin=10, rod_margin=10)


def test_pouch_cell():
    assert PouchCell(model="503450").voltage == pytest.approx(3.7)


def _world_bounds(asm):
    """{path: (lo, hi)} world AABB of every placed part."""
    import numpy as np
    from cadbuildr.foundation.interference import _walk

    out = {}
    for leaf in _walk(asm)[0]:
        pts = np.vstack([b.corners() for b in leaf.world_boxes])
        out[leaf.path.split("/")[-1]] = (pts.min(0), pts.max(0))
    return out


def test_cell_pack_stack_is_coaxial():
    """Holder brackets, cells, strips and balancer board share one XY centre,
    and the board's parts stay inside its outline."""
    pack = CellPack(cell="26650", series=4, parallel=4)
    b = _world_bounds(pack)
    W, D, _ = pack.size
    for name in ("holder", "cells", "strips_bottom", "strips_top", "bms_pad", "bms"):
        lo, hi = b[name]
        assert (lo[:2] + hi[:2]) / 2 == pytest.approx([0.0, 0.0], abs=1e-6), name
    lo, hi = b["bms"]
    assert hi[0] <= W / 2 - 2 and hi[1] <= D / 2 - 2  # nothing past the board edge
    assert lo[2] == pytest.approx(b["bms_pad"][1][2])  # board on its insulating pad
    assert b["bms_pad"][0][2] == pytest.approx(
        b["strips_top"][1][2]
    )  # pad on the strips


def test_glands_on_one_wall_leave_spanner_room():
    from cadbuildr.electronics.enclosures.hardware import GLANDS
    from cadbuildr.electronics.enclosures.styles.base import GLAND_WRENCH_CLEARANCE

    case = Enclosure(
        contents=[CellPack(cell="26650", series=4, parallel=4)],
        style=PrintedShell(closure="snap", gasket=1.5, wall=4.0),
        glands=[("+x", "M16"), ("+x", "M16")],
    )
    b = _world_bounds(case)
    (lo1, hi1), (lo2, hi2) = b["cable_gland_1"], b["cable_gland_2"]
    assert lo1[0] == pytest.approx(lo2[0])  # same wall
    gap = max(lo2[1] - hi1[1], lo1[1] - hi2[1])  # hex corner to hex corner
    assert gap >= 2 * GLAND_WRENCH_CLEARANCE - 1e-6
    assert hi1[1] - lo1[1] == pytest.approx(GLANDS["M16"]["af"] * 2 / 3**0.5)
