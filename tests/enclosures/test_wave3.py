"""Stacks, displays, panel-mount parts, rack chassis, DIN housings, BOM,
bent sheet metal, real gland geometry and the weather-station showcase."""

import math

import numpy as np
import pytest

from cadbuildr.vendors.raspberrypi import RaspberryPi
from cadbuildr.electronics.enclosures import (
    PANEL_PARTS,
    CableGland,
    ContentsError,
    DinHousing,
    DinRail,
    DisplayModule,
    Enclosure,
    FitError,
    PanelMountPart,
    PiHat,
    PiHatStack,
    PrintedShell,
    RackShell,
    SheetMetalShell,
    Stack,
    WeatherStation,
)
from cadbuildr.electronics.enclosures.features import bend_allowance
from cadbuildr.electronics.enclosures.panel_parts import c14_outline
from cadbuildr.foundation import Assembly, show_dag
from cadbuildr.foundation.compute_functions import tf_in_component
from cadbuildr.foundation.interfaces import IncompatibleInterfaces
from cadbuildr.foundation.interference import estimate_part_extents
from cadbuildr.foundation.library.evaluate import evaluate
from cadbuildr.foundation.library.registry import discover
from maker_boards import maker_board, needs_maker

ArduinoUno = maker_board("arduino", "ArduinoUno")
ESP32DevKit = maker_board("espressif", "ESP32DevKit")

discover("cadbuildr.electronics.enclosures")  # also works from a source tree (no entry point)


def _clean(asm):
    return [i for i in asm.check() if i["severity"] != "info"]


def _bounds(part):
    ext = estimate_part_extents(part)
    assert not ext.unknown, ext.unknown
    pts = np.vstack([b.corners() for b in ext.boxes])
    return pts.min(axis=0), pts.max(axis=0)


# -- cable gland ------------------------------------------------------------


@pytest.mark.parametrize(
    "thread,major,minor",
    [("M16", 16.0, 16.0 - 1.22687 * 1.5), ("PG9", 15.2, 15.2 - 1.1918 * 1.41)],
)
def test_gland_thread_diameters_follow_iso_68_and_din_40430(thread, major, minor):
    g = CableGland(thread=thread)
    assert g.thread_diameters == pytest.approx((major, minor))
    lo, hi = _bounds(g)
    assert lo[2] == pytest.approx(-g.spec["height"])  # dome nut top
    assert hi[2] == pytest.approx(g.spec["thread"])  # thread end inside the wall
    assert hi[0] == pytest.approx(g.spec["af"] / math.sqrt(3.0))  # hex corner


# -- sheet metal bends --------------------------------------------------------


def test_sheet_metal_u_with_bend_radius_and_blanks():
    style = SheetMetalShell(wall=1.5, bend_radius=2.0)
    case = Enclosure(contents=[ArduinoUno()], style=style)
    assert _clean(case) == []
    W, D = case.fit.inner
    H = case.fit.ceiling
    lo, hi = _bounds(case.base)
    assert hi[0] - lo[0] == pytest.approx(W + 3.0)
    assert hi[1] - lo[1] == pytest.approx(D + 3.0)
    assert hi[2] == pytest.approx(H)
    t, r = 1.5, 2.0
    R = r + t
    # by hand: floor straight W + 2t - 2R, two legs H - R, two bends of
    # neutral-fibre length pi/2 (r + K t)
    floor_straight = W + 2 * t - 2 * R
    legs = 2 * (H - R)
    bends = 2 * (math.pi / 2) * (r + 0.44 * t)
    blank = floor_straight + legs + bends
    assert style.blanks["base"][0] == pytest.approx(blank, abs=0.01)
    assert bend_allowance(r, t, 0.44) == pytest.approx(math.pi / 2 * (2.0 + 0.66))


def test_bend_too_tight_for_the_leg_fails():
    with pytest.raises(FitError, match="bends"):
        Enclosure(
            contents=[ESP32DevKit()],
            style=SheetMetalShell(wall=2.0, bend_radius=9.0, flange=10),
        )


# -- panel-mount parts --------------------------------------------------------


@pytest.mark.parametrize("kind", list(PANEL_PARTS))
def test_every_panel_part_builds(kind):
    assert show_dag(PanelMountPart(kind=kind))["DAG"]


def test_c14_outline_is_keyed():
    pts = c14_outline(27.8, 19.8, 4.0)
    assert len(pts) == 6
    assert max(y for _, y in pts) == pytest.approx(9.9)
    assert (13.9, 5.9) in [(round(x, 2), round(y, 2)) for x, y in pts]


