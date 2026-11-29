"""Pololu wave 2: outlines, holes, header rows and ports against the Pololu
dimension drawings / drill files; gearmotor, bracket, hub and wheel
geometry; joint-built assemblies; named errors; every configuration
evaluates."""

from __future__ import annotations


import numpy as np
import pytest
from cadbuildr.foundation.compute_functions import tf_in_component
from cadbuildr.foundation.interference import estimate_part_extents
from cadbuildr.foundation.library import get_manifest
from cadbuildr.foundation.library.evaluate import evaluate
from cadbuildr.foundation.math_utils import quaternion_rotate_vector

from cadbuildr.electronics import (
    BoardInEnclosure,
    ElectronicsError,
    Gearmotor25D,
    Gearmotor37D,
    MetalGearmotorBracket,
    MetalGearmotorWheel,
    MicroGearmotorWithEncoder,
    MiniPlasticGearmotor,
    PololuWheel,
    RomiChassis,
    ScooterWheelAdapter,
    ThreePiPlusEnvelope,
    UniversalMountingHub,
    boards,
)

INCH = 25.4


def extents(part):
    corners = np.array(
        [c for box in estimate_part_extents(part).boxes for c in box.corners()]
    )
    return corners.min(axis=0), corners.max(axis=0)


def size(part):
    lo, hi = extents(part)
    return tuple(float(v) for v in (hi - lo))


def at(obj, anchor, root):
    """(position, +Z) of ``obj``'s anchor in ``root``'s frame."""
    t, q = tf_in_component(obj.anchor(anchor).frame, root)
    return np.array(t, dtype=float), np.array(quaternion_rotate_vector(q, [0, 0, 1]))


def port(pcb, name):
    node = pcb.ports[name]
    t, q = tf_in_component(node.anchor.frame, pcb)
    return np.array(t, dtype=float), np.array(quaternion_rotate_vector(q, [0, 0, 1]))


def holes(pcb):
    """Mounting-hole centres in drill-file inches (origin lower-left)."""
    out = []
    for node in pcb.interfaces:
        if node.group is not None and node.group.value == "mount":
            t, _ = tf_in_component(node.anchor.frame, pcb)
            out.append((round(float(t[0]) / INCH + pcb.width / INCH / 2.0, 3),
                        round(float(t[1]) / INCH + pcb.height / INCH / 2.0, 3)))
    return sorted(out)


def pin_xy(pcb, ref):
    """(x, y) of a placement in drill-file inches."""
    p = next(p for p in pcb.placements if p.ref == ref)
    return (round(p.x / INCH + pcb.width / INCH / 2.0, 4),
            round(p.y / INCH + pcb.height / INCH / 2.0, 4))


# --------------------------------------------------------------------------- #
# Motor drivers and controllers
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "chip,w,h,pins",
    [("DRV8874", 0.6, 0.7, 7), ("DRV8876", 0.6, 0.7, 7), ("DRV8876 QFN", 0.6, 0.7, 7),
     ("MAX14870", 0.6, 0.5, 5)],
)
def test_single_motor_drivers_match_the_drill_files(chip, w, h, pins):
    b = boards.SingleMotorDriver(chip)
    assert (b.width, b.height) == pytest.approx((w * INCH, h * INCH))
    # md41a / md30a: rows at x = 0.05" and 0.55", first pin at y = 0.05"
    assert pin_xy(b, "J1") == pytest.approx((0.05, 0.05 + (pins - 1) * 0.05))
    assert pin_xy(b, "J2") == pytest.approx((0.55, 0.05 + (pins - 1) * 0.05))
    hdr = {p.ref: p for p in b.placements}
    assert hdr["J1"].component.positions == pins and hdr["J1"].side == "bottom"
    assert b.thickness == 1.0 and holes(b) == [] and b.check() == []


def test_tb67h420ftg_carrier_holes_rows_and_terminals():
    b = boards.TB67H420FTGCarrier()
    assert (b.width, b.height) == pytest.approx((25.4, 30.48))
    assert holes(b) == [(0.9, 0.1), (0.9, 1.1)]
    assert pin_xy(b, "J1") == pytest.approx((0.05, 0.6))  # 1 x 12 from y = 0.05"
    assert pin_xy(b, "J2") == pytest.approx((0.95, 0.65))  # 1 x 7 from y = 0.35"
    assert b.ports == {}
    t = boards.TB67H420FTGCarrier(terminal_blocks=True)
    pos, n = port(t, "port_J-MOT")
    assert n == pytest.approx([1, 0, 0], abs=1e-6)  # wires from the right edge
    assert t.ports["port_J-MOT"].spec.kind == "screw-terminal"


