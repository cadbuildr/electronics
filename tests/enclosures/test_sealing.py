"""Sealing and venting."""

import math

import pytest

from cadbuildr.electronics.batteries.errors import UnknownValueError
from cadbuildr.electronics.enclosures import (
    DEGASSING_VENTS,
    GLANDS,
    MEMBRANE_VENTS,
    CableGland,
    Enclosure,
    FitError,
    MembraneVent,
    PrintedShell,
    gland_for,
    parse_ip,
)
from cadbuildr.electronics.enclosures.features import (
    GASKET_CORDS,
    gasket_gland,
    gasket_wall,
)
from cadbuildr.stdlib.standards.seals import ISO3601_SECTIONS, gland
from maker_boards import maker_board

ESP32DevKit = maker_board("espressif", "ESP32DevKit")


def _codes(case, severity=None):
    return sorted(
        {
            i["code"]
            for i in case.check()
            if severity is None or i["severity"] == severity
        }
    )


# -- gasket groove = stdlib face gland (#8) -----------------------------------


def test_gasket_groove_is_the_stdlib_face_gland():
    assert GASKET_CORDS == ISO3601_SECTIONS
    g = gasket_gland(1.78)
    assert g == gland(1.78, "face", squeeze=0.20, fill=0.70)
    # Global O-Ring static face, 1.78 mm row: depth 1.40-1.45 [S116]
    assert 1.40 <= g.depth <= 1.45
    assert gasket_wall(1.5) == pytest.approx(gasket_gland(1.5).width + 1.6)


def test_unstocked_cord_is_refused():
    with pytest.raises(FitError, match="ISO 3601"):
        gasket_gland(1.6)
    with pytest.raises(FitError, match="ISO 3601"):
        Enclosure(contents=[ESP32DevKit()], style=PrintedShell(gasket=1.6, wall=4.0))


# -- glands (#4) --------------------------------------------------------------


@pytest.mark.parametrize(
    "thread,cable,af,overall",
    [
        ("M12", (3.5, 7.0), 15.0, 30.0),
        ("M16", (4.5, 10.0), 19.0, 34.0),
        ("M20", (7.0, 13.0), 25.0, 37.0),
        ("M25", (10.0, 17.0), 30.0, 40.0),
    ],
)
def test_lapp_st_m_rows(thread, cable, af, overall):
    g = GLANDS[thread]  # Lapp SKINTOP ST-M [S110]
    assert g["cable"] == cable and g["af"] == af
    assert g["height"] + g["thread"] == pytest.approx(overall)


def test_pg_rows_and_unknown_pitch():
    assert GLANDS["PG13.5"]["hole"] == 20.6 and GLANDS["PG16"]["hole"] == 22.7
    assert GLANDS["PG13.5"]["cable"] == (6.0, 12.0) and GLANDS["PG16"]["cable"] == (
        10.0,
        14.0,
    )
    assert GLANDS["PG13.5"]["p"] is None and GLANDS["PG16"]["p"] is None
    with pytest.raises(UnknownValueError):
        CableGland(thread="PG16")  # body unknown
    g = CableGland(
        thread="PG16", af=27.0, cap=26.0, height=24.0, hex=5.0
    )  # your datasheet
    assert g.thread_diameters == (22.5, None)


def test_m25_hole_is_unknown():
    assert GLANDS["M25"]["hole"] is None
    with pytest.raises(UnknownValueError, match="wall hole"):
        Enclosure(
            contents=[ESP32DevKit()],
            style=PrintedShell(wall=3.0),
            glands=[("+x", "M25")],
            min_inner=(80, 60, 50),
        )


def test_gland_for_cable_od():
    assert gland_for(6.0) == "M12"
    assert gland_for(9.0) == "M16"
    assert gland_for(12.5) == "M20"
    assert gland_for(5.5, series="pg") == "PG7"
    with pytest.raises(FitError, match="no metric gland"):
        gland_for(30.0)


def test_cable_od_checked_against_the_clamp_range():
    def case(od):
        return Enclosure(
            contents=[ESP32DevKit()],
            style=PrintedShell(wall=3.0),
            glands=[("+x", "M16", od)],
            min_inner=(80, 60, 40),
        )

    assert "seal.gland_cable_od" not in _codes(case(6.0))
    bad = [i for i in case(12.0).check() if i["code"] == "seal.gland_cable_od"]
    assert bad[0]["severity"] == "error" and "M20" in bad[0]["fix"]
    assert [
        i["severity"] for i in case(None).check() if i["code"] == "seal.gland_cable_od"
    ] == ["info"]


