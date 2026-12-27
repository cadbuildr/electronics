"""Bought robot parts (Open Duck Mini v2 purchase list): geometry against
the cited datasheets / drawings, the anchors a design mates to, and the
purchase data ``cadbuildr-bom`` turns into an orderable BOM line."""

from __future__ import annotations

import numpy as np
import pytest
from cadbuildr.foundation.compute_functions import tf_in_component
from cadbuildr.foundation.interference import estimate_part_extents
from cadbuildr.foundation.math_utils import quaternion_rotate_vector

from cadbuildr.electronics import (
    AcrylicDisc,
    AudioAmplifier,
    BMSBoard,
    BNO055Breakout,
    BusServoAdapter,
    DCBarrelPlug,
    DCBarrelSocket,
    ElectronicsError,
    I2SMicrophone,
    LEDReflector,
    MicroSDCard,
    MicroSwitch,
    FrameSlideSwitch,
    PanelSlideSwitch,
    PowerConnector,
    PowerLED,
    Purchase,
    Speaker,
    UBEC,
    USBCable,
    USBCCharger,
    USBPlug,
    bom_of,
)
from cadbuildr.electronics.batteries import (
    CylindricalCell,
    WiredCellHolder,
    pocket_envelope,
)
from cadbuildr.vendors.raspberrypi import RaspberryPiZero2W
from cadbuildr.electronics.enclosures import HeatSetInsert

INCH = 25.4


def size(part):
    c = np.array([c for b in estimate_part_extents(part).boxes for c in b.corners()])
    return tuple(round(float(v), 2) for v in c.max(axis=0) - c.min(axis=0))


def names(obj):
    """Anchor names of a part, or exposed interface names of an assembly."""
    if hasattr(obj, "anchors"):
        out = {a.name.value for a in obj.anchors}
    else:
        out = set()
    for node in getattr(obj, "interfaces", []) or []:
        out.add(node.anchor.name.value)
    return out


def pose(obj, node):
    t, q = tf_in_component(node.anchor.frame, obj)
    n = quaternion_rotate_vector(q, [0.0, 0.0, 1.0])
    return np.array(t, dtype=float), np.array(n, dtype=float)


def group(obj, g):
    return [n for n in obj.interfaces if n.group is not None and n.group.value == g]


# --------------------------------------------------------------------------- #
# Switches
# --------------------------------------------------------------------------- #


def test_ss10_body_holes_and_actuator_match_the_omron_drawing():
    sw = MicroSwitch("SS-10")
    lo_hi = size(sw)
    assert lo_hi[0] == pytest.approx(19.8) and lo_hi[1] == pytest.approx(6.4)
    mounts = sorted(pose(sw, n)[0][0] for n in group(sw, "mount"))
    assert mounts[1] - mounts[0] == pytest.approx(9.5)  # hole pitch
    assert mounts[0] == pytest.approx(-19.8 / 2 + 5.1)  # 5.1 from the COM end
    # operating position 8.4 above the hole axis (2.9 below the 10.2 top)
    assert sw.operating_height == pytest.approx(10.2 - 2.9 + 8.4)
    assert sw.free_height - sw.operating_height == pytest.approx(0.6)  # pretravel
    assert {"actuator", "operate", "term_com", "term_no", "term_nc"} <= names(sw)


def test_d2f_matches_the_omron_drawing():
    sw = MicroSwitch("D2F-01")
    assert size(sw)[:2] == pytest.approx((12.8, 5.8))
    mounts = sorted(pose(sw, n)[0][0] for n in group(sw, "mount"))
    assert mounts[1] - mounts[0] == pytest.approx(6.5)
    assert mounts[0] == pytest.approx(-12.8 / 2 + 3.15)
    assert sw.operating_height == pytest.approx(1.5 + 5.5)
    assert sw.travel == pytest.approx(0.5)
    assert sw.__bom__()["part_number"] == "D2F-01"
    with pytest.raises(ElectronicsError):
        MicroSwitch("D2F-01", actuator="hinge-lever")


def test_hinge_lever_free_position_and_bom_suffix():
    sw = MicroSwitch("SS-10", actuator="hinge-lever")
    assert sw.free_height == pytest.approx(13.6)
    assert size(sw)[2] == pytest.approx(13.6 + 6.4)  # lever top to terminal tips
    assert sw.__bom__()["part_number"] == "SS-10GL"


def test_bad_switch_inputs_raise():
    with pytest.raises(ElectronicsError):
        MicroSwitch("SS-99")
    with pytest.raises(ElectronicsError):
        MicroSwitch("SS-10", actuator="roller")


def test_panel_slide_switch_envelope_and_cutout():
    sw = PanelSlideSwitch()
    assert size(sw) == pytest.approx((23.4, 7.4, 17.0))
    assert sw.cutout[0] > 5.4 + sw.travel and sw.cutout[1] > 3.8
    assert {"seat", "knob", "ear_1", "ear_2", "terminals"} <= names(sw)


