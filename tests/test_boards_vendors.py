"""Nov-27 boards and vendor catalogue: geometry against the published
drawings (outline, holes, connector positions / heights, active areas),
every configuration evaluates, bad inputs raise named errors, and the
layout checks fire."""

from __future__ import annotations

import math

import numpy as np
import pytest
from cadbuildr.foundation.compute_functions import tf_in_component
from cadbuildr.foundation.dag_utils import show_dag
from cadbuildr.foundation.interference import estimate_part_extents
from cadbuildr.foundation.library import get_manifest
from cadbuildr.foundation.library.evaluate import evaluate
from cadbuildr.foundation.math_utils import quaternion_rotate_vector

from cadbuildr.electronics import (
    PCB,
    BallCaster,
    BarrelJack,
    ElectronicsError,
    FemaleHeader,
    FootprintError,
    GearmotorWheel,
    JSTConnector,
    MicroMetalGearmotor,
    PinHeader,
    PlacementError,
    PololuWheel,
    Resistor,
    USBTypeA,
    USBTypeC,
    boards,
    rounded_rect,
)
from cadbuildr.electronics.components import BoardToBoardConnector, FPCConnector, RFModule
from cadbuildr.electronics.components.jst import SERIES
from cadbuildr.electronics.drive import CASTERS, WHEELS
from cadbuildr.electronics.outline import QUARTER

from maker_boards import needs_maker

INCH = 25.4


def extents(part):
    """(min xyz, max xyz) of a part from foundation's per-op extent boxes."""
    corners = np.array(
        [c for box in estimate_part_extents(part).boxes for c in box.corners()]
    )
    return corners.min(axis=0), corners.max(axis=0)


def size(part):
    lo, hi = extents(part)
    return tuple(float(v) for v in (hi - lo))


def port(pcb, name):
    """(position, outward normal) of a board port in the board frame."""
    node = pcb.ports[name]
    t, q = tf_in_component(node.anchor.frame, pcb)
    n = quaternion_rotate_vector(q, [0.0, 0.0, 1.0])
    return np.array(t, dtype=float), np.array(n, dtype=float)


def holes(pcb):
    """Mounting-hole centres (x, y) in the board frame, sorted."""
    out = []
    for node in pcb.interfaces:
        if node.group is not None and node.group.value == "mount":
            t, _ = tf_in_component(node.anchor.frame, pcb)
            out.append((round(float(t[0]), 3), round(float(t[1]), 3)))
    return sorted(out)


def shape_of(op):
    shape = getattr(op, "shape", None)
    return shape[0] if isinstance(shape, list) and shape else shape


def cut_radii(part):
    """Radii of the circles of every cut extrusion of a part."""
    radii = []
    for op in part.operations:
        if getattr(op, "cut", None) is not None and bool(getattr(op.cut, "value", op.cut)):
            r = getattr(shape_of(op), "radius", None)
            if r is not None:
                radii.append(round(float(getattr(r, "value", r)), 3))
    return radii


# --------------------------------------------------------------------------- #
# Outlines
# --------------------------------------------------------------------------- #


def test_rounded_rect_has_quarter_arcs():
    pts = rounded_rect(85, 56, 3)
    assert len(pts) == 8
    assert sum(1 for p in pts if len(p) == 3 and p[2] == pytest.approx(QUARTER)) == 4
    assert QUARTER == pytest.approx(math.tan(math.pi / 8))
    with pytest.raises(ElectronicsError):
        rounded_rect(10, 10, 6)


def test_rounded_board_is_a_compact_polygon_with_the_right_extents():
    pcb = PCB(85, 56, corner_radius=3)
    ops = pcb.board.operations
    assert type(shape_of(ops[0])).__name__ == "CompactPolygon"
    assert size(pcb.board) == pytest.approx((85.0, 56.0, 1.6), abs=1e-6)


# --------------------------------------------------------------------------- #
# Raspberry Pi family
# --------------------------------------------------------------------------- #


