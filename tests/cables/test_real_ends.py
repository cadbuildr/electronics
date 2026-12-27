"""Every wire ends in something: a connector, a housing, a joint, a ferrule or a splice."""

import math

import pytest

from cadbuildr.electronics.cables import CableError, End, Harness, Laid, Tie
from cadbuildr.electronics.cables.harness import _strands

Z = (0, 0, 1)


def _parts(h):
    return [p.name.value for p in h.link_parts(None)]


def _codes(h):
    return {f.code for f in h.findings()}


def test_a_wire_that_just_stops_is_an_error_when_strict():
    def made(**kw):
        h = Harness("WH-1", wires=True, **kw)
        h.run(
            "A",
            "hookup-2c-awg28",
            End(((0, 0, 0), Z), connector=None),
            End(((0, 0, 80), (0, 0, -1)), connector=None),
        )
        return h

    found = [f for f in made(strict=True).findings() if f.code == "CBL-006"]
    assert len(found) == 2 and all(f.severity == "error" for f in found)
    assert made(strict=True).cable_rows()[0]["from_connector"] == "bare"
    assert made().findings() == []
    assert made().cable_rows()[0]["from_connector"] == "solder"


@pytest.mark.parametrize(
    "finish, part", [("solder", "SOLDER"), ("ferrule", "FERRULE"), ("splice", "SPLICE")]
)
def test_a_finished_end_is_drawn_and_bought(finish, part):
    h = Harness("WH-1", wires=True, strict=True)
    h.run(
        "A",
        "hookup-2c-awg28",
        End(((0, 0, 0), Z), connector=None, finish=finish),
        End(((0, 0, 80), (0, 0, -1)), connector=None, finish="attached"),
    )
    assert "CBL-006" not in _codes(h)
    assert sum(part in n for n in _parts(h)) == (1 if finish == "splice" else 2)
    bought = {r["part_number"] for r in h.bom_rows()}
    assert ("FERRULE" if finish == "ferrule" else "HEAT-SHRINK-2:1") in bought


def test_unknown_finish():
    with pytest.raises(CableError, match="solder"):
        End(((0, 0, 0), Z), connector=None, finish="taped")


def _pi(*pins):
    h = Harness("WH-1", wires=True, strict=True)
    j8 = h.housing("PI GPIO", "dupont-2x20", ((0, 0, 0), Z, (1, 0, 0)))
    for k, p in enumerate(pins):
        h.run(
            f"R{k}",
            "hookup-2c-awg28",
            j8.end(p),
            End(((10 * k, 40, 60), (0, 0, -1)), connector=None, finish="solder"),
        )
    return h, j8


def test_cables_share_one_housing_and_every_wire_has_its_pin():
    h, j8 = _pi((1, 6), (40, 39))
    assert not _codes(h) & {"CBL-006", "CBL-007"}
    assert sum("DUPONT-2X20 CONNECTOR" in n for n in _parts(h)) == 1
    assert [tuple(round(c, 2) for c in p) for p in j8.cavities((1, 2, 40))] == [
        (-24.13, -1.27, 14.0),
        (-24.13, 1.27, 14.0),
        (24.13, 1.27, 14.0),
    ]
    from cadbuildr.electronics.cables.harness import _strands

    r = h["R0"]
    wires = _strands(r, [p for _, p in r._res().pieces])[0]
    for wire, pin in zip(wires, j8.cavities((1, 6))):
        assert wire[0] == pytest.approx(pin)
        assert math.dist(wire[-1], (0, 40, 60)) < 2.0  # and it gets to the other end
    assert {c["part_number"]: c["qty"] for c in h.crimp_rows()} == {"DUPONT-F-CRIMP": 4}
    assert h.cable_rows()[0]["from_connector"] == "dupont-2x20"


def test_two_wires_share_a_contact_but_not_three():
    assert "CBL-007" not in _codes(_pi((1, 6), (3, 6))[0])
    assert "CBL-007" in _codes(_pi((1, 6), (3, 6), (5, 6))[0])


def test_housing_refuses_a_pin_it_does_not_have():
    with pytest.raises(CableError, match="no pin"):
        _pi((1, 41))


def test_ties_mounts_and_joints_pass_the_bom_contract():
    bom = pytest.importorskip("cadbuildr.bom")
    from cadbuildr.foundation import Assembly

    from cadbuildr.electronics.cables import Tie

    h, _ = _pi((1, 6))
    h.ties.append(Tie((0, 30, 50), (0, 0, 1), 3.0, None, (0, 1, 0)))
    asm = Assembly()
    h.build(asm)
    bom.build_bom(asm)


def _laid(end_point, **kw):
    bus = Harness("h", wires=True, strict=True)
    line = [(0, 0, float(z)) for z in range(0, 61, 3)]
    line[-1] = end_point
    bus.run(
        "R",
        "sg90-lead",
        End(((0, 0, 0), (0, 0, 1)), connector=None, finish="attached"),
        End(((0, 0, 60), (0, 0, -1), (1, 0, 0)), connector=None, finish="solder", **kw),
        laid=Laid([(None, None, line)]),
    )
    return bus


def test_a_route_that_stops_short_of_its_end_is_an_error():
    assert not _laid((0, 0, 60)).findings()
    (found,) = [f for f in _laid((0, 0, 58.5 - 8)).findings() if f.code == "CBL-006"]
    assert found.severity == "error" and "stops 9.5 mm" in found.message


def test_soldered_wires_land_on_the_pads_they_name():
    run = _laid((0, 0, 60), pitch=2.54, pins=(2, 1, 4))["R"]
    ends = [w[-1] for w in _strands(run, [p for _, p in run._res().pieces])[-1]]
    mid = 7 / 3
    for (x, _, _), pad in zip(ends, (2, 1, 4)):
        assert x == pytest.approx((pad - mid) * 2.54, abs=1e-6)


def test_a_tie_with_no_cable_in_it_is_an_error():
    bus = _laid((0, 0, 60))
    bus.ties = [Tie((0, 0, 30), Z, 3.0)]
    assert not bus.findings()
    bus.ties = [Tie((9, 0, 30), Z, 3.0)]
    assert [(f.code, f.severity) for f in bus.findings()] == [("CBL-008", "error")]


def test_a_tight_bend_on_a_laid_route_is_a_warning():
    bus = Harness("h", wires=True, strict=True)
    arc = [
        (2 - 2 * math.cos(a), 0, 20 + 2 * math.sin(a))
        for a in [math.pi * k / 12 for k in range(13)]
    ]
    line = (
        [(0, 0, z) for z in range(0, 20, 2)]
        + arc
        + [(4, 0, z) for z in range(18, -1, -2)]
    )
    bare = dict(connector=None, finish="attached")
    bus.run(
        "R",
        "sg90-lead",
        End((line[0], Z), **bare),
        End((line[-1], Z), **bare),
        laid=Laid([(None, None, line)]),
    )
    assert [(f.code, f.severity) for f in bus.findings()] == [("CBL-001", "warn")]
