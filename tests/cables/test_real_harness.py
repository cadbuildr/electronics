"""Cables as bought parts: separate wires, sleeves, ties, given routes."""

import math

import numpy as np
import pytest

from cadbuildr.electronics.cables import (
    CableError,
    CableTie,
    End,
    Harness,
    Laid,
    Tie,
    TieMount,
    bundle_diameter,
    bundle_section,
    section,
    sleeve_for,
    wired,
)
from cadbuildr.electronics.cables.strands import lay_offsets, strand_points

X, Z = (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)


def _lead():
    h = Harness("WH-020 HARNESS, LEAD")
    h.run(
        "BUS",
        "feetech-5264-lead",
        End(((0, 0, 0), Z, X), connector="feetech-3p"),
        End(((70, 0, 0), Z, X), connector="feetech-3p"),
        via=[(15, 0, 35), (55, 0, 35)],
        bend_radius=8,
    )
    return h


def _walk(c):
    yield c
    for ch in getattr(c, "components", None) or []:
        yield from _walk(ch)


def _count(top, word):
    """Parts by name: an assembly keeps converted copies, not the classes."""
    names = [getattr(c, "name", None) for c in _walk(top)]
    return sum(word in n.value for n in names if n is not None)


def test_a_servo_lead_is_three_wires_and_two_plugs():
    top = _lead().build()
    assert _count(top, ", WIRE ") == 3
    assert _count(top, " CONNECTOR, BUS") == 2