def test_pi5_outline_holes_and_edge_connectors_match_the_drawing():
    pi = boards.RaspberryPi5()
    assert size(pi.board)[:2] == pytest.approx((85.0, 56.0))
    # 58 x 49 mm hole rectangle, 3.5 mm in from the left and bottom edges
    assert holes(pi) == sorted(
        [(x - 42.5, y - 28.0) for x, y in ((3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5))]
    )
    # bottom edge, from the left: USB-C 11.2, micro-HDMI 25.8 / 39.2 mm
    for name, x in (("port_J-PWR", 11.2), ("port_J-HDMI0", 25.8), ("port_J-HDMI1", 39.2)):
        t, n = port(pi, name)
        assert t[0] + 42.5 == pytest.approx(x)
        assert t[1] == pytest.approx(-28.0, abs=1e-6)  # mouth on the edge
        assert n == pytest.approx([0, -1, 0], abs=1e-6)
    # right edge, from the bottom: Ethernet 10.2, USB stacks 29.1 / 47, +3 mm
    for name, y in (("port_J-ETH", 10.2), ("port_J-USB2", 29.1), ("port_J-USB3", 47.0)):
        t, n = port(pi, name)
        assert t[1] + 28.0 == pytest.approx(y)
        assert t[0] == pytest.approx(42.5 + 3.0)
        assert n == pytest.approx([1, 0, 0], abs=1e-6)
    assert pi.ports["port_J-USB2"].spec.height == pytest.approx(15.6)
    assert pi.check() == []


@pytest.mark.parametrize("cls", [boards.RaspberryPiZero, boards.RaspberryPiZero2W])
def test_pi_zero_holes_and_bottom_edge(cls):
    z = cls()
    assert holes(z) == sorted((sx * 29.0, sy * 11.5) for sx in (-1, 1) for sy in (-1, 1))
    xs = sorted(port(z, n)[0][0] + 32.5 for n in ("port_J-HDMI", "port_J-USB", "port_J-PWR"))
    assert xs == pytest.approx([12.4, 41.4, 54.0])
    assert type(shape_of(z.board.operations[0])).__name__ == "CompactPolygon"


@pytest.mark.parametrize("variant", ["Pico", "Pico W"])
@pytest.mark.parametrize("headers", [True, False])
def test_pico_castellations_holes_and_usb(variant, headers):
    p = boards.RaspberryPiPico(variant, headers)
    assert p.thickness == 1.0
    cast = p.board.castellations
    edge = [c for c in cast if abs(abs(c[0]) - 10.5) < 1e-9]
    assert len(edge) == 40
    ys = sorted({round(c[1], 3) for c in edge}, reverse=True)
    assert ys[0] == pytest.approx(24.13) and ys[-1] == pytest.approx(-24.13)
    assert np.diff(ys) == pytest.approx([-2.54] * 19)
    assert len(cast) == (43 if variant == "Pico" else 40)
    assert holes(p) == sorted((sx * 5.7, sy * 23.5) for sx in (-1, 1) for sy in (-1, 1))
    t, n = port(p, "port_J-USB")
    assert t[1] == pytest.approx(25.5 + 1.3)  # 1.3 mm overhang
    assert p.check() == []


def test_cm4_rides_its_df40_stack_on_the_io_board():
    io = boards.CM4IOBoard()
    cm4 = io.module
    assert cm4 is not None and size(cm4.board)[:2] == pytest.approx((55.0, 40.0))
    # the module's seat is 1.5 mm (DF40 mated height) under its board, on
    # the carrier's top face
    from cadbuildr.electronics import seat_anchor

    seat, _ = tf_in_component(seat_anchor(cm4).frame, cm4)
    assert seat[2] == pytest.approx(-1.5)
    place, _ = tf_in_component(io.board.anchor("place_U-CM4").frame, io)
    assert place[2] == pytest.approx(io.thickness)
    assert holes(cm4) == sorted((sx * 24.0, sy * 16.5) for sx in (-1, 1) for sy in (-1, 1))
    # bottom-edge connectors at the drawing's x positions (from the left)
    want = {"port_J-HDMI0": 23.0, "port_J-HDMI1": 48.0, "port_J-ETH": 74.0,
            "port_J-USB": 93.0, "port_J-USBS": 108.0, "port_J-SD": 121.25,
            "port_J-PWR": 153.25}
    for name, x in want.items():
        t, n = port(io, name)
        assert t[0] + 80.0 == pytest.approx(x), name
        assert n == pytest.approx([0, -1, 0], abs=1e-6), name
    assert io.check() == []
    assert boards.CM4IOBoard(with_module=False).module is None


# --------------------------------------------------------------------------- #
# Dev boards
# --------------------------------------------------------------------------- #


def _header_x(pcb, ref):
    return next(p.x for p in pcb.placements if p.ref == ref)