def test_frame_slide_switch_envelope():
    sw = FrameSlideSwitch(on=True)
    assert size(sw) == pytest.approx((9.0, 3.6, 2.0 + 3.5 + 3.0))
    assert {"front", "knob", "terminals"} <= names(sw)
    assert sw.__bom__()["part_number"] == "SS-12D1305-G 2"
    with pytest.raises(ElectronicsError):
        FrameSlideSwitch("SS-99")


# --------------------------------------------------------------------------- #
# Plugs, cables, media
# --------------------------------------------------------------------------- #


def test_dc_plug_and_socket_mate_on_the_5p5_barrel():
    plug, sock = DCBarrelPlug(), DCBarrelSocket()
    assert size(plug)[0] == pytest.approx(10.6)
    assert size(plug)[2] == pytest.approx(9.5 + 30.0 + 4.0)
    assert "mate" in names(plug) and "port" in names(sock)
    assert DCBarrelPlug(barrel_length=14.0).barrel_length == 14.0


@pytest.mark.parametrize(
    "kind,shell", [("usb-c", (8.25, 2.4)), ("usb-micro-b", (6.9, 1.8))]
)
def test_usb_plug_shell_and_envelope(kind, shell):
    p = USBPlug(kind)
    assert p.kind == kind
    assert {"mate", "cable"} <= names(p)
    w, h, _ = p.envelope
    assert w > shell[0] and h > shell[1]


def test_usb_cable_lengths_and_ends():
    short, long_ = USBCable(), USBCable("USB-C to micro-B 50 cm")
    assert short.length == pytest.approx(152.0) and long_.length == 500.0
    assert size(short)[0] == pytest.approx(6.6 + 25.0 + 152.0 + 20.0 + 6.0)
    assert {"end_a", "end_b"} <= names(short)
    assert short.__bom__()["extra"]["length_mm"] == 152.0


def test_microsd_card_is_11_by_15_by_1():
    assert size(MicroSDCard()) == pytest.approx((11.0, 15.0, 1.0))


# --------------------------------------------------------------------------- #
# Power
# --------------------------------------------------------------------------- #


def test_ubec_case_and_lead_ports():
    u = UBEC()
    assert u.size == (45.0, 22.0, 7.5)
    assert {"input", "output", "bottom", "top"} <= names(u)


def test_usb_c_charger_board_and_ports():
    c = USBCCharger()
    assert (c.width, c.height) == (38.2, 18.1)
    pos, n = pose(c, c.ports["port_J1"])
    assert pos[0] < -38.2 / 2 + 1.0 and n[0] == pytest.approx(-1.0, abs=1e-6)
    assert "bat" in names(c)


def test_2s_bms_rows():
    b = BMSBoard("2S 20A (Open Duck)")
    assert b.size == (40.6, 15.9, 3.6)
    assert BMSBoard("HX-2S-JH20").size == (46.7, 23.0, 3.15)


def test_p30b_cell_envelope_and_pocket():
    cell = CylindricalCell("Molicel INR18650-P30B")
    assert (cell.d, cell.l) == (18.6, 65.2)
    assert pocket_envelope("18650")[0] >= 18.6  # holders now take a P30B


def test_wired_holder_outline_and_mounts():
    h = WiredCellHolder()
    assert h.size == (76.0, 41.0, 20.0)
    assert h.voltage == pytest.approx(7.2)
    assert len(group(h, "mount")) == 2
    assert {"leads", "cell_1", "cell_2", "bottom"} <= names(h)


# --------------------------------------------------------------------------- #
# Boards
# --------------------------------------------------------------------------- #


def mount_xy(pcb):
    return sorted(
        (round(float(pose(pcb, n)[0][0]), 2), round(float(pose(pcb, n)[0][1]), 2))
        for n in group(pcb, "mount")
    )


@pytest.mark.parametrize(
    "model,board,holes",
    [
        ("Adafruit 2472", (1.05, 0.80), (0.85, 0.60)),
        ("Adafruit 4646", (1.00, 0.80), (0.80, 0.60)),
    ],
)
def test_bno055_outline_and_hole_pattern(model, board, holes):
    b = BNO055Breakout(model)
    assert (b.width, b.height) == pytest.approx(tuple(v * INCH for v in board))
    xy = mount_xy(b)
    assert len(xy) == 4
    assert xy[-1][0] - xy[0][0] == pytest.approx(holes[0] * INCH, abs=0.02)
    assert xy[-1][1] - xy[0][1] == pytest.approx(holes[1] * INCH, abs=0.02)
    assert "imu" in names(b)
    assert ("port_J-QT1" in b.ports) == (model == "Adafruit 4646")


def test_bus_servo_adapter_outline_holes_and_ports():
    a = BusServoAdapter()
    assert (a.width, a.height) == (42.0, 33.0)
    xy = mount_xy(a)
    assert (xy[-1][0] - xy[0][0], xy[-1][1] - xy[0][1]) == pytest.approx((37.0, 28.0))
    assert {
        "port_J-USB",
        "port_J-DC",
        "port_J-PWR",
        "port_J-SERVO1",
        "port_J-SERVO2",
    } <= set(a.ports)


