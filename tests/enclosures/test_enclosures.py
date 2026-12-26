import pytest

from cadbuildr.vendors.raspberrypi import RaspberryPi
from cadbuildr.electronics.enclosures import (
    BOARDS,
    STYLES,
    BatteryHolder,
    BoardEnclosure,
    ButtonCap,
    CableGland,
    DinRail,
    Enclosure,
    ExtrudedBox,
    FitError,
    FlatPackBox,
    HeatSetInsert,
    PrintedShell,
    RackPanel,
    SheetMetalShell,
    Spacer,
    compute_fit,
    ensure_board_interfaces,
    read_content,
)
from cadbuildr.electronics.enclosures.interfaces import ConnectorPort, PanelCutout
from cadbuildr.foundation import Assembly, Part, make_anchor, show_dag
from cadbuildr.foundation.interfaces import (
    IncompatibleInterfaces,
    LoopMismatch,
    PlaneFace,
)
from cadbuildr.foundation.library import get_manifest
from cadbuildr.foundation.library.evaluate import evaluate
from cadbuildr.electronics.enclosures.features import box
from maker_boards import maker_board, needs_maker

ArduinoUno = maker_board("arduino", "ArduinoUno")
ESP32DevKit = maker_board("espressif", "ESP32DevKit")


def _clean(asm):
    return [i for i in asm.check() if i["severity"] != "info"]


# --------------------------------------------------------------------------- #
# Manifest
# --------------------------------------------------------------------------- #


def test_manifest_lists_every_item():
    m = get_manifest("cadbuildr.electronics.enclosures")
    items = {i["cls"]: i for i in m["items"]}
    assert {
        "BoardEnclosure",
        "CableGland",
        "Spacer",
        "HeatSetInsert",
        "ButtonCap",
        "BatteryHolder",
        "DinRail",
        "RackPanel",
    } <= set(items)
    assert m["toolbar"]["tab"] == "Enclosures"
    inputs = {i["name"]: i["widget"] for i in items["BoardEnclosure"]["inputs"]}
    assert inputs["board"]["options"] == list(BOARDS)
    assert inputs["style"]["options"] == list(STYLES)
    assert {i["type"] for i in items["CableGland"]["interfaces"]} == {"GlandSeat"}
    assert {i["type"] for i in items["DinRail"]["interfaces"]} >= {
        "DinRailTop",
        "ScrewHole",
    }


@pytest.mark.parametrize(
    "item,inputs",
    [
        (
            "electronics.enclosures:BoardEnclosure",
            {"board": "RaspberryPi", "style": "sheet_metal"},
        ),
        ("electronics.enclosures:CableGland", {"thread": "PG7"}),
        ("electronics.enclosures:BatteryHolder", {"cell": "18650", "count": 1}),
        ("electronics.enclosures:RackPanel", {"units": 2}),
    ],
)
def test_eval(item, inputs):
    result = evaluate({"item": item, "inputs": inputs})
    assert result["ok"], result


@pytest.mark.parametrize(
    "part",
    [CableGland, Spacer, HeatSetInsert, ButtonCap, BatteryHolder, DinRail, RackPanel],
)
def test_hardware_builds(part):
    assert show_dag(part())["DAG"]


# --------------------------------------------------------------------------- #
# Every board in every style
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("style", list(STYLES))
@pytest.mark.parametrize("board", list(BOARDS))
def test_board_in_every_style_checks_clean(board, style):
    case = BoardEnclosure(board=board, style=style)
    assert _clean(case) == []
    dag = show_dag(case)
    assert dag["DAG"]
    assert [c for c in dag.get("checks") or [] if c["severity"] != "info"] == []


def test_board_interfaces_shim_is_idempotent():
    uno = ArduinoUno()
    ensure_board_interfaces(uno)
    n = len(uno.interfaces)
    ensure_board_interfaces(uno)
    assert len(uno.interfaces) == n
    names = {i.anchor.name.value for i in uno.interfaces}
    assert {"bottom", "mount_1", "mount_1_under", "port_J-USB", "port_J-PWR"} <= names


@needs_maker("arduino")
def test_uno_case_has_bosses_and_left_wall_cutouts():
    case = BoardEnclosure(board="ArduinoUno")
    assert len(case.shell.boss_tops) == 4
    walls = {o.opening.name: o.wall for o in case.fit.openings}
    assert walls["port_J-USB"] == "-x" and walls["port_J-PWR"] == "-x"
    assert walls["feature_D-ON"] == "top"
    # four board screws + four lid screws, and a button cap over the reset switch
    assert sum(k.startswith("screw_") for k in case.parts) == 4
    assert sum(k.startswith("lid_screw_") for k in case.parts) == 4
    assert any(k.startswith("cap_") for k in case.parts)


@needs_maker("espressif")
def test_case_refits_to_the_board():
    small = BoardEnclosure(board="ESP32DevKit")
    big = BoardEnclosure(board="RaspberryPi")
    assert big.fit.inner[0] > small.fit.inner[0]
    assert big.outer_size[0] > small.outer_size[0]
    # the ESP32 micro-USB faces -Y
    assert [o.wall for o in small.fit.openings if "USB" in o.opening.name] == ["-y"]


def test_standoff_clears_through_hole_leads():
    fit = compute_fit([ArduinoUno()], standoff=0.5)
    info = fit.placed[0].info
    assert info.below > 1.0
    assert fit.standoff >= info.below + 1.0


