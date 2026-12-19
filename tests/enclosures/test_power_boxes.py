"""SBC enclosure family: Orange Pi 5 Pro, mount options, grid layout, blade
fuses, the fuse rack and the SLA battery box."""

import pytest

from cadbuildr.foundation import Assembly
from cadbuildr.electronics.boards import OrangePi5Pro
from cadbuildr.electronics.components import AudioJack
from cadbuildr.electronics.enclosures import (
    BOARDS,
    BoardEnclosure,
    Enclosure,
    EnclosureError,
    FuseRack,
    PrintedShell,
    SLABatteryBox,
)
from cadbuildr.electronics.batteries.cells import SLABlock
from cadbuildr.electronics.fuses import BLADE_FUSES, BladeFuse, FuseBlock


def _names(asm):
    return {i.anchor.name.value: (i.group.value if i.group is not None else None) for i in asm.interfaces}


def test_orange_pi_5_pro_outline_holes_ports():
    b = OrangePi5Pro()
    names = {i.anchor.name.value for i in b.interfaces}
    assert {f"mount_{k}" for k in range(1, 5)} <= names
    for ref in ("J-PWR", "J-HDMI0", "J-HDMI1", "J-AUDIO", "J-ETH", "J-USB1", "J-USB2"):
        assert f"port_{ref}" in names
    assert b.width == 89.0 and b.height == 56.0


def test_audio_jack_port():
    j = AudioJack()
    assert j.interface("port").spec.kind == "audio-3.5"


@pytest.mark.parametrize("board", ["RaspberryPi5", "OrangePi5Pro", "ESP32DevKit", "ArduinoUno"])
def test_family_boards_registered_and_cut(board):
    assert board in BOARDS
    e = BoardEnclosure(board=board, vents="hex")
    s = e.summary()
    assert s["openings"], "every board gets connector cutouts"


@pytest.mark.parametrize("mount,group", [("wall", "wall"), ("2020", "slot"), ("din", None)])
def test_mount_options_exposed(mount, group):
    e = BoardEnclosure(board="RaspberryPi5", mount=mount)
    names = _names(e)
    if group:
        assert group in names.values()
    else:
        assert "din" in names


def test_slot_tabs_are_on_one_line():
    e = BoardEnclosure(board="OrangePi5Pro", mount="2020")
    pos = e.base.anchor("slot_pos")
    neg = e.base.anchor("slot_neg")
    from cadbuildr.foundation.compute_functions import tf_in_component

    (tp, _), (tn, _) = tf_in_component(pos.frame, e.base), tf_in_component(neg.frame, e.base)
    assert abs(tp[1] - tn[1]) < 1e-6 and tp[0] > 0 > tn[0]
    assert e.base.interface("slot_pos").spec.size == "M5"


def test_ears_and_slot_exclusive():
    with pytest.raises(Exception):
        Enclosure(contents=[OrangePi5Pro()], style=PrintedShell(ears=True, slot="2020"))


def test_unknown_mount():
    with pytest.raises(EnclosureError):
        BoardEnclosure(board="ArduinoUno", mount="ceiling")


def test_grid_arrange():
    e = Enclosure(contents=[SLABlock() for _ in range(4)], arrange="grid", columns=2)
    W, D = e.fit.inner
    assert 300 < W < 330 and 130 < D < 150


@pytest.mark.parametrize("size", list(BLADE_FUSES))
def test_blade_fuse_sizes(size):
    s = BLADE_FUSES[size]
    f = BladeFuse(size=size, rating=s.ratings[0])
    assert f.interface("blades").spec.size == size


def test_blade_fuse_rejects_off_standard_rating():
    with pytest.raises(Exception):
        BladeFuse(size="mini", rating=12)


def test_fuse_socket_refuses_other_size():
    block = FuseBlock(ways=2, size="regular")
    a = Assembly()
    with pytest.raises(Exception):
        a.connect(BladeFuse("mini", 5).interface("blades"), block.body.interface("socket_1"))


def test_fuse_block_empty_ways():
    block = FuseBlock(ways=4, size="regular", ratings=[10, 0, 15, 0])
    assert len(block.fuses) == 2


@pytest.mark.parametrize("mount", ["din", "wall", "2020"])
def test_fuse_rack_windows_over_every_fuse(mount):
    r = FuseRack(ways=6, mount=mount)
    openings = r.summary()["openings"]
    assert sum(1 for o in openings if "feature_fuse" in o) == 6
    assert any("Blade fuse block" in line["item"] for line in r.bom())


@pytest.mark.parametrize(
    "kw", [dict(count=1), dict(count=2), dict(count=6, columns=2, style="flatpack")]
)
def test_sla_box_builds(kw):
    b = SLABatteryBox(**kw)
    assert len(b.fit.placed) == kw["count"]
    assert b.style.vents != "none", "lead-acid boxes are vented"


def test_sla_box_swaps_same_envelope_vendor():
    a = SLABatteryBox(count=2, model="Yuasa NP7-12")
    b = SLABatteryBox(count=2, model="CSB GP1272 F2")
    for x, y in zip(a.outer_size, b.outer_size):
        assert abs(x - y) < 3.0


def test_sla_box_mount_needs_printed():
    with pytest.raises(EnclosureError):
        SLABatteryBox(count=6, style="flatpack", mount="wall")


def test_heat_set_inserts_follow_stdlib():
    from cadbuildr.stdlib.standards import inserts
    from cadbuildr.electronics.enclosures.features import HEAT_SET, boss_d, pilot_d

    for size in ("M2.5", "M3", "M4"):
        i = inserts.heat_set_insert(size, "standard")
        assert pilot_d(size, "insert") == i.hole
        assert boss_d(size, "insert") >= i.outer + 2 * i.wall - 1e-9
        assert HEAT_SET[size]["length"] == i.length



def test_fuse_block_body_counted_once():
    block = FuseBlock(ways=2, ratings=[10])
    assert len(block.components) == 3  # body + two fuses


def test_fuses_import_first():
    import subprocess
    import sys

    r = subprocess.run(
        [sys.executable, "-c", "from cadbuildr.electronics.fuses import FuseBlock; FuseBlock(2)"],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr[-500:]
