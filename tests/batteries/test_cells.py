"""Cell catalogue against the published sources, designations,
named errors, manifest."""


import pytest

from cadbuildr.electronics.batteries import (
    CELLS,
    COIN,
    CYLINDRICAL,
    POUCH,
    POUCH_CELLS,
    PRIMARY,
    PRISMATIC,
    SLA,
    SOURCES,
    CoinCell,
    CylindricalCell,
    DesignationError,
    PouchCell,
    PrimaryCell,
    PrismaticCell,
    SLABlock,
    UnknownCellError,
    UnknownValueError,
    cylindrical_envelope,
    parse,
    pocket_envelope,
)
from cadbuildr.electronics.batteries.cells import all_sources_known
from cadbuildr.foundation import show_dag
from cadbuildr.foundation.library import get_manifest
from cadbuildr.foundation.library.evaluate import evaluate

# --------------------------------------------------------------------------- #
# Values, one per sourced row
# --------------------------------------------------------------------------- #

CYL_EXPECTED = {
    # sku: (d_max, l_max, mass_g)
    "Samsung INR18650-35E": (18.55, 65.25, 50.0),
    "Molicel P45B": (21.55, 70.15, 70.0),
    "LG INR21700-M50LT": (None, 70.60, 68.2),
    "A123 ANR26650M1B": (25.96, 65.15, 76.0),
    "Sanyo NCR20700B": (20.35, 70.3, 63.0),
    "Keeppower E260": (18.3, 48.7, 35.0),
    "Keeppower E260 protected": (18.7, 54.5, 37.0),
    "32700 LFP 6 Ah": (32.2, 70.5, 141.0),
    "Tesla 4680 (Model Y)": (None, 80.0, 355.0),
    "EVE INR46950": (None, 96.5, 420.0),
    "14500": (None, None, 21.0),
    "32650 LFP 5 Ah": (None, None, 137.0),
}


@pytest.mark.parametrize("sku,expected", list(CYL_EXPECTED.items()))
def test_cylindrical_rows(sku, expected):
    s = CYLINDRICAL[sku]
    assert (s.d_max, s.l_max, s.mass_g) == expected


def test_prismatic_rows():
    lf = PRISMATIC["EVE LF280K"]
    assert (lf.l, lf.t, lf.h, lf.h_body, lf.mass_g, lf.pole_cc) == (
        173.6,
        72.0,
        207.5,
        204.6,
        5220.0,
        123.0,
    )
    assert (lf.thread, lf.thread_depth, lf.torque_max) == ("M6", 6.0, 8.0)
    p = PRISMATIC["EVE LF304"]
    assert (p.l, p.t, p.h, p.h_body, p.pole_cc) == (
        173.70,
        71.70,
        207.20,
        204.40,
        123.00,
    )
    assert p.preload == (3000.0, 7000.0) and p.preload_max == 10000.0
    assert (p.swell_bol, p.swell_eol, p.press_max, p.torque_max) == (
        3000.0,
        30000.0,
        700.0,
        6.0,
    )
    m = PRISMATIC["EVE MB31"]
    assert (m.swell_eol, m.swell_soh, m.mass_g) == (50000.0, 0.70, 5600.0)
    assert (PRISMATIC["EVE LF105"].pole_cc, PRISMATIC["EVE LF105"].h_body) == (
        67.0,
        195.5,
    )
    c = PRISMATIC["CATL CB310"]
    assert (c.preload, c.swell_eol, c.h_body, c.pole_cc) == (
        (500.0, 5000.0),
        40000.0,
        None,
        None,
    )


def test_pouch_coin_primary_sla_rows():
    assert (
        POUCH["A123 AMP20M1HD-A"].t,
        POUCH["A123 AMP20M1HD-A"].w,
        POUCH["A123 AMP20M1HD-A"].l,
    ) == (7.25, 160.0, 227.0)
    assert POUCH["Kokam SLPB60216216"].mass_g == 620.0
    assert (POUCH["Kokam SLPB11543140H5"].t, POUCH["Kokam SLPB11543140H5"].l) == (
        11.5,
        142.0,
    )
    assert [(COIN[k].d, COIN[k].h) for k in ("CR2032", "CR2025", "CR2016", "LR44")] == [
        (20.0, 3.2),
        (20.0, 2.5),
        (20.0, 1.6),
        (11.60, 5.40),
    ]
    assert (PRIMARY["D"].d_max, PRIMARY["D"].l_max, PRIMARY["D"].mass_g) == (
        34.2,
        61.5,
        139.0,
    )
    assert (PRIMARY["9V"].w, PRIMARY["9V"].depth, PRIMARY["9V"].l_max) == (
        26.5,
        17.5,
        48.5,
    )
    assert "LR6" in PRIMARY["AA"].iec and "6LR61" in PRIMARY["9V"].iec
    assert (SLA["Yuasa NP12-12"].w, SLA["CSB GP1272 F2"].h_case) == (98.0, 94.3)


