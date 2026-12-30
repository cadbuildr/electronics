"""Nov-27 library contract: configurables + manifest, interfaces (mounts,
ports, headers), the catalog-driven package families, named errors, the
new ready boards and the generated enclosure."""

from __future__ import annotations

import math

import pytest
from cadbuildr.foundation import Assembly
from cadbuildr.foundation.compute_functions import tf_in_component
from cadbuildr.foundation.dag_utils import show_dag
from cadbuildr.foundation.interfaces import IncompatibleInterfaces
from cadbuildr.foundation.library import get_manifest
from cadbuildr.foundation.library.evaluate import evaluate
from cadbuildr.foundation.math_utils import quaternion_rotate_vector
from cadbuildr.stdlib.fasteners.screws_and_bolts.din912_part import DIN912Screw

from cadbuildr.electronics import (
    PCB,
    BarrelJack,
    BoardInEnclosure,
    Buzzer,
    CatalogPart,
    ChipPackage,
    DisplayPanel,
    DualInlinePackage,
    ElectrolyticCapacitor,
    ElectronicsError,
    FemaleHeader,
    FootprintError,
    HDMIConnector,
    JSTConnector,
    MacroKeypad,
    MicroSDSocket,
    PCBEnclosure,
    PinHeader,
    PlacementError,
    QFNPackage,
    QuadFlatPackage,
    Resistor,
    SlideSwitch,
    SmallOutlinePackage,
    SOTPackage,
    Standoff,
    RotaryEncoder,
    TactileButton,
    TOPackage,
    UnknownPackage,
    UnknownPart,
    USBTypeA,
    USBTypeC,
    Catalog,
)
from cadbuildr.electronics import boards
from maker_boards import maker_board, needs_maker

NEW_BOARDS = [
    maker_board("arduino", "ArduinoMega"),
    boards.RaspberryPiZero,
    boards.Feather,
    boards.OledModule,
    boards.CharacterLCD,
    MacroKeypad,
]


# --------------------------------------------------------------------------- #
# Manifest
# --------------------------------------------------------------------------- #


@pytest.fixture(scope="module")
def manifest():
    return get_manifest("cadbuildr.electronics")


def test_manifest_lists_the_library(manifest):
    assert "errors" not in manifest, manifest.get("errors")
    assert manifest["library"]["id"] == "electronics"
    assert manifest["toolbar"]["tab"] == "Electronics"
    items = {i["cls"]: i for i in manifest["items"]}
    for cls in (
        "PCB",
        "Resistor",
        "PinHeader",
        "FemaleHeader",
        "USBTypeC",
        "JSTConnector",
        "DIP",
        "SOTPackage",
        "QFNPackage",
        "CatalogPart",
        "Standoff",
        "OledModule",
        "PCBEnclosure",
        "BoardInEnclosure",
        "MacroKeypad",
    ):
        assert cls in items, cls
    sections = {s["label"] for s in manifest["toolbar"]["sections"]}
    assert {
        "Connectors",
        "Passives",
        "ICs",
        "Semiconductors",
        "Enclosures",
    } <= sections


def test_package_tables_become_configurations(manifest):
    items = {i["cls"]: i for i in manifest["items"]}
    sot = {i["name"]: i["widget"] for i in items["SOTPackage"]["inputs"]}["package"]
    assert (
        sot["kind"] == "enum"
        and "SOT-23-5" in sot["options"]
        and sot["default"] == "SOT-23-3"
    )
    names = {c["name"] for c in items["SOTPackage"]["configurations"]}
    assert {"SOT-23-3", "SOT-23-5", "SOT-223"} <= names
    assert "NE555P" in {c["name"] for c in items["CatalogPart"]["configurations"]}
    pins = {i["name"]: i["widget"] for i in items["DIP"]["inputs"]}["pins"]
    assert pins["kind"] == "enum" and "28" in pins["options"]
    res = {i["name"]: i for i in items["Resistor"]["inputs"]}["resistance"]
    assert "220" in res["widget"]["options"] and "4.7k" in res["widget"]["options"]
    assert res["description"].startswith("value")


@needs_maker("arduino")
def test_manifest_anchors_and_interfaces(manifest):
    items = {i["cls"]: i for i in manifest["items"]}
    assert {"seat", "port"} <= set(items["USBTypeA"]["anchors"])
    assert {"seat", "mate"} <= set(items["PinHeader"]["anchors"])
    arduino = {i["cls"]: i for i in get_manifest("cadbuildr.vendors.arduino")["items"]}
    uno = {i["name"]: i for i in arduino["ArduinoUno"]["interfaces"]}
    assert uno["mount_1"]["type"] == "ScrewHole" and uno["mount_1"]["group"] == "mount"
    assert uno["port_J-USB"]["type"] == "ConnectorPort"
    assert items["Standoff"]["interfaces"][0]["type"] == "NutSeat"