def test_panel_parts_through_the_walls():
    case = Enclosure(
        contents=[ArduinoUno()],
        style=PrintedShell(),
        panel_parts=[
            ("+x", "iec-c14"),
            ("auto", "usb-c-panel"),
            ("auto", "rocker-kcd1"),
        ],
        headroom=12,
    )
    assert _clean(case) == []
    assert {k for k in case.parts if k.startswith("panel_part_")} == {
        "panel_part_1",
        "panel_part_2",
        "panel_part_3",
    }


def test_panel_part_wall_too_thick():
    with pytest.raises(IncompatibleInterfaces, match="clamps"):
        Enclosure(
            contents=[ArduinoUno()],
            style=PrintedShell(wall=4.0),
            panel_parts=[("+x", "iec-c14")],
            headroom=12,
        )


# -- stacks -------------------------------------------------------------------


def test_hat_rides_on_spacers_above_the_pi():
    stack = PiHatStack(gap=11)
    assert _clean(stack) == []
    pi, hat = stack.boards
    t_pi, _ = tf_in_component(pi.interface("mount_1").anchor.frame, stack)
    t_hat, _ = tf_in_component(hat.interface("mount_1_under").anchor.frame, stack)
    assert t_hat[2] - t_pi[2] == pytest.approx(11.0)
    names = {i.anchor.name.value for i in stack.interfaces}
    assert {
        "bottom",
        "mount_1_under",
        "L0_port_J-ETH",
        "L1_port_J-T1",
        "L1_feature_D-STAT",
    } <= names


def test_stack_in_a_case():
    case = Enclosure(contents=[PiHatStack()], style=PrintedShell())
    assert _clean(case) == []
    assert case.fit.inner_h > 25.0  # the HAT is inside


def test_mismatched_hole_patterns():
    with pytest.raises(ContentsError, match="do not match"):
        Stack(RaspberryPi(), ArduinoUno())


# -- displays -------------------------------------------------------------------


def test_display_window_and_pane():
    case = Enclosure(
        contents=[ESP32DevKit(), DisplayModule("OLED 1.3in SH1106")],
        style=PrintedShell(),
    )
    assert _clean(case) == []
    (key,) = [k for k in case.parts if k.startswith("pane_")]
    pane = case.parts[key]
    assert (pane.width, pane.height) == pytest.approx((29.4 + 8, 14.7 + 8))
    with pytest.raises(FitError, match="pane"):
        Enclosure(contents=[DisplayModule()], style=PrintedShell(lid=1.5, pane=1.0))


# -- rack chassis ---------------------------------------------------------------


def test_rack_chassis_puts_ports_on_the_front():
    case = Enclosure(
        contents=[RaspberryPi(), ArduinoUno()],
        style=RackShell(),
        panel_parts=[("auto", "iec-c14")],
    )
    assert _clean(case) == []
    assert case.style.chosen_units == 1
    assert case.outer_size[0] == pytest.approx(482.6)
    assert len(case.group("rack")) == 4
    walls = {o.opening.name: o.wall for o in case.fit.openings if not o.opening.panel}
    # every cable connector comes in through the front panel
    assert {w for n, w in walls.items() if n.startswith("port_J-")} == {"-y"}
    # the Uno's reset button (electronics also exports it as a ConnectorPort
    # on its actuator) gets one opening, its lid button feature
    names = [o.opening.name for o in case.fit.openings]
    assert "port_SW-RST" not in names and names.count("feature_SW-RST") == 1


def test_rack_too_narrow():
    with pytest.raises(FitError, match="rack tray"):
        Enclosure(
            contents=[RaspberryPi() for _ in range(5)], style=RackShell(width="10in")
        )


# -- DIN housing -----------------------------------------------------------------


@pytest.mark.parametrize("modules", [1, 2, 4])
def test_din_housing_width_and_rail(modules):
    h = DinHousing(modules=modules)
    lo, hi = _bounds(h)
    assert hi[0] - lo[0] == pytest.approx(modules * 17.5 - 0.5)
    assert hi[1] - lo[1] == pytest.approx(90.0)
    asm = Assembly()
    rail = DinRail(length=200)
    asm.ground(rail)
    asm.connect(h.interface("din"), rail.interface("front"))
    assert _clean(asm) == []