def test_every_row_cites_a_map_source():
    assert all_sources_known()
    assert len(SOURCES) == 150


# --------------------------------------------------------------------------- #
# Legacy sizes never below a sourced maximum
# --------------------------------------------------------------------------- #


def test_compat_cells_never_below_a_sourced_max():
    assert CELLS["21700"]["d"] >= 21.55  # #1
    assert CELLS["18650"]["l"] >= 65.25  # #2
    for size in ("18650", "21700", "26650", "AA", "AAA", "C"):
        d, ln = pocket_envelope(size)
        assert CELLS[size]["d"] >= d and CELLS[size]["l"] >= ln


def test_top_styles_18650():  # #2
    assert cylindrical_envelope("18650", "button")[1] == pytest.approx(65.25 + 2.0)
    assert CylindricalCell(cell="18650", top="protected").l == pytest.approx(69.75)
    with pytest.raises(UnknownValueError, match="18650"):
        cylindrical_envelope("21700", "button")


def test_prismatic_is_a_real_cell():  # #6
    cell = PrismaticCell(model="EVE LF280K")
    assert cell.size == (173.6, 72.0, 207.5)
    for n in ("terminal_neg", "terminal_pos", "face_-y", "face_+y", "bottom"):
        assert cell.interface(n) is not None


# --------------------------------------------------------------------------- #
# Unknown stays unknown
# --------------------------------------------------------------------------- #


def test_unknown_figures_raise_and_take_overrides():
    with pytest.raises(UnknownValueError, match="diameter="):
        CylindricalCell(cell="4680")
    assert CylindricalCell(cell="4680", diameter=46.0).l == 80.0
    with pytest.raises(UnknownValueError, match="body_height="):
        PrismaticCell(model="CATL CB310")
    with pytest.raises(UnknownValueError, match="tab_width="):
        PouchCell(model="503450", tab_length=10.0)
    with pytest.raises(UnknownCellError):
        CylindricalCell(cell="99999")


def test_pouch_swelling():
    p = PouchCell(model="Kokam SLPB60216216", end_of_life=True)
    assert p.size[2] == pytest.approx(6.5 * 1.10)


# --------------------------------------------------------------------------- #
# Designations
# --------------------------------------------------------------------------- #


def test_iec_designations():
    d = parse("ICR19/66")
    assert (d.shape, d.diameter, d.height, d.is_max) == (
        "cylindrical",
        19.0,
        66.0,
        True,
    )
    p = parse("ICP9/35/48")
    assert (p.thickness, p.width, p.height) == (9.0, 35.0, 48.0)
    assert parse("2ICR19/66-3").series == 2 and parse("2ICR19/66-3").parallel == 3
    assert parse("IFR32/70").vendor_code


def test_trade_codes():
    assert (parse("18650").diameter, parse("18650").height, parse("18650").is_max) == (
        18.0,
        65.0,
        False,
    )
    assert (parse("503450").thickness, parse("503450").width) == (5.0, 34.0)
    lp = parse("LP803040")
    assert (lp.thickness, lp.width, lp.height) == (8.0, 30.0, 40.0)
    assert parse("4680").height == 80.0 and parse("46950").height == 95.0
    for bad in ("ICX19/66", "ICR19/66/70", "hello", "123"):
        with pytest.raises(DesignationError):
            parse(bad)


# --------------------------------------------------------------------------- #
# Parts build; library manifest
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "part",
    [CylindricalCell, PrismaticCell, PouchCell, CoinCell, PrimaryCell, SLABlock],
)
def test_parts_build(part):
    assert show_dag(part())["DAG"]


def test_manifest_and_eval():
    m = get_manifest("cadbuildr.electronics.batteries")
    assert {i["cls"] for i in m["items"]} >= {
        "CylindricalCell",
        "PrismaticCell",
        "PouchCell",
        "CoinCell",
        "PrimaryCell",
        "SLABlock",
    }
    assert m["toolbar"]["tab"] == "Batteries"
    r = evaluate(
        {"item": "electronics.batteries:CylindricalCell", "inputs": {"cell": "21700"}}
    )
    assert r["ok"], r


def test_legacy_pouch_table_kept():
    assert POUCH_CELLS["503450"]["v"] == 3.7 and "8565150" in POUCH_CELLS
