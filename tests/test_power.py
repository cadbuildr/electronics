"""Pack power hardware against the published sources."""

import pytest

from cadbuildr.electronics import (
    BMS_BOARDS,
    FUSES,
    POWER_CONNECTORS,
    BMSBoard,
    Fuse,
    PowerConnector,
    UnknownDimension,
    balance_header,
    connector_for,
    ring_terminal,
)
from cadbuildr.foundation import show_dag


def test_connector_rows():
    assert POWER_CONNECTORS["XT60"].body == (21.6, 15.7, 8.4)
    assert (POWER_CONNECTORS["XT30"].amps, POWER_CONNECTORS["XT90"].amps) == (
        15.0,
        40.0,
    )
    assert POWER_CONNECTORS["Anderson SB120"].amps == 130.0  # CSA, the lower rating
    assert connector_for(25) == "XT60" and connector_for(100) == "Anderson SB120"
    with pytest.raises(UnknownDimension):
        PowerConnector(name="Anderson SB50")


def test_ring_terminals():
    assert ring_terminal(16, "#10") == "blue #10"
    with pytest.raises(UnknownDimension, match="metric"):
        ring_terminal(12, "M6")


def test_fuses():
    assert FUSES["MIDI"].dims == (41.0, 12.0, 8.3) and FUSES["MIDI"].stud == "M5"
    assert FUSES["MEGA"].dims == (29.2, 19.0, 10.7)
    assert FUSES["Class T JLLN200"].dims == (61.9, 27.0)
    for unknown in ("ATO", "MAXI", "ANL"):
        with pytest.raises(UnknownDimension):
            Fuse(name=unknown)


def test_bms_and_balance_header():
    assert (
        BMS_BOARDS["JK B2A24S20P"].l,
        BMS_BOARDS["JK B2A24S20P"].w,
        BMS_BOARDS["JK B2A24S20P"].h,
    ) == (162.0, 102.0, 20.4)
    widths = {s: balance_header(s)._width for s in (2, 3, 4, 6, 7, 8)}
    assert widths == pytest.approx(
        {2: 9.9, 3: 12.4, 4: 14.9, 6: 19.9, 7: 22.4, 8: 24.9}
    )
    assert balance_header(4).positions == 5
    with pytest.raises(UnknownDimension):
        balance_header(12)


@pytest.mark.parametrize("p", [PowerConnector, Fuse, BMSBoard])
def test_builds(p):
    assert show_dag(p())["DAG"]