@pytest.mark.parametrize(
    "item,inputs",
    [
        ("electronics:SOTPackage", {"package": "SOT-223"}),
        ("electronics:Resistor", {"resistance": "4.7k"}),
        ("vendors.adafruit:Feather", {"mcu": "32u4"}),
        ("electronics:BoardInEnclosure", {"board": "RaspberryPiZero", "screws": False}),
    ],
)
def test_eval_items(item, inputs):
    result = evaluate({"item": item, "inputs": inputs})
    assert result["ok"], result


# --------------------------------------------------------------------------- #
# Interfaces
# --------------------------------------------------------------------------- #


def test_mounting_holes_take_stdlib_screws():
    pcb = PCB(60, 40)
    pcb.mounting_holes_rect(3.5, 3.5)
    holes = pcb.group("mount")
    assert [h.spec.size for h in holes] == ["M3"] * 4
    asm = Assembly()
    asm.ground(pcb)
    asm.connect_all(lambda: DIN912Screw("M3", 8, with_thread=False), holes)
    assert asm.check() == []
    show_dag(asm)


def test_mount_screw_size_follows_hole_diameter():
    pcb = PCB(40, 40)
    pcb.mounting_hole(0, 0, diameter=2.75)
    pcb.mounting_hole(10, 0, diameter=2.2)
    pcb.mounting_hole(-10, 0, diameter=2.5, screw="M2.5")
    assert [h.spec.size for h in pcb.group("mount")] == ["M2.5", "M2", "M2.5"]
    with pytest.raises(ElectronicsError):
        pcb.mounting_hole(5, 5, diameter=1.5)


def test_board_on_standoffs():
    pi = boards.RaspberryPi()
    asm = Assembly()
    asm.ground(pi)
    standoffs = asm.connect_all(
        lambda: Standoff("M2.5", 11, "male-female"), pi.group("mount_under"), own="top"
    )
    asm.connect_all(
        lambda: DIN912Screw("M2.5", 6, with_thread=False), pi.group("mount")
    )
    assert asm.check() == []
    # The standoff hangs under the board: its axis points up, its top at z=0.
    t, q = tf_in_component(standoffs[0].anchor("top").frame, asm)
    assert t[2] == pytest.approx(0.0, abs=1e-6)
    assert quaternion_rotate_vector(q, [0, 0, 1])[2] == pytest.approx(1.0)


def test_port_exported_at_connector_mouth():
    pcb = PCB(60, 40)
    pcb.place(USBTypeA(), "J1", x=-25, y=0, rotation=-90)
    t, q = tf_in_component(pcb.port("J1").anchor.frame, pcb)
    assert t == pytest.approx([-31.5, 0.0, 1.635 + 3.25], abs=1e-6)
    assert quaternion_rotate_vector(q, [0, 0, 1]) == pytest.approx([-1, 0, 0], abs=1e-6)
    assert pcb.port("J1").spec.kind == "usb-a"
    with pytest.raises(KeyError):
        pcb.port("nope")


def test_female_header_plugs_onto_pin_header():
    pins, socket = PinHeader(positions=6), FemaleHeader(positions=6)
    asm = Assembly()
    asm.ground(pins)
    asm.connect(socket.interface("mate"), pins.interface("mate"))
    assert asm.check() == []
    wrong = Assembly()
    six = PinHeader(positions=6)
    wrong.ground(six)
    with pytest.raises(IncompatibleInterfaces):
        wrong.connect(
            FemaleHeader(positions=8).interface("mate"), six.interface("mate")
        )


# --------------------------------------------------------------------------- #
# Catalog package families
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "factory,pads,through",
    [
        (lambda: ChipPackage("C_0603"), 2, 0),
        (lambda: SmallOutlinePackage("TSSOP-20"), 20, 0),
        (lambda: QuadFlatPackage("LQFP-48"), 48, 0),
        (lambda: QFNPackage("QFN-32_5x5"), 33, 0),  # + exposed pad
        (lambda: QFNPackage("DFN-8_2x3"), 8, 0),
        (lambda: DualInlinePackage("DIP-40_W15.24"), 40, 40),
        (lambda: SOTPackage("SOT-23-3"), 3, 0),
        (lambda: SOTPackage("SOT-23-5"), 5, 0),
        (lambda: SOTPackage("SOT-223"), 4, 0),
        (lambda: TOPackage("TO-92"), 3, 3),
        (lambda: TOPackage("TO-220-3"), 3, 3),
        (lambda: CatalogPart("AMS1117-3.3"), 4, 0),
        (lambda: CatalogPart("RP2040"), 57, 0),
    ],
)
def test_package_families(factory, pads, through):
    comp = factory()
    fp = comp.footprint()
    assert len(fp.pads) == pads
    assert sum(p.is_through_hole for p in fp.pads) == through
    pcb = PCB(40, 40)
    pcb.place(comp, "U1", 0, 0)
    show_dag(pcb)