@needs_maker("espressif")
def test_esp32_s3_devkitc1_rows_and_module():
    b = boards.ESP32S3DevKitC1()
    assert (b.width, b.height) == (25.4, 62.74)
    assert _header_x(b, "J3") - _header_x(b, "J1") == pytest.approx(22.86)
    j1 = next(p for p in b.placements if p.ref == "J1")
    assert j1.y - 21 * 2.54 / 2.0 == pytest.approx(-62.74 / 2.0 + 8.0)  # pin 22
    lo, hi = extents(RFModule("ESP32-S3-WROOM-1"))
    assert tuple(hi - lo) == pytest.approx((18.0, 25.5, 3.1))
    assert b.board.mounts == []


@needs_maker("arduino", "pjrc")
def test_nano_esp32_and_teensy_rows():
    n = boards.ArduinoNanoESP32()
    assert (n.width, n.height) == (18.0, 45.0)
    assert _header_x(n, "J2") - _header_x(n, "J1") == pytest.approx(0.6 * INCH)
    t = boards.Teensy41()
    assert (t.width, t.height) == pytest.approx((2.4 * INCH, 0.7 * INCH))
    rows = sorted(p.y for p in t.placements if p.ref in ("J1", "J2"))
    assert rows[1] - rows[0] == pytest.approx(0.6 * INCH)
    assert all(p.component.positions == 24 for p in t.placements if p.ref in ("J1", "J2"))
    bare = boards.Teensy41(headers=False)
    pin_holes = [r for r in cut_radii(bare.board) if r == pytest.approx(0.965 / 2, abs=1e-3)]
    assert len(pin_holes) == 48  # PJRC: 0.965 mm finished holes
    assert {p.ref for p in bare.placements} == {"J-USB", "J-SD", "U1"}


@needs_maker("st")
def test_nucleo64_headers_and_holes_follow_um1724():
    b = boards.Nucleo64()
    assert (b.width, b.height) == (70.0, 82.5)
    assert _header_x(b, "CN5") - _header_x(b, "CN6") == pytest.approx(48.26)
    assert _header_x(b, "CN6") + 35.0 == pytest.approx(10.87)
    outer = (_header_x(b, "CN10") + 1.27) - (_header_x(b, "CN7") - 1.27)
    assert outer == pytest.approx(63.50)
    hs = holes(b)
    assert min(y for _, y in hs) + 41.25 == pytest.approx(3.01)
    xs = sorted(x for x, _ in hs)
    assert xs[1] - xs[0] == pytest.approx(33.02)


# --------------------------------------------------------------------------- #
# Connectors
# --------------------------------------------------------------------------- #


def test_usb_c_shell_matches_the_type_c_spec():
    top, mid = USBTypeC(), USBTypeC("mid")
    assert size(top) == pytest.approx((8.94, 7.3, 3.26))
    lo, hi = extents(mid)
    assert (lo[2], hi[2]) == pytest.approx((-1.63, 1.63))
    assert top.footprint().cutouts == []
    assert mid.footprint().cutouts == [(0.0, 0.0, pytest.approx(9.14), pytest.approx(7.5))]
    # a mid-mount part on the wrong board thickness is a check error
    pcb = PCB(30, 20, thickness=1.0)
    pcb.place(USBTypeC("mid"), "J1", 0, 6.35)
    assert [i["code"] for i in pcb.check()] == ["layout.board_thickness"]
    ok = PCB(30, 20)
    ok.place(USBTypeC("mid"), "J1", 0, 6.35)
    assert ok.check() == []
    show_dag(ok)


def test_header_pin_and_socket_heights():
    h = PinHeader(positions=4)
    assert size(h)[2] == pytest.approx(3.0 + 2.5 + 6.0)  # tail + insulator + post
    assert h.pin_top == pytest.approx(8.5)
    s = FemaleHeader(positions=4)
    assert size(s)[2] == pytest.approx(3.0 + 8.5)
    with pytest.raises(FootprintError):
        FemaleHeader(positions=4, height=6.5)


@pytest.mark.parametrize("pin,d", [("2.1", 2.0), ("2.5", 2.5)])
def test_barrel_jack_bore_and_pin(pin, d):
    j = BarrelJack(pin)
    assert size(j) == pytest.approx((9.0, 14.0, 14.0))  # 11 body + 3 leads
    assert 6.3 / 2 in cut_radii(j)
    assert j.interface("port").spec.kind == f"barrel-5.5x{pin}"
    radii = [round(float(shape_of(op).radius.value), 3) for op in j.operations
             if hasattr(op, "cut") and not bool(op.cut.value)
             and hasattr(shape_of(op), "radius")]
    assert d / 2 in radii