# -- vents --------------------------------------------------------------------


def test_gore_polyvent_rows():
    assert MEMBRANE_VENTS["M6"]["hole"] == 6.2 and MEMBRANE_VENTS["M6"]["sw"] == 10.0
    m12 = MEMBRANE_VENTS["M12"]
    assert (m12["hole"], m12["sw"], m12["airflow"]) == (12.2, 16.0, 450.0)  # [S112]
    assert m12["envelope"] == (15.55, 17.0) and m12["oring"] == (10.0, 2.0)  # [S121]
    v = MembraneVent(size="M12")
    assert v.spec is m12
    with pytest.raises(UnknownValueError, match="envelope"):
        MembraneVent(size="M6")


def test_degassing_vent_needs_its_datasheet_hole():
    assert DEGASSING_VENTS["Gore MultiVent"]["opens_mbar"] == 50.0  # [S122]
    kw = dict(
        contents=[ESP32DevKit()], style=PrintedShell(wall=3.0), min_inner=(80, 60, 50)
    )
    with pytest.raises(UnknownValueError, match="datasheet"):
        Enclosure(degassing_vent=("-x", "Gore MultiVent"), **kw)
    case = Enclosure(degassing_vent=("-x", "Gore MultiVent", 16.0), **kw)
    assert "degassing_hole_1" in case.shell.parts


# -- ip intent + snap closure -----------------------------------------------


def test_parse_ip():
    assert parse_ip("IP67") == dict(code="IP67", solid=6, water=7)
    assert parse_ip("ipx7")["solid"] is None
    with pytest.raises(FitError):
        parse_ip("IP9")


def test_ip67_forbids_slot_vents_and_needs_gasket_and_membrane_vent():
    board = [ESP32DevKit()]
    with pytest.raises(FitError, match="mutually exclusive"):
        Enclosure(
            contents=board,
            style=PrintedShell(vents="slots", gasket=1.5, wall=3.8),
            membrane_vents=[("auto", "M12")],
            ip="IP67",
        )
    with pytest.raises(FitError, match="gasket"):
        Enclosure(
            contents=board,
            style=PrintedShell(wall=3.8),
            membrane_vents=[("auto", "M12")],
            ip="IP67",
        )
    with pytest.raises(FitError, match="membrane vent"):
        Enclosure(contents=board, style=PrintedShell(gasket=1.5, wall=3.8), ip="IP67")
    case = Enclosure(
        contents=board,
        style=PrintedShell(gasket=1.5, wall=3.8),
        membrane_vents=[("-x", "M12")],
        ip="IP67",
        min_inner=(70, 50, 30),
    )
    assert "vent_1" in case.parts
    assert _codes(case, "error") == []
    assert "seal.ipx7_not_ipx5" in _codes(case, "info")


def test_ipx5_needs_a_gasket_ip54_allows_vents():
    with pytest.raises(FitError, match="gasket"):
        Enclosure(contents=[ESP32DevKit()], style=PrintedShell(), ip="IPX5")
    case = Enclosure(
        contents=[ESP32DevKit()], style=PrintedShell(vents="hex"), ip="IP54"
    )
    assert {"seal.ip5x_vents", "seal.ipx4_openings"} <= set(_codes(case, "warning"))


def test_snap_closure_over_a_gasket_warns():
    snap = Enclosure(
        contents=[ESP32DevKit()],
        style=PrintedShell(closure="snap", gasket=1.5, wall=3.8),
    )
    assert "seal.snap_gasket_load" in _codes(snap, "warning")
    screws = Enclosure(
        contents=[ESP32DevKit()], style=PrintedShell(gasket=1.5, wall=3.8)
    )
    assert "seal.snap_gasket_load" not in _codes(screws)


def test_membrane_vent_sits_on_its_wall_hole():
    case = Enclosure(
        contents=[ESP32DevKit()],
        style=PrintedShell(gasket=1.5, wall=3.8),
        membrane_vents=[("-x", "M12")],
        ip="IP67",
        min_inner=(70, 50, 30),
    )
    assert _codes(case, "error") == []  # the VentSeat / VentHole loop closes
    hole = case.shell.parts["vent_hole_1"]
    assert hole.spec.size == "M12"
    assert math.isclose(float(hole.spec.wall), 3.8)