def test_sot23_5_has_three_pads_below_two_above():
    fp = SOTPackage("SOT-23-5").footprint()
    below = sorted(p.x for p in fp.pads if p.y < 0)
    above = sorted(p.x for p in fp.pads if p.y > 0)
    assert below == pytest.approx([-0.95, 0.0, 0.95])
    assert above == pytest.approx([-0.95, 0.95])


def test_to220_heatsink_hole_is_a_screw_hole():
    to = TOPackage("TO-220-3")
    node = to.interface("tab_hole")
    assert node.spec.size == "M3" and node.group.value == "heatsink"


def test_catalog_parts_carry_value_and_package():
    pcb = PCB(30, 30)
    pcb.place(CatalogPart("L7805CV"), "U1", 0, 0)
    line = pcb.bom()[0]
    assert line.package == "TO-220-3" and line.value == "5V"


def test_digikey_resolves_new_families():
    cat = Catalog.load()
    assert (
        cat.resolve_package_case(
            "TO-236-3, SC-59, SOT-23-3", mounting="Surface Mount"
        ).code
        == "SOT-23-3"
    )
    assert (
        cat.resolve_package_case("TO-220-3", mounting="Through Hole").code == "TO-220-3"
    )


# --------------------------------------------------------------------------- #
# Named errors
# --------------------------------------------------------------------------- #


def test_named_errors():
    pcb = PCB(30, 30)
    r = Resistor()
    pcb.place(r, "R1", 0, 0)
    with pytest.raises(PlacementError, match="already placed"):
        pcb.place(Resistor(), "R1", 5, 5)
    with pytest.raises(PlacementError, match="build a new instance"):
        pcb.place(r, "R2", 5, 5)
    with pytest.raises(PlacementError, match="side"):
        pcb.place(Resistor(), "R3", 0, 0, side="left")
    with pytest.raises(FootprintError):
        ElectrolyticCapacitor(can="99x99")
    with pytest.raises(UnknownPackage):
        SOTPackage("SOT-999")
    with pytest.raises(UnknownPart):
        CatalogPart("NOT-A-PART")
    with pytest.raises(KeyError):  # UnknownPackage is still a KeyError
        Catalog.load().package("nope")
    assert issubclass(PlacementError, ValueError)


# --------------------------------------------------------------------------- #
# New parts, boards, BOM
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "factory",
    [
        lambda: FemaleHeader(positions=6),
        lambda: USBTypeC(),
        lambda: HDMIConnector("standard"),
        lambda: MicroSDSocket(),
        lambda: JSTConnector("XH", 3),
        lambda: JSTConnector("SH", 4),
        lambda: SlideSwitch(),
        lambda: Buzzer(),
        lambda: TactileButton("12x12"),
        lambda: TactileButton("6x6x4.3"),
        lambda: RotaryEncoder(),
        lambda: RotaryEncoder("HNM", "B", 20, "0"),
        lambda: DisplayPanel("lcd_1602"),
        lambda: ElectrolyticCapacitor(can="10x16"),
        lambda: Standoff("M3", 10),
        lambda: Standoff("M2.5", 11, "male-female", "nylon"),
    ],
)
def test_new_parts_build(factory):
    assert show_dag(factory())["DAG"]


def _courtyard_box(p):
    cw, ch = p.component.footprint().courtyard
    t = math.radians(p.rotation)
    c, s = abs(math.cos(t)), abs(math.sin(t))
    w, h = cw * c + ch * s, cw * s + ch * c
    return (p.x - w / 2, p.x + w / 2, p.y - h / 2, p.y + h / 2)


@pytest.mark.parametrize("cls", NEW_BOARDS)
def test_new_boards_build_without_courtyard_overlaps(cls):
    board = cls()
    assert show_dag(board)["DAG"]
    ps = board.placements
    for i in range(len(ps)):
        for j in range(i + 1, len(ps)):
            if ps[i].side != ps[j].side:
                continue
            a, b = _courtyard_box(ps[i]), _courtyard_box(ps[j])
            ox = min(a[1], b[1]) - max(a[0], b[0])
            oy = min(a[3], b[3]) - max(a[2], b[2])
            assert not (
                ox > 0.3 and oy > 0.3
            ), f"{cls.__name__}: {ps[i].ref} overlaps {ps[j].ref}"
    hw, hh = board.width / 2 + 3, board.height / 2 + 3
    for p in ps:
        x0, x1, y0, y1 = _courtyard_box(p)
        assert (
            x0 >= -hw and x1 <= hw and y0 >= -hh and y1 <= hh
        ), f"{p.ref} off the board"