@pytest.mark.parametrize("series", list(SERIES))
@pytest.mark.parametrize("entry", ["top", "side"])
def test_jst_every_series_entry_and_count_range(series, entry):
    s = SERIES[series]
    lo, hi = s["counts"][entry]
    for n in (lo, hi):
        c = JSTConnector(series, n, entry)
        w = (n - 1) * s["pitch"] + s[entry]["extra"]
        assert c.size[0] == pytest.approx(w)
        sx, sy, sz = size(c)
        assert sx == pytest.approx(w + 2 * s["tabs"])
        assert len([p for p in c.footprint().pads if p.name.isdigit()]) == n
        pitch = np.diff(sorted(p.x for p in c.footprint().pads if p.name.isdigit()))
        assert pitch == pytest.approx([s["pitch"]] * (n - 1))
    show_dag(JSTConnector(series, lo, entry))
    with pytest.raises(FootprintError):
        JSTConnector(series, hi + 1, entry)


def test_jst_ph_and_sh_reference_sizes():
    # B2B-PH-K-S: 5.9 x 4.5 x 6.0; SM04B-SRSS-TB: 8.0 over the tabs x 4.25 x 2.9
    ph = JSTConnector("PH", 2)
    assert ph.size == pytest.approx((5.9, 4.5, 6.0))
    sh = JSTConnector("SH", 4, "side")
    lo, hi = extents(sh)
    assert hi[0] - lo[0] == pytest.approx(8.0)
    assert sh.size[1:] == pytest.approx((4.25, 2.9))
    assert sh.interface("port").spec.kind == "jst-sh-4"


def test_usb_a_stacked_and_misc_connectors():
    assert size(USBTypeA(2))[2] == pytest.approx(15.6 + 3.0)
    assert size(FPCConnector(22, 0.5))[0] == pytest.approx(21 * 0.5 + 4.6)
    assert size(BoardToBoardConnector(100, "receptacle"))[2] == pytest.approx(0.9)
    with pytest.raises(FootprintError):
        BoardToBoardConnector(99)


# --------------------------------------------------------------------------- #
# Pololu
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("chip", ["A4988", "A4988 Black", "DRV8825"])
def test_stepper_carrier_is_stepstick_sized(chip):
    c = boards.StepperDriverCarrier(chip)
    assert (c.width, c.height) == pytest.approx((0.6 * INCH, 0.8 * INCH))
    assert _header_x(c, "J2") - _header_x(c, "J1") == pytest.approx(0.5 * INCH)
    assert all(p.side == "bottom" for p in c.placements if p.ref.startswith("J"))
    assert c.check() == []


def test_regulators_and_motor_drivers():
    d = boards.VoltageRegulator("D24V25F5")
    assert (d.width, d.height) == pytest.approx((0.7 * INCH, 0.7 * INCH))
    assert [n.spec.size for n in d.interfaces if n.group and n.group.value == "mount"] == [
        "M2", "M2"]
    lo, hi = extents(next(p.component for p in d.placements if p.ref == "L1"))
    assert 1.6 + hi[2] == pytest.approx(0.35 * INCH, abs=0.1)  # 0.35" tall module
    s = boards.VoltageRegulator("S7V8F5")
    assert (s.width, s.height) == pytest.approx((0.45 * INCH, 0.65 * INCH))
    assert boards.MotorDriverCarrier("DRV8833").width == pytest.approx(0.5 * INCH)


@pytest.mark.parametrize("ratio,gearbox", [("100:1", 9.0), ("1000:1", 12.5)])
def test_gearmotor_matches_the_pololu_drawing(ratio, gearbox):
    m = MicroMetalGearmotor(ratio)
    lo, hi = extents(m)
    assert (hi[0] - lo[0], hi[2] - lo[2]) == pytest.approx((12.0, 10.0))
    assert hi[1] == pytest.approx(10.0)  # 10 mm shaft past the gearbox face
    assert m.gearbox_length == gearbox
    assert m.body_length <= (25.6 if ratio != "1000:1" else 29.1)
    assert m.interface("shaft").spec.d == 3.0


@pytest.mark.parametrize("name", list(WHEELS))
def test_wheels_diameter_and_width(name):
    w = PololuWheel(name)
    sx, sy, sz = size(w)
    assert (sx, sy, sz) == pytest.approx((WHEELS[name]["d"], WHEELS[name]["d"], WHEELS[name]["w"]))
    assert w.interface("bore").spec.d == 3.0