def test_din_housing_too_many_terminals():
    with pytest.raises(Exception, match="terminals"):
        DinHousing(modules=1, terminals=4)


# -- BOM, showcase ------------------------------------------------------------


def test_bom_counts_hardware():
    case = Enclosure(
        contents=[ArduinoUno()],
        style=PrintedShell(bosses="insert"),
        glands=[("auto", "M12")],
        headroom=8,
    )
    rows = {r["item"]: r for r in case.bom()}
    assert rows["Socket head cap screw DIN 912 M3 x 8"]["qty"] == 4
    assert rows["Heat-set insert M3"]["qty"] == 8
    assert any(r["category"] == "Cable glands" for r in rows.values())
    assert rows["enclosure base"]["process"].startswith("3D print")


@needs_maker("espressif")
def test_weather_station():
    ws = WeatherStation()
    assert _clean(ws) == []
    assert {"gland_1", "panel_part_1"} <= set(ws.parts)
    result = evaluate(
        {
            "item": "electronics.enclosures:WeatherStation",
            "inputs": {
                "board": "RaspberryPiPico",
                "sensor": "SHT31",
                "cell": "AA",
                "cells": 2,
            },
        }
    )
    assert result["ok"], result


def test_pi_hat_board_drills_the_hat_pattern():
    assert show_dag(PiHat())["DAG"]


# -- fidelity review fixes ------------------------------------------------------


def test_sheet_metal_lid_uses_clinch_nuts_and_checks_the_sheet():
    case = Enclosure(contents=[ArduinoUno()], style=SheetMetalShell())
    nuts = [k for k in case.parts if k.startswith("clinch_nut_")]
    assert len(nuts) == 4
    assert any(
        r["item"] == "Self-clinching nut S-M3-0" and r["qty"] == 4 for r in case.bom()
    )
    with pytest.raises(FitError, match="clinch nut"):
        Enclosure(contents=[ArduinoUno()], style=SheetMetalShell(wall=0.6))


def test_boards_without_holes_stand_on_edge_supports_in_metal():
    for style in (SheetMetalShell(), RackShell()):
        case = Enclosure(contents=[ESP32DevKit()], style=style)
        assert _clean(case) == []
        assert sum(k.startswith("support_") for k in case.parts) == 4


def test_rack_tray_blank_by_hand():
    style = RackShell()
    case = Enclosure(contents=[RaspberryPi()], style=style)
    W, D = case.fit.inner
    H, t = case.fit.ceiling, 1.5
    R = 2 * t
    ba = math.pi / 2 * (t + 0.44 * t)
    assert style.blanks["tray"][0] == pytest.approx(
        W + 2 * t - 2 * R + 2 * (H - R) + 2 * ba, abs=0.01
    )


@needs_maker("arduino")
def test_din_clip_has_clearance_and_a_sprung_latch():
    from cadbuildr.electronics.enclosures import BoardEnclosure

    case = BoardEnclosure(board="ArduinoUno", din=True)
    clip = case.base.din_clip
    assert clip["span"] == pytest.approx(35.4)
    assert clip["strain"] <= 0.02 + 1e-9
    assert DinHousing(modules=1).din_clip["strain"] <= 0.04 + 1e-9


def test_snap_hooks_are_cantilevers_within_strain():
    case = Enclosure(contents=[ESP32DevKit()], style=PrintedShell(closure="snap"))
    sn = case.style.snap
    assert sn["strain"] <= 0.02 + 1e-9
    assert sn["length"] >= 5 * case.style.lip_wall
    top = max(float(p.lo_hi[1][2]) for p in case.fit.placed)
    assert sn["z0"] >= top + 0.5  # beams clear the contents
    with pytest.raises(FitError, match="snap"):
        Enclosure(
            contents=[ESP32DevKit()], style=PrintedShell(closure="snap", wall=1.2)
        )


def test_din_rail_is_bent():
    rail = DinRail(length=100)
    lo, hi = _bounds(rail)
    assert hi[1] - lo[1] == pytest.approx(35.0)
    assert hi[2] - lo[2] == pytest.approx(7.5)


def test_rounded_corner_that_does_not_fit_fails():
    from cadbuildr.electronics.enclosures.features import plane, rounded_polygon
    from cadbuildr.foundation import Part

    with pytest.raises(FitError, match="does not fit"):
        rounded_polygon(
            plane(Part(), (0, 0, 0)), [(0, 0), (2, 0), (2, 2), (0, 2)], (0, 5.0, 0, 0)
        )