def test_macro_keypad_grid():
    pad = MacroKeypad(rows=2, cols=3)
    assert sum(p.ref.startswith("SW") for p in pad.placements) == 6
    assert sum(p.side == "bottom" for p in pad.placements) == 6  # one diode per key
    assert len(pad.board.mounts) == 4


def test_bom_table_groups_lines():
    pcb = PCB(40, 20)
    for i in range(3):
        pcb.place(Resistor("220"), f"R{i + 1}", -10 + i * 10, 0)
    pcb.place(Resistor("1k"), "R4", 0, 6)
    table = {(g["value"], g["qty"]) for g in pcb.bom_table()}
    assert table == {("220", 3), ("1k", 1)}


# --------------------------------------------------------------------------- #
# Enclosure
# --------------------------------------------------------------------------- #


@needs_maker("arduino")
def test_enclosure_cutouts_follow_ports_and_loops_close():
    box = BoardInEnclosure(board="ArduinoUno")
    assert set(box.tray.cutouts) == {"port_J-USB", "port_J-PWR"}
    assert len(box.tray.bosses) == 4
    assert box.check() == []
    show_dag(box)


@pytest.mark.parametrize(
    "board",
    [
        "RaspberryPi",
        "RaspberryPiZero",
        "Feather",
        pytest.param("ArduinoNano", marks=needs_maker("arduino")),
        "MacroKeypad",
        "RaspberryPiPico",
        pytest.param("ESP32DevKit", marks=needs_maker("espressif")),
    ],
)
def test_enclosure_for_each_board(board):
    box = BoardInEnclosure(board=board, screws=False)
    assert box.tray.cutouts, "every board has at least one side port"
    assert box.check() == []


@pytest.mark.parametrize(
    "name", ["enclosure", "pi_on_standoffs", "blinky", "two_sided", "robot_base"]
)
def test_examples_build(name):
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parent.parent / "examples" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"_example_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    build = getattr(module, "build", None) or getattr(module, name)
    assert show_dag(build())["DAG"]


def test_through_holes_are_the_top_side_legs_in_board_coordinates():
    pcb = PCB(50, 30)
    pcb.place(PinHeader(positions=2), "J1", x=5, y=3, rotation=90)
    pcb.place(PinHeader(positions=2), "J2", x=-5, y=0, side="bottom")
    holes = sorted(pcb.through_holes())
    assert holes == [pytest.approx((5.0, 1.73, 1.0)), pytest.approx((5.0, 4.27, 1.0))]


def test_enclosure_needs_a_pcb():
    with pytest.raises(ElectronicsError):
        PCBEnclosure("not a board")


def test_enclosure_tray_wraps_the_board():
    pcb = PCB(50, 30)
    pcb.place(BarrelJack(), "J1", x=-20, y=0, rotation=-90)
    tray = PCBEnclosure(pcb, wall=2.0, clearance=1.0)
    assert tray.outer == pytest.approx((56.0, 36.0))
    assert list(tray.cutouts) == ["port_J1"]
    node = tray.interface("cutout_J1")
    assert node.spec.kind == "barrel-5.5x2.1" and node.spec.width > 9.0
    assert tray.inner == pytest.approx((52.0, 32.0))


def _names(part):
    return {node.anchor.name.value: node for node in part.interfaces}


@pytest.mark.parametrize("style, top", [("HSB", 6.2), ("HNB", 5.0), ("HSM", 6.6), ("HNM", 5.4)])
def test_rotary_encoder_follows_the_data_sheet(style, top):
    encoder = RotaryEncoder(style, "A", 15)
    assert encoder.part_number == f"EN11-{style}1AF15" == encoder.__bom__()["part_number"]
    nodes = _names(encoder)
    assert nodes["shaft"].spec.d == nodes["shaft_end"].spec.d == 6.0 and nodes["bushing"].spec.d == 7.0
    assert nodes["shaft"].anchor.frame.position[2] == pytest.approx(top)
    assert nodes["shaft_end"].anchor.frame.position[2] == pytest.approx(top + 15)
    pads = {p.name: (p.x, p.y) for p in encoder.footprint().pads}
    assert pads["A"] == (-2.5, -7.5) and pads["B"] == (2.5, -7.5)
    assert ("D" in pads) == (style[1] == "S")


def test_rotary_encoder_on_a_board():
    pcb = PCB(40, 30)
    pcb.place(RotaryEncoder(), "SW1", x=5, y=0)
    assert "port_SW1" in _names(pcb) and show_dag(pcb)["DAG"]
    with pytest.raises(FootprintError):
        RotaryEncoder("HSB", "B", 12)