@pytest.mark.parametrize("ball", list(CASTERS))
def test_ball_caster_height_and_length(ball):
    c = BallCaster(ball)
    sx, sy, sz = size(c)
    assert sx == pytest.approx(CASTERS[ball]["length"])
    assert sz == pytest.approx(CASTERS[ball]["height"])
    spacing = sorted(
        float(tf_in_component(n.anchor.frame, c)[0][0])
        for n in c.interfaces if n.group and n.group.value == "mount"
    )
    assert spacing[1] - spacing[0] == pytest.approx(CASTERS[ball]["spacing"])


def test_gearmotor_wheel_assembly_closes():
    g = GearmotorWheel("100:1", "60x8")
    assert g.check() == []
    bore, _ = tf_in_component(g.wheel.anchor("bore").frame, g)
    tip, _ = tf_in_component(g.motor.anchor("shaft_end").frame, g)
    assert bore == pytest.approx(tip)
    assert tip[2] == pytest.approx(5.0)  # shaft axis 5 mm over the chassis
    base, _ = tf_in_component(g.motor.anchor("base").frame, g)
    assert base[2] == pytest.approx(0.0, abs=1e-9)
    show_dag(g)


@pytest.mark.parametrize("bracket", [True, False])
def test_gearmotor_wheel_connects_to_a_face(bracket):
    from cadbuildr.foundation import Assembly

    plate = boards.StemmaQTBreakout("BME280")
    g = GearmotorWheel(bracket=bracket)
    asm = Assembly()
    asm.ground(plate)
    asm.connect(g.interface("base"), plate.interface("top"))
    assert asm.check() == []


@pytest.mark.parametrize("size", list(PololuWheel.SIZES))
def test_gearmotor_wheel_clears_the_gearbox(size):
    g = GearmotorWheel(wheel=size)
    hub, _ = tf_in_component(g.wheel.anchor("bore").frame, g)
    front, _ = tf_in_component(g.motor.anchor("shaft").frame, g)
    outer, _ = tf_in_component(g.wheel.anchor("outer").frame, g)
    assert min(hub[1], outer[1]) >= front[1] + 1.0 - 1e-9


def test_every_assembly_can_be_mounted():
    """An assembly shows at least one interface, so ``connect`` places it."""
    import importlib

    from cadbuildr.foundation import Assembly
    from cadbuildr.foundation.library import get_manifest

    hidden = []
    for item in get_manifest("cadbuildr.electronics")["items"]:
        module = importlib.import_module(item.get("module") or "cadbuildr.electronics")
        cls = getattr(module, item["cls"])
        is_assembly = isinstance(cls, type) and issubclass(cls, Assembly)
        if is_assembly and not cls().interfaces:
            hidden.append(item["cls"])
    assert hidden == []


# --------------------------------------------------------------------------- #
# Adafruit / SparkFun, displays
# --------------------------------------------------------------------------- #


def test_stemma_and_qwiic_ports_face_out_of_the_short_edges():
    for b in (boards.StemmaQTBreakout("BME280"), boards.QwiicBreakout("VL53L1X")):
        for name, sx in (("port_J-QT1", -1), ("port_J-QT2", 1)):
            t, n = port(b, name)
            assert t[0] == pytest.approx(sx * b.width / 2.0)
            assert n == pytest.approx([sx, 0, 0], abs=1e-6)
            assert b.ports[name].spec.kind == "jst-sh-4"
    s = boards.StemmaQTBreakout()
    assert (s.width, s.height) == pytest.approx((1.0 * INCH, 0.7 * INCH))
    assert "port_U1" in boards.QwiicBreakout("VL53L1X").ports  # optical window


@pytest.mark.parametrize(
    "factory,kind,w,h",
    [
        (lambda: boards.TFTModule(), "display-tft_2.8", 43.2, 57.6),
        (lambda: boards.FeatherWing("OLED 128x32"), "display-oled_0.91", 22.38, 5.58),
        (lambda: boards.FeatherWing("TFT 2.4"), "display-tft_2.4", 36.72, 48.96),
        (lambda: boards.OledModule("0.96"), "display-oled_0.96", 21.74, 10.86),
    ],
)
def test_display_windows_are_the_active_area(factory, kind, w, h):
    b = factory()
    spec = b.ports["port_DS1"].spec
    assert (spec.kind, spec.width, spec.height) == (kind, w, h)
    _, n = port(b, "port_DS1")
    assert n == pytest.approx([0, 0, 1], abs=1e-6)