@pytest.mark.parametrize("model", ["T825", "T500", "36v4"])
def test_tic_outline_holes_and_usb(model):
    b = boards.TicStepperController(model)
    assert (b.width, b.height) == pytest.approx((38.1, 26.67))
    assert holes(b) == [(0.2, 0.1), (1.4, 0.95)]
    pos, n = port(b, "port_J-USB")
    assert n == pytest.approx([0, 1, 0], abs=1e-6)
    assert pos[0] == pytest.approx(7.62 - 38.1 / 2.0)  # 3.6 + 8.0 / 2 from the left
    assert pos[1] == pytest.approx(26.67 / 2.0 + 1.4)  # 28.1 overall
    assert b.ports["port_J-USB"].spec.kind == "usb-micro-b"
    assert [n.spec.size for n in b.interfaces if n.group and n.group.value == "mount"] == [
        "M2", "M2"]


@pytest.mark.parametrize(
    "model,w,mounts",
    [("21v3", 1.0, [(0.1, 0.1), (0.9, 0.1), (0.9, 1.1)]),
     ("18v19", 1.4, [(0.1, 0.1), (0.6, 1.1), (1.3, 0.1), (1.3, 1.1)]),
     ("24v13", 1.4, [(0.1, 0.1), (0.6, 1.1), (1.3, 0.1), (1.3, 1.1)]),
     ("24v21", 1.7, [(0.1, 0.1), (0.6, 1.1), (1.6, 0.1), (1.6, 1.1)])],
)
def test_jrk_g2_outlines_holes_usb(model, w, mounts):
    b = boards.JrkG2(model)
    assert (b.width, b.height) == pytest.approx((w * INCH, 1.2 * INCH))
    assert holes(b) == mounts
    pos, _ = port(b, "port_J-USB")
    assert pos[0] == pytest.approx((0.3 - w / 2.0) * INCH)
    assert pos[1] == pytest.approx(0.6 * INCH + 1.4)  # 31.9 mm overall
    assert b.check() == []


def test_jrk_terminal_block_pitch():
    b = boards.JrkG2("18v19", terminal_blocks=True)
    term = next(p.component for p in b.placements if p.ref == "J-PWR")
    assert (term.positions, term.pitch) == (4, 5.0)
    _, n = port(b, "port_J-PWR")
    assert n == pytest.approx([1, 0, 0], abs=1e-6)


# --------------------------------------------------------------------------- #
# Sensors
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "model,w,h,pitch,mounts",
    [("QTR-8A", 74.93, 12.7, 9.525, [(0.1, 0.1), (2.1, 0.1), (2.3, 0.1), (2.85, 0.1)]),
     ("QTR-MD-08RC", 61.0, 20.0, 8.0, None)],
)
def test_qtr_arrays(model, w, h, pitch, mounts):
    b = boards.QTRSensorArray(model)
    assert (b.width, b.height) == pytest.approx((w, h))
    xs = sorted(port(b, f"port_U{i}")[0][0] for i in range(1, 9))
    assert np.diff(xs) == pytest.approx([pitch] * 7)
    assert sum(xs) == pytest.approx(0.0, abs=1e-6)  # centred row
    _, n = port(b, "port_U1")
    assert n == pytest.approx([0, 0, 1], abs=1e-6)
    if mounts:
        assert holes(b) == mounts
    else:  # 2.18 mm holes 2.5 mm from the top corners
        got = [(x * INCH, y * INCH) for x, y in holes(b)]
        assert np.array(got) == pytest.approx(np.array([(2.5, 17.5), (58.5, 17.5)]), abs=0.02)
        # header from B = 17.80 mm, 1.27 mm up, 11 pins
        j1 = next(p for p in b.placements if p.ref == "J1")
        assert j1.x == pytest.approx(0.0, abs=1e-3) and j1.y == pytest.approx(1.27 - 10.0)
        assert j1.component.positions == 11
    assert b.check() == []


