"""Pack internals against the published sources: holders,
strips, busbars, CellPack options, compression fixture."""

import math

import pytest

from cadbuildr.electronics.batteries import (
    BUSBAR_AMPACITY,
    FITS,
    STRIP_TABLE_A,
    STRIP_TABLE_B,
    VENT_CLEARANCE,
    Busbar,
    CellHolder,
    CellPack,
    CompressionFixture,
    CurrentLimitError,
    LayoutError,
    LoadError,
    NickelStrip,
    UnknownValueError,
    busbar_for,
    cell_grid,
    holder_pitch,
    strip_grade,
    strip_layers,
)
from cadbuildr.foundation import show_dag
from cadbuildr.foundation.library import get_manifest


def test_strip_tables_match_the_map():
    assert STRIP_TABLE_B == {
        (0.10, 5.0): (2.1, 3.0, 4.2),
        (0.10, 7.0): (3.0, 4.5, 6.0),
        (0.15, 7.0): (4.7, 7.0, 9.4),
        (0.20, 7.0): (6.4, 9.6, 12.8),
        (0.30, 7.0): (10.0, 15.0, 20.0),
    }
    assert STRIP_TABLE_A[(0.20, 10.0)] == (12.0, 15.0)


def test_strip_grade_and_layers():
    assert strip_grade(6.0) == "optimal"
    assert strip_grade(9.0) == "acceptable"
    with pytest.raises(CurrentLimitError, match="table B"):
        strip_grade(10.0)
    assert strip_grade(10.0, layers=2) == "optimal"
    assert strip_layers(20.0) == 3  # 20 / 9.6
    with pytest.raises(UnknownValueError):
        strip_grade(1.0, thickness=0.2, width=8.0)  # 0.2 x 8 not in table B
    assert NickelStrip(layers=2).size[2] == pytest.approx(0.4)


def test_busbar_ampacity_rows():
    assert {k: v[2] for k, v in BUSBAR_AMPACITY.items()} == {
        "1/8 x 1/2": 153.0,
        "1/8 x 1": 270.0,
        "1/4 x 1": 400.0,
        "1/4 x 2": 710.0,
    }
    assert busbar_for(300) == "1/4 x 1"
    with pytest.raises(CurrentLimitError):
        busbar_for(800)


def test_busbar_pitch_and_check():
    stack = Busbar(model="EVE LF280K", gap=2.0)
    assert stack.pitch == pytest.approx(72.0 + 2.0)
    inline = Busbar(model="EVE LF304", layout="inline", gap=2.0)
    assert inline.pitch == pytest.approx(123.0 + 2.0)  # pole c-c + gap
    assert stack.torque_max == 8.0 and inline.torque_max == 6.0
    with pytest.raises(CurrentLimitError, match="1/4 x 1"):
        Busbar(bar="1/8 x 1", current=300.0)


def test_holder_fits_and_gap():
    bore, pitch = holder_pitch(18.55, "commercial")
    assert bore == pytest.approx(18.40)  # = the 18.4 mm commercial spacer [S63]
    assert FITS["snug"] == 0.3 and FITS["free"] == 1.0
    h = CellHolder(cell="18650", gap=3.0, mica=True)
    assert h.gap == pytest.approx(3.0)
    with pytest.raises(LayoutError):
        CellHolder(depth=8)


def test_honeycomb_is_smaller():
    """~13 % smaller footprint (derived); the half-pitch shift costs a little at 10 x 10."""
    sq = cell_grid(10, 10, 20.0, "square")
    hc = cell_grid(10, 10, 20.0, "honeycomb")
    row = hc[1][1] - hc[0][1]
    assert row == pytest.approx(20.0 * math.sqrt(3) / 2)

    def area(c):
        xs, ys = [p[0] for p in c], [p[1] for p in c]
        return (max(xs) - min(xs) + 20) * (max(ys) - min(ys) + 20)

    assert 0.07 < 1 - area(hc) / area(sq) < 1 - math.sqrt(3) / 2  # -> 13.4 % as n grows


def test_cellpack_legacy_size_kept():
    pack = CellPack(cell="26650", series=4, parallel=4)
    assert pack.size[0] == pytest.approx(4 * (26.4 + 0.3 + 1.6) + 1.6)
    assert pack.voltage == pytest.approx(12.8)
    assert pack.vent_faces == ("top", "bottom")
    # the legacy layout is flagged by pack.check(): 1.9 mm gap, caps under the strips
    warn = sorted(i["code"] for i in pack.check() if i["severity"] != "info")
    assert warn == ["battery.cell_gap", "battery.vent_clearance"]


def test_cellpack_gap_plenum_and_strip_check():
    pack = CellPack(
        cell="18650", series=4, parallel=2, gap=2.0, plenum=True, group_current=15.0
    )
    assert pack.gap >= 2.0
    assert pack.strip_grade == "acceptable"  # 7.5 A per 0.2 x 7 strip
    flat = CellPack(cell="18650", series=4, parallel=2, gap=2.0)
    assert pack.size[2] == pytest.approx(flat.size[2] + 2 * VENT_CLEARANCE)
    assert [i for i in pack.check() if i["severity"] != "info"] == []
    with pytest.raises(CurrentLimitError):
        CellPack(cell="18650", series=4, parallel=1, group_current=12.0)
    assert CellPack(
        cell="18650", series=4, parallel=1, group_current=12.0, strip_layers=2
    ).strip == (0.2, 7.0, 2)


def test_compression_fixture_sizes_from_swelling():
    f = CompressionFixture(model="EVE LF304", cells=4, rod="M10")
    assert f.preload == (3000.0, 7000.0) and f.design_force == 30000.0
    assert f.rod_stress == pytest.approx(30000.0 / (4 * 57.99), rel=0.01)  # M10 As
    with pytest.raises(LoadError):
        CompressionFixture(model="EVE MB31", cells=2, rod="M6", rod_allowable=300)
    with pytest.raises(UnknownValueError, match="design_force"):
        CompressionFixture(model="EVE LF280K")
    assert (
        CompressionFixture(model="EVE LF280K", cells=2, design_force=20000).check()
        == []
    )


@pytest.mark.parametrize(
    "part", [CellHolder, CellPack, NickelStrip, Busbar, CompressionFixture]
)
def test_parts_build(part):
    assert show_dag(part())["DAG"]


def test_manifest_lists_pack_items():
    items = {i["cls"] for i in get_manifest("cadbuildr.electronics.batteries")["items"]}
    assert {
        "CellHolder",
        "CellPack",
        "NickelStrip",
        "Busbar",
        "CompressionFixture",
    } <= items


def test_enclosures_reexport():
    enc = pytest.importorskip("cadbuildr.electronics.enclosures")
    assert enc.CellPack is CellPack


def test_balance_header_is_xh_s_plus_1():
    from cadbuildr.electronics import balance_header

    assert CellPack(cell="26650", series=4, parallel=4).balance_pins == 5
    assert CellPack(cell="18650", series=3, parallel=1).balance_pins == 4
    assert balance_header(4)._width == pytest.approx(14.9)  # not the legacy 12.5