@pytest.mark.parametrize(
    "model,board,hole_dx",
    [("MAX98357A", (17.78, 19.05), 12.7), ("PAM8302", (24.13, 15.24), 0.0)],
)
def test_amplifier_boards(model, board, hole_dx):
    a = AudioAmplifier(model)
    assert (a.width, a.height) == board
    xy = mount_xy(a)
    assert len(xy) == 2 and xy[1][0] - xy[0][0] == pytest.approx(hole_dx)
    assert "port_J2" in a.ports  # speaker terminal block


def test_microphone_holes_and_sound_port_faces_down():
    m = I2SMicrophone()
    xy = mount_xy(m)
    assert xy[1][0] - xy[0][0] == pytest.approx(13.97 - 2.54)
    node = next(n for n in m.interfaces if n.anchor.name.value == "sound")
    pos, n = pose(m, node)
    assert n[2] == pytest.approx(-1.0) and pos[0] == pytest.approx(
        8.26 - 16.51 / 2, abs=0.01
    )


# --------------------------------------------------------------------------- #
# Lighting, audio
# --------------------------------------------------------------------------- #


def test_speaker_lighting_envelopes():
    assert size(Speaker()) == pytest.approx((40.0, 40.0, 20.0))
    assert size(AcrylicDisc()) == pytest.approx((30.0, 30.0, 2.0))
    assert size(PowerLED())[0] == pytest.approx(15.0)  # across the leads
    r = LEDReflector()
    assert size(r)[2] == pytest.approx(r.depth)


# --------------------------------------------------------------------------- #
# Purchase data (the BOM contract, without importing cadbuildr-bom)
# --------------------------------------------------------------------------- #

PRICED = [
    MicroSwitch,
    DCBarrelPlug,
    DCBarrelSocket,
    MicroSDCard,
    Speaker,
    AudioAmplifier,
    I2SMicrophone,
    BNO055Breakout,
    BusServoAdapter,
    WiredCellHolder,
    lambda: CylindricalCell("Molicel INR18650-P30B"),
    lambda: PowerConnector("XT30"),
    RaspberryPiZero2W,
    lambda: HeatSetInsert("M3"),
]
UNPRICED = [
    PanelSlideSwitch,
    FrameSlideSwitch,
    USBCable,
    UBEC,
    USBCCharger,
    PowerLED,
    AcrylicDisc,
    LEDReflector,
    lambda: BMSBoard("2S 20A (Open Duck)"),
]


@pytest.mark.parametrize("make", PRICED)
def test_priced_parts_carry_a_us_price_and_a_link(make):
    info = make().__bom__()
    assert info["procurement"] == "buy" and info["part_number"]
    assert info["mass_kg"] > 0
    v = info["vendors"][0]
    assert (
        v["url"].startswith("https://")
        and v["unit_cost"] > 0
        and v["currency"] == "USD"
    )


@pytest.mark.parametrize("make", UNPRICED)
def test_unpriced_parts_still_name_where_to_buy(make):
    info = make().__bom__()
    assert info["part_number"] and info["vendors"][0]["url"].startswith("https://")
    assert "unit_cost" not in info["vendors"][0]


def test_bom_of_divides_a_pack_price():
    p = Purchase(
        "X", "x", "m", "v", "https://x", unit_cost=10.0, mass_g=1.0, pack_size=100
    )
    out = bom_of(p, explode=False)
    assert out["unit_cost"] == pytest.approx(0.1) and out["explode"] is False
    assert out["vendors"][0]["pack_size"] == 100


def test_build_bom_reads_the_purchase_data():
    bom = pytest.importorskip("cadbuildr.bom")
    rows = bom.build_bom(BNO055Breakout()).rows
    assert len(rows) == 1  # explode=False: one purchased line, not its parts
    assert rows[0].part_number == "4646" and rows[0].unit_cost == pytest.approx(29.95)


def _kinds(obj):
    nodes = list(getattr(obj, "interfaces", []) or []) + list(
        getattr(obj, "ports", {}).values()
    )
    return {
        n.anchor.name.value: getattr(n._interface_spec, "kind", None) for n in nodes
    }


def test_cable_facing_port_kinds():
    """Kind strings the routed-cable plugs mate with (cables session)."""
    a = _kinds(BusServoAdapter())
    assert a["port_J-SERVO1"] == a["port_J-SERVO2"] == "feetech-3p"
    assert _kinds(PowerConnector("XT30"))["port"] == "xt30"


def test_holder_cells_clear_the_divider_and_screw_heads():
    h = WiredCellHolder(with_cells=False)
    cells = sorted(
        float(a.frame.position[1])
        for a in h.anchors
        if a.name.value.startswith("cell_")
    )
    rib = 0.6
    assert (
        cells[0] + 18.6 / 2 <= -rib / 2 + 1e-6 or cells[1] - 18.6 / 2 >= rib / 2 - 1e-6
    )
    assert cells[1] - 18.6 / 2 >= rib / 2 and cells[0] + 18.6 / 2 <= -rib / 2