@pytest.mark.parametrize("sensor", ["VL53L0X", "VL53L1X"])
def test_tof_carriers(sensor):
    b = boards.ToFSensorCarrier(sensor)
    assert (b.width, b.height) == pytest.approx((12.7, 17.78))
    assert holes(b) == [(0.4, 0.1), (0.4, 0.6)]
    assert b.ports["port_U1"].spec.kind == "optical"
    _, n = port(b, "port_U1")
    assert n == pytest.approx([0, 0, 1], abs=1e-6)


@pytest.mark.parametrize(
    "model,w,h,mounts",
    [("LSM6DS33", 0.4, 0.9, [(0.3, 0.1)]), ("MinIMU-9 v5", 0.8, 0.5, [(0.7, 0.4)]),
     ("AltIMU-10 v5", 1.0, 0.5, [(0.7, 0.4), (0.9, 0.1)])],
)
def test_imu_carriers(model, w, h, mounts):
    b = boards.IMUCarrier(model)
    assert (b.width, b.height) == pytest.approx((w * INCH, h * INCH))
    assert holes(b) == mounts
    assert b.check() == []


def test_encoder_boards():
    def bounds(enc):
        """x span, bottom and arc apex (sagitta = bulge * chord / 2) of the
        shaft-centred outline."""
        verts = enc.spec["outline"]
        xs = [v[0] for v in verts]
        arc = next(v for v in verts if len(v) > 2)
        return max(xs) - min(xs), min(v[1] for v in verts), arc[1] + arc[2] * arc[0]

    pins = boards.MicroGearmotorEncoder("pins")
    span, bottom, apex = bounds(pins)
    assert span == pytest.approx(11.6)
    assert bottom == pytest.approx(-5.9)  # shaft 5.9 mm above the bottom edge
    assert apex - bottom == pytest.approx(10.6, abs=0.01)
    assert pins.ports == {}
    jst = boards.MicroGearmotorEncoder("jst")
    span, bottom, apex = bounds(jst)
    assert apex - bottom == pytest.approx(12.8)  # semicircular top on the shaft
    assert jst.ports["port_J1"].spec.kind == "jst-sh-6"
    assert size(boards.EncoderMagnetDisc()) == pytest.approx((7.7, 7.7, 2.0))


def test_micro_gearmotor_with_encoder_assembly():
    g = MicroGearmotorWithEncoder("100:1", "jst")
    assert g.check() == []
    disc, _ = at(g.disc, "bore", g)
    back, _ = at(g.motor, "back_shaft_end", g)
    assert disc == pytest.approx(back)
    face, n = at(g.encoder, "motor_face", g)
    rear, _ = at(g.motor, "rear", g)
    assert face == pytest.approx(rear) and n == pytest.approx([0, 1, 0], abs=1e-6)


# --------------------------------------------------------------------------- #
# Power
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "model,w,h,mounts,height",
    [("S9V11F5", 0.3, 0.45, [], None),
     ("D24V10F5", 0.5, 0.7, [], None),
     ("D36V28F5", 0.7, 0.8, [(0.085, 0.085), (0.615, 0.715)], 0.345),
     ("U3V40F5", 0.6, 0.6, [], 0.22)],
)
def test_wave2_regulators(model, w, h, mounts, height):
    r = boards.VoltageRegulator(model)
    assert (r.width, r.height) == pytest.approx((w * INCH, h * INCH))
    assert holes(r) == mounts
    if height:
        lo, hi = extents(next(p.component for p in r.placements if p.ref == "L1"))
        assert r.thickness + hi[2] == pytest.approx(height * INCH, abs=0.05)
    assert r.check() == []


@pytest.mark.parametrize("model,w,h", [("Mini LV", 0.6, 0.7), ("Big HP", 0.8, 1.0)])
def test_power_switches(model, w, h):
    s = boards.PowerSwitch(model)
    assert (s.width, s.height) == pytest.approx((w * INCH, h * INCH))
    pos, n = port(s, "port_SW1")
    assert n == pytest.approx([0, 0, 1], abs=1e-6)
    assert pos[2] == pytest.approx(s.thickness + 1.9)  # button 1.9 mm proud
    assert s.check() == []


def test_big_power_switch_terminal_block():
    s = boards.PowerSwitch("Big MP", terminal_blocks=True)
    term = next(p for p in s.placements if p.ref == "J-PWR")
    assert term.y == pytest.approx((0.91 - 0.5) * INCH)
    assert (term.component.positions, term.component.pitch) == (4, 5.0)
    _, n = port(s, "port_J-PWR")
    assert n == pytest.approx([0, 1, 0], abs=1e-6)