def test_each_wire_lands_on_its_own_pin():
    line = [(0, 0, z) for z in range(0, 61, 2)]
    off = lay_offsets("flat", [1.45] * 3)
    wires = strand_points(line, off, x0=X, x1=X, pitch0=2.5, pitch1=2.5)
    for end in (0, -1):
        assert [w[end][0] for w in wires] == pytest.approx([-2.5, 0.0, 2.5])
    middle = [w[len(line) // 2][0] for w in wires]
    assert middle == pytest.approx([-1.45, 0.0, 1.45])  # touching, not overlapping


@pytest.mark.parametrize("lay,n", [("flat", 4), ("twist", 2), ("twist", 3)])
def test_wires_never_overlap(lay, n):
    line = [(0.0, 0.0, float(z)) for z in range(0, 80)]
    twist = 30.0 if lay == "twist" else 0.0
    wires = strand_points(line, lay_offsets(lay, [1.8] * n), x0=X, x1=X, twist=twist)
    for a in range(n):
        for b in range(a + 1, n):
            gap = min(math.dist(p, q) for p, q in zip(wires[a], wires[b]))
            assert gap >= 1.8 - 1e-6


def test_a_ready_made_lead_brings_its_plugs():
    pns = {r["part_number"] for r in _lead().bom_rows()}
    assert any(p.startswith("FT-5264-3P-") for p in pns)
    assert not pns & {"50-37-5033", "5263"}


def test_sources_name_the_cable_once():
    src = _lead().sources()
    assert len(src) == 1
    assert next(iter(src.values())).part_number.startswith("FT-5264-3P-")


def test_sleeve_fits_the_bundle_and_grips_it():
    for d in (3.0, 6.0, 8.0, 11.0, 14.0):
        s = sleeve_for(d)
        assert s.min_d <= d < s.max_d
    assert sleeve_for(8.0).part_number == "PTN0.25BK"
    with pytest.raises(CableError):
        sleeve_for(30.0)


def test_a_bundle_bends_like_its_stiffest_cable():
    members = ["feetech-5264-lead", "silicone-2c-awg20", "hookup-2c-awg28"]
    b = bundle_section("TRUNK", members)
    assert b.od > max(wired(m).size for m in members)
    assert b.min_bend_radius(True) == pytest.approx(
        max(wired(m).min_bend_radius(True) for m in members), abs=0.02
    )
    assert bundle_diameter([2.0]) == 2.0


def test_ties_refuse_a_bundle_they_cannot_close_on():
    CableTie(6.0)
    for d in (1.0, 25.0):
        with pytest.raises(CableError):
            CableTie(d)
    CableTie(10.0, stretch=5.0)
    for d, stretch in ((20.0, 5.0), (6.0, -1.0)):
        with pytest.raises(CableError):
            CableTie(d, stretch=stretch)


def test_a_stretched_tie_is_longer_by_its_straight_sides():
    castiron = pytest.importorskip("castiron")

    def height(tie):
        ys = [y for m in castiron.compile_meshes(tie) for y in np.reshape(m["vertices"], (-1, 3))[:, 1]]
        return max(ys) - min(ys)

    assert height(CableTie(10.0, stretch=5.0)) - height(CableTie(10.0)) == pytest.approx(5.0, abs=0.02)


def test_a_laid_sleeved_trunk_with_a_tie_follows_its_links():
    h = Harness("WH-021 HARNESS, TRUNK")
    a, b = [(0, 0, z) for z in range(0, 41, 5)], [(0, 0, z) for z in range(40, 101, 5)]
    r = h.run(
        "NECK",
        bundle_section("NECK", ["feetech-5264-lead", "silicone-2c-awg20"]),
        End(((0, 0, 0), Z), connector=None, link="base"),
        End(((0, 0, 100), (0, 0, -1)), connector=None, link="head"),
        laid=Laid([("base", "base", a), ("base", "head", b)]),
        braid=True,
    )
    h.ties.append(Tie((0, 0, 20), Z, r.section.od, "base", wall=(0, -1, 0)))
    assert r.length == pytest.approx(100.0)
    assert not h.findings()
    top = h.build()
    assert _count(top, "HEAT SHRINK, NECK") == 2
    assert _count(top, " SLEEVE, NECK") == 2  # one piece per link
    assert _count(top, "TIE MOUNT") == 1
    base = [type(p) for p in h.link_parts("base")]
    assert CableTie in base and TieMount in base
    assert CableTie not in [type(p) for p in h.link_parts("head")]
    pns = {r["part_number"]: r["qty"] for r in h.bom_rows()}
    assert pns["PLT1M-C0"] == 1 and pns["ABM1M-A-C0"] == 1


def test_a_run_through_a_bundle_is_one_cable_with_a_gap():
    h = Harness("WH-022 HARNESS, THROUGH", wires=True)
    h.run(
        "NECK",
        bundle_section("NECK", ["silicone-2c-awg20", "hookup-2c-awg28"]),
        End(((0, 0, 20), Z), connector=None),
        End(((0, 0, 80), (0, 0, -1)), connector=None),
        braid=True,
    )
    r = h.run(
        "FOOT",
        "hookup-2c-awg28",
        End(((0, 0, 0), Z), connector=None),
        End(((0, 0, 100), (0, 0, -1)), connector=None),
        laid=Laid(
            [
                (None, None, [(0, 0, 0), (0, 0, 20)]),
                (None, None, [(0, 0, 80), (0, 0, 100)]),
            ]
        ),
        inside=("NECK",),
    )
    assert r.length == pytest.approx(100.0)  # both ends and the sleeved middle
    top = h.build()
    assert _count(top, "WIRE 1") == 2  # drawn on each side of the sleeve only


def test_a_jacketed_cable_may_turn_onto_its_plugs_width_axis():
    """The second link's piece starts along the first plug's x axis."""
    from cadbuildr.electronics.cables.harness import _width_at

    h = Harness("WH-9 HARNESS, TURN")
    r = h.run(
        "USB",
        "usb-micro-cable",
        End(((0, 0, 0), (0, 0, 1)), connector=None, link="a"),
        End(((60, 0, 40), (-1, 0, 0)), connector=None, link="b"),
        laid=Laid(
            [
                ("a", None, [(0, 0, 0), (0, 0, 20), (3, 0, 33), (15, 0, 40)]),
                ("b", None, [(15, 0, 40), (60, 0, 40)]),
            ]
        ),
    )
    r._res().width_axis = (1.0, 0.0, 0.0)
    w = _width_at(r._res(), 1)
    assert abs(w[0]) < 0.05 and abs(w[2]) > 0.95
    assert h.link_parts("b")


def test_wires_are_opt_in():
    """Without ``wires=True`` a catalogue cable stays one plain round body."""
    for wires, n in ((False, 0), (True, 2)):
        h = Harness("WH-023 HARNESS, PAIR", wires=wires)
        ends = [End(((x, 0, 0), Z), connector="jst-ph-2") for x in (0, 60)]
        r = h.run("PWR", "silicone-2c-awg20", *ends, via=[(15, 0, 40), (45, 0, 40)])
        assert _count(h.build(), ", WIRE ") == n
        same = r.section == section("silicone-2c-awg20")
        assert same is not wires


def test_wired_leaves_jacketed_and_own_sections_alone():
    assert wired("usb-c-cable") == section("usb-c-cable")
    assert wired("feetech-5264-lead") == section("feetech-5264-lead")
    assert wired(wired("hookup-4c-awg26")) == wired("hookup-4c-awg26")


def test_a_wire_gets_only_the_points_its_shape_needs(monkeypatch):
    """The kernel draws the same number of facets between every two points."""
    from cadbuildr.electronics.cables import parts

    seen = []
    real = parts.Spline3D
    monkeypatch.setattr(
        parts, "Spline3D", lambda points, **kw: seen.append(points) or real(points=points, **kw)
    )
    line = [(20 * math.cos(t / 60), 20 * math.sin(t / 60), 0.1 * t) for t in range(120)]
    parts.CableWire(line, 1.2, "#111111")
    assert 3 <= len(seen[0]) < 40