# --------------------------------------------------------------------------- #
# Generic contents, layout, validation
# --------------------------------------------------------------------------- #


class Gadget(Part):
    """A box-shaped content with one port facing +X (port at ``port_x``)."""

    def __init__(self, port_y: float = 0.0):
        super().__init__()
        box(self, (-20, -15, 0), (20, 15, 10))
        a = self.add_anchor(
            make_anchor(
                "port_out", (20.0, port_y, 5.0), z_axis=(1, 0, 0), x_axis=(0, -1, 0)
            )
        )
        self.add_interface(ConnectorPort(kind="usb-c", width=9.0, height=3.2), a)
        self.add_interface(
            PlaneFace(name="bottom"),
            self.add_anchor(make_anchor("bottom", z_down=True)),
        )


def test_plain_part_content_gets_a_cutout():
    case = Enclosure(contents=[Gadget()], style=PrintedShell())
    assert _clean(case) == []
    assert [o.wall for o in case.fit.openings] == ["+x"]


def test_a_moved_port_fails_the_loop():
    style = PrintedShell()
    fit = style.prepare(compute_fit([Gadget(port_y=0.0)]))
    asm = Assembly()
    shell = style.build(asm, fit)
    moved = Gadget(port_y=6.0)
    read_content(moved)
    asm.connect(moved.interface("bottom"), shell.seats[0])
    (key,) = [k for k in shell.openings]
    with pytest.raises(LoopMismatch):
        asm.connect(shell.openings[key], moved.interface("port_out"))


def test_cutout_smaller_than_port_is_incompatible():
    a, b = Part(), Part()
    box(a, (0, 0, 0), (1, 1, 1))
    box(b, (0, 0, 0), (1, 1, 1))
    cut = a.add_interface(
        PanelCutout(kind="usb-c", width=5, height=3), a.add_anchor(make_anchor("c"))
    )
    port = b.add_interface(
        ConnectorPort(kind="usb-c", width=9, height=3.2), b.add_anchor(make_anchor("p"))
    )
    asm = Assembly()
    asm.ground(a)
    with pytest.raises(IncompatibleInterfaces, match="smaller"):
        asm.connect(cut, port)


def test_board_and_battery_side_by_side():
    case = Enclosure(
        contents=[ESP32DevKit(), BatteryHolder(cell="AA", count=2)],
        style=PrintedShell(vents="hex"),
    )
    assert _clean(case) == []
    assert (
        len(case.shell.boss_tops) == 2
    )  # the holder's two holes; the DevKitC has none
    xs = [p.lo_hi[0][0] for p in case.fit.placed]
    assert xs[0] < xs[1]


def test_glands_go_on_the_free_wall():
    case = Enclosure(
        contents=[ArduinoUno()],
        style=PrintedShell(),
        glands=[("auto", "M12")],
        headroom=8,
    )
    assert _clean(case) == []
    assert "gland_1" in case.parts
    hole = case.parts["gland_hole_1"]
    assert hole.anchor.name.value == "gland_1"


def test_gland_too_short_for_the_wall():
    with pytest.raises(IncompatibleInterfaces, match="thicker"):
        Enclosure(
            contents=[ArduinoUno()],
            style=PrintedShell(wall=9.0),
            glands=[("+x", "M12")],
            headroom=8,
        )


def test_gasket_needs_a_thick_wall():
    with pytest.raises(FitError, match="too thin"):
        Enclosure(contents=[ESP32DevKit()], style=PrintedShell(gasket=2.0, wall=2.0))
    case = Enclosure(contents=[ESP32DevKit()], style=PrintedShell(gasket=1.5, wall=3.8))
    assert _clean(case) == []


def test_snap_lid_has_no_screws():
    case = Enclosure(contents=[ESP32DevKit()], style=PrintedShell(closure="snap"))
    assert not any(k.startswith("lid_screw") for k in case.parts)
    assert _clean(case) == []


@needs_maker("arduino")
def test_din_clip_on_a_rail():
    case = BoardEnclosure(board="ArduinoUno", din=True)
    rail = DinRail(length=150)
    asm = Assembly()
    asm.ground(rail)
    asm.connect(case.interface("din"), rail.interface("front"))
    assert _clean(asm) == []


@needs_maker("arduino")
def test_ears_add_wall_screw_holes():
    case = BoardEnclosure(board="ArduinoNano", ears=True)
    assert len(case.base.group("wall")) == 2


def test_extruded_picks_the_smallest_series_and_fails_loudly():
    case = Enclosure(contents=[RaspberryPi()], style=ExtrudedBox())
    assert case.style.choice.series == "1455N"
    with pytest.raises(FitError, match="no extruded series fits"):
        Enclosure(contents=[RaspberryPi()], style=ExtrudedBox(series="1455D"))


def test_sheet_metal_and_flatpack_use_spacers():
    for style in (SheetMetalShell(), FlatPackBox()):
        case = Enclosure(contents=[ArduinoUno()], style=style)
        assert sum(k.startswith("spacer_") for k in case.parts) == 4
        assert _clean(case) == []


def test_empty_box_by_size():
    case = Enclosure(style=PrintedShell(), min_inner=(60, 40, 20))
    assert case.fit.inner[0] >= 60 and case.fit.inner_h == 20
    with pytest.raises(FitError):
        Enclosure(style=PrintedShell())


def test_rack_panel_hole_pattern():
    p = RackPanel(units=2)
    assert len(p.group("rack")) == 8
    assert p.height == pytest.approx(2 * 44.45 - 0.8)