def test_tft_module_board_size():
    t = boards.TFTModule()
    assert (t.width, t.height) == (86.0, 50.0)


# --------------------------------------------------------------------------- #
# Checks, errors, manifest
# --------------------------------------------------------------------------- #


def test_layout_checks():
    pcb = PCB(20, 20)
    pcb.place(Resistor(), "R1", 0, 0)
    pcb.place(Resistor(), "R2", 0, 0.5)
    pcb.place(Resistor(), "R3", 15, 0)
    codes = sorted(i["code"] for i in pcb.check())
    assert codes == ["layout.collision", "layout.off_board"]


@pytest.mark.parametrize(
    "bad",
    [
        lambda: boards.RaspberryPiPico("Pico 2"),
        lambda: boards.StepperDriverCarrier("TMC2209"),
        lambda: boards.VoltageRegulator("LM2596"),
        lambda: boards.QwiicBreakout(size="3x3"),
        lambda: boards.FeatherWing("eInk"),
        lambda: boards.TFTModule("3.5"),
        lambda: JSTConnector("ZH", 2),
        lambda: JSTConnector("PH", 2, "angled"),
        lambda: USBTypeC("bottom"),
        lambda: BarrelJack("3.0"),
        lambda: MicroMetalGearmotor("7:1"),
        lambda: PololuWheel("100x5"),
        lambda: BallCaster('1"'),
        lambda: RFModule("ESP8266"),
        lambda: PCB(20, 20).castellated_row("middle", 2, 2.54, 0),
    ],
)
def test_named_errors_for_bad_inputs(bad):
    with pytest.raises(ElectronicsError):
        bad()


def test_castellated_row_error_is_a_placement_error():
    with pytest.raises(PlacementError):
        PCB(20, 20).castellated_row("middle", 2, 2.54, 0)


NEW_ITEMS = [
    "RaspberryPi5", "RaspberryPiZero2W", "RaspberryPiPico", "ComputeModule4", "CM4IOBoard",
    "ESP32S3DevKitC1", "ArduinoNanoESP32", "Nucleo64", "Teensy41",
    "StepperDriverCarrier", "MotorDriverCarrier", "VoltageRegulator",
    "StemmaQTBreakout", "QwiicBreakout", "FeatherWing", "TFTModule",
    "MicroMetalGearmotor", "GearmotorBracket", "PololuWheel", "BallCaster", "GearmotorWheel",
    "JSTConnector", "USBTypeC", "USBTypeA", "BarrelJack", "PinHeader", "FemaleHeader",
    "RFModule", "FPCConnector", "BoardToBoardConnector", "Trimmer", "DisplayPanel",
]


@pytest.fixture(scope="module")
def manifest_items():
    # core items from the electronics manifest, moved boards from their
    # vendor package's manifest
    from cadbuildr.electronics.boards._moved import MOVED

    items = {}
    for root in ["cadbuildr.electronics"] + sorted({m for _, m in MOVED.values()}):
        m = get_manifest(root)
        assert "errors" not in m or not m["errors"], (root, m.get("errors"))
        for i in m["items"]:
            items.setdefault(i["cls"], i)
    return items


@needs_maker("arduino", "espressif", "orangepi", "pjrc", "st")
def test_every_configuration_of_the_new_items_evaluates(manifest_items):
    failures = []
    for cls in NEW_ITEMS:
        item = manifest_items[cls]
        configs = item["configurations"] or [{"name": "default", "values": {}}]
        for cfg in configs:
            result = evaluate({"item": item["id"], "inputs": cfg["values"]})
            if not result["ok"]:
                failures.append((cls, cfg["name"], result))
    assert not failures, failures


@pytest.mark.parametrize(
    "board",
    [
        "RaspberryPi5",
        "RaspberryPiZero2W",
        "CM4IOBoard",
        pytest.param("ESP32S3DevKitC1", marks=needs_maker("espressif")),
        pytest.param("ArduinoNanoESP32", marks=needs_maker("arduino")),
        pytest.param("Nucleo64", marks=needs_maker("st")),
        pytest.param("Teensy41", marks=needs_maker("pjrc")),
        "StemmaQTBreakout",
        "QwiicBreakout",
    ],
)
def test_new_boards_in_the_generated_enclosure(board):
    from cadbuildr.electronics import BoardInEnclosure

    box = BoardInEnclosure(board=board, screws=False)
    assert box.tray.cutouts
    assert box.check() == []