# --------------------------------------------------------------------------- #
# Gearmotors, brackets, hubs, wheels
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "ratio,encoder,length",
    [("20.4:1", False, 50), ("4.4:1", True, 63), ("99:1", True, 69), ("499:1", False, 58)],
)
def test_25d_length_matches_the_product_name(ratio, encoder, length):
    m = Gearmotor25D(ratio, encoder)
    assert m.length == pytest.approx(length, abs=0.6)  # "25Dx<L>L"
    lo, hi = extents(m)
    assert (hi[0] - lo[0], hi[2] - lo[2]) == pytest.approx((25.0, 25.0))
    assert hi[1] == pytest.approx(12.5)  # shaft past the gearbox face
    tip, _ = at(m, "shaft_end", m)
    assert tip == pytest.approx([0, 12.5, 0])
    assert m.interface("shaft").spec.d == 4.0
    mounts = sorted(round(at(m, f"mount_{i}", m)[0][2], 3) for i in (1, 2))
    assert mounts == [-8.5, 8.5]


@pytest.mark.parametrize(
    "ratio,encoder,length", [("19:1", True, 68), ("100:1", True, 73), ("6.3:1", False, 50.7)]
)
def test_37d_length_offset_shaft_and_holes(ratio, encoder, length):
    m = Gearmotor37D(ratio, encoder)
    assert m.length == pytest.approx(length, abs=0.6)
    tip, _ = at(m, "shaft_end", m)
    assert tip == pytest.approx([0, 22.0, 7.0])
    radii = [np.hypot(*at(m, f"mount_{i}", m)[0][[0, 2]]) for i in range(1, 7)]
    assert radii == pytest.approx([15.5] * 6)  # 31 mm circle
    assert m.interface("shaft_end").spec.d == 6.0


@pytest.mark.parametrize(
    "size_,dims,axis,holes_n", [("25D", (25.0, 52.0, 27.0), 14.5, 7),
                                ("37D", (37.6, 49.2, 39.6), 20.8, 14)]
)
def test_brackets_match_the_drawings(size_, dims, axis, holes_n):
    b = MetalGearmotorBracket(size_)
    assert size(b) == pytest.approx(dims)
    m, n = at(b, "motor", b)
    assert m == pytest.approx([0, -2.0, axis]) and n == pytest.approx([0, 1, 0])
    assert len([i for i in b.interfaces if i.group and i.group.value == "mount"]) == holes_n


@pytest.mark.parametrize("shaft,dims", [(4, (19.0, 19.0, 5.0)), (5, (19.0, 19.0, 5.0)),
                                        (6, (25.4, 25.4, 9.2))])
def test_universal_hubs(shaft, dims):
    h = UniversalMountingHub(shaft)
    assert size(h) == pytest.approx(dims)
    assert h.interface("bore").spec.d == shaft
    assert len([i for i in h.interfaces if i.group and i.group.value == "mount"]) == (
        6 if shaft == 6 else 4)


def test_scooter_adapter_and_mini_gearmotor():
    a = ScooterWheelAdapter(6)
    assert size(a) == pytest.approx((22.0, 22.0, 12.0))
    m = MiniPlasticGearmotor()
    lo, hi = extents(m)
    assert (hi[0] - lo[0], hi[2] - lo[2]) == pytest.approx((20.0, 36.5))
    assert hi[1] == pytest.approx(9.7)


def test_wheel_hub_holes():
    assert PololuWheel.HUB_HOLES["70x8"] == (2, 12.7)
    assert PololuWheel.HUB_HOLES["90x10"] == (6, 19.1)
    w = PololuWheel("80x10")
    _, n = at(w, "hub_mount", w)
    assert n == pytest.approx([0, 0, -1])


@pytest.mark.parametrize("motor,ratio,wheel,axis", [("25D", "20.4:1", "70x8", 14.5),
                                                    ("37D", "30:1", "90x10", 27.8)])
def test_metal_gearmotor_wheel_assembly(motor, ratio, wheel, axis):
    g = MetalGearmotorWheel(motor, ratio, wheel, encoder=True)
    assert g.check() == []
    tip, _ = at(g.motor, "shaft_end", g)
    bore, _ = at(g.hub, "bore", g)
    mount, _ = at(g.wheel, "hub_mount", g)
    assert tip == pytest.approx(bore) and bore == pytest.approx(mount)
    assert tip[2] == pytest.approx(axis)
    outer, n = at(g.wheel, "outer", g)
    assert outer[1] == pytest.approx(tip[1] + g.wheel.width)  # wheel outboard of the hub
    assert n == pytest.approx([0, 1, 0], abs=1e-6)
    rear, _ = at(g.motor, "rear", g)
    assert tip[1] - rear[1] == pytest.approx(g.motor.SHAFT_L + g.motor.length)
    face, _ = at(g.motor, "front", g)
    assert face[1] == pytest.approx(-2.0)  # gearbox face on the 2 mm plate


def test_romi_chassis_assembly():
    r = RomiChassis(batteries=True)
    assert r.check() == []
    outers = [at(r.wheels[s], "bore", r)[0] for s in ("left", "right")]
    assert outers[1][0] - outers[0][0] == pytest.approx(149.0)  # across the wheels
    assert outers[0][2] == pytest.approx(35.0)  # 70 mm wheel on the ground
    assert r.wheels["left"].diameter == 70.0
    ball, _ = at(r.ball, "centre", r)
    assert ball[2] == pytest.approx(12.7)  # 1" ball on the ground
    assert len(r.cells) == 6
    lo, hi = extents(r.base)
    assert hi[0] - lo[0] == pytest.approx(163.0)


def test_3pi_plus_envelope():
    assert size(ThreePiPlusEnvelope()) == pytest.approx((96.0, 97.0, 36.1))


# --------------------------------------------------------------------------- #
# Errors, enclosure, manifest
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "bad",
    [
        lambda: boards.SingleMotorDriver("L298"),
        lambda: boards.TicStepperController("T999"),
        lambda: boards.JrkG2("12v12"),
        lambda: boards.QTRSensorArray("QTR-3A"),
        lambda: boards.ToFSensorCarrier("VL6180X"),
        lambda: boards.IMUCarrier("MPU6050"),
        lambda: boards.MicroGearmotorEncoder("usb"),
        lambda: boards.PowerSwitch("Huge"),
        lambda: boards.PowerSwitch("Mini LV", terminal_blocks=True),
        lambda: boards.VoltageRegulator("D99V99F5"),
        lambda: Gearmotor25D("3:1"),
        lambda: Gearmotor37D("20.4:1"),
        lambda: MetalGearmotorBracket("12D"),
        lambda: UniversalMountingHub(8),
        lambda: UniversalMountingHub(4, "M4"),
        lambda: ScooterWheelAdapter(5),
        lambda: MetalGearmotorWheel("25D", "20.4:1", "90x10"),
        lambda: MetalGearmotorWheel("50D"),
    ],
)
def test_named_errors(bad):
    with pytest.raises(ElectronicsError):
        bad()


@pytest.mark.parametrize("board", ["TicStepperController", "JrkG2"])
def test_controllers_in_the_generated_enclosure(board):
    box = BoardInEnclosure(board=board, screws=False)
    assert box.tray.cutouts  # the USB Micro-B on the top edge
    assert box.check() == []


WAVE2 = [
    "SingleMotorDriver", "TB67H420FTGCarrier", "TicStepperController", "JrkG2",
    "QTRSensorArray", "ToFSensorCarrier", "IMUCarrier", "MicroGearmotorEncoder",
    "EncoderMagnetDisc", "PowerSwitch", "VoltageRegulator", "Gearmotor25D", "Gearmotor37D",
    "MetalGearmotorBracket", "UniversalMountingHub", "ScooterWheelAdapter",
    "MiniPlasticGearmotor", "MetalGearmotorWheel", "MicroGearmotorWithEncoder",
    "RomiChassis", "RomiBasePlate", "CasterBall", "AACell", "ThreePiPlusEnvelope",
]


def test_every_wave2_configuration_evaluates():
    m = get_manifest("cadbuildr.electronics")
    assert not m.get("errors"), m.get("errors")
    items = {i["cls"]: i for i in m["items"]}
    failures = []
    for cls in WAVE2:
        item = items[cls]
        for cfg in item["configurations"] or [{"name": "default", "values": {}}]:
            result = evaluate({"item": item["id"], "inputs": cfg["values"]})
            if not result["ok"]:
                failures.append((cls, cfg["name"], result))
    assert not failures, failures
