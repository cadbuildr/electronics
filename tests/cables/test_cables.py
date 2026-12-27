"""cadbuildr.electronics.cables: catalog, routing maths, harness checks
(CBL-001..005), wiring tables, BOM integration and the robot hooks."""

from __future__ import annotations

import csv
import io
import math
import sys
from pathlib import Path as FsPath

import pytest
from cadbuildr.foundation import Assembly

from cadbuildr.electronics import PCB, BarrelJack, JSTConnector, PinHeader
from cadbuildr.electronics.cables import (
    PLUG_KINDS,
    SECTIONS,
    CableBody,
    CableWire,
    CablePlug,
    End,
    Harness,
    MateError,
    RouteError,
    ServiceLoop,
    Tie,
    UnknownConnector,
    UnknownSection,
    Via,
    awg_diameter,
    custom_round,
    fillet,
    plug,
    section,
)
from cadbuildr.electronics.cables.route import hard_bends, loop_points, polyline_length

EXAMPLES = FsPath(__file__).resolve().parents[2] / "examples"


def _x(p):  # tuple end at p, cable leaving along +x
    return (p, (1.0, 0.0, 0.0))


# ------------------------------------------------------------------ catalog
def test_awg_diameter_matches_the_standard_table():
    assert awg_diameter(24) == pytest.approx(0.511, abs=0.002)
    assert awg_diameter(18) == pytest.approx(1.024, abs=0.003)


def test_sections_and_unknown_section():
    s = section("servo-3c-awg24")
    assert s.conductors == 3 and s.shape == "round"
    assert s.min_bend_radius(moving=True) > s.min_bend_radius(moving=False)
    ffc = section("ffc-15-1.0")
    assert ffc.shape == "flat" and ffc.width > ffc.thickness
    assert set(SECTIONS) >= {"silicone-2c-awg20", "usb-c-cable", "ffc-22-0.5"}
    with pytest.raises(UnknownSection):
        section("garden-hose")
    c = custom_round("MY-CABLE", od=4.0, conductors=2)
    assert c.od == 4.0


@pytest.mark.parametrize(
    "kind,pins",
    [
        ("jst-ph-4", 4),
        ("jst-xh-2", 2),
        ("dupont-6", 6),
        ("feetech-3p", 3),
        ("jst-eh-3", 3),
        ("dupont-m-2", 2),
        ("ffc-15-1.0", 15),
        ("xt30", 2),
    ],
)
def test_plug_kinds(kind, pins):
    spec = plug(kind)
    assert spec.pins == pins
    assert spec.width > 0 and spec.depth > 0


def test_plug_vocabulary_and_unknown_connector():
    assert {"feetech-3p", "xt30", "usb-c", "barrel-5.5x2.1"} <= set(PLUG_KINDS)
    assert plug("dupont-4").mates == "header"
    assert plug("ffc-22-0.5").moulded
    with pytest.raises(UnknownConnector):
        plug("rj11")


# -------------------------------------------------------------------- route
def test_fillet_keeps_corners_at_radius_and_shortens_the_polyline():
    pts = [(0, 0, 0), (50, 0, 0), (50, 50, 0)]
    path = fillet(pts, 10.0)
    assert len(path.bends) == 1 and path.bends[0].radius == pytest.approx(10.0)
    # 90 deg corner: 2r cut, quarter circle added
    assert path.length == pytest.approx(100 - 20 + math.pi * 10 / 2, rel=1e-6)
    assert path.min_radius == pytest.approx(10.0)


def test_fillet_shares_a_short_straight_between_two_corners():
    path = fillet([(0, 0, 0), (10, 0, 0), (10, 4, 0), (20, 4, 0)], 10.0)
    assert path.min_radius < 10.0  # tangents clipped to the 4 mm straight
    assert path.length < polyline_length(
        [(0, 0, 0), (10, 0, 0), (10, 4, 0), (20, 4, 0)]
    )


def test_fillet_collinear_points_and_u_turn():
    assert fillet([(0, 0, 0), (5, 0, 0), (10, 0, 0)], 3.0).bends == ()
    with pytest.raises(RouteError):
        fillet([(0, 0, 0), (10, 0, 0), (0, 0, 0.0)], 3.0)


@pytest.mark.parametrize("extra", [5.0, 30.0, 120.0])
def test_loop_points_add_exactly_the_extra(extra):
    a, b = (0.0, 0.0, 0.0), (40.0, 0.0, 0.0)
    qs = loop_points(a, b, extra, (0.0, 0.0, 1.0))
    assert polyline_length([a, *qs, b]) == pytest.approx(40.0 + extra, rel=1e-2)
    assert max(q[2] for q in qs) > 0  # bulges toward +z


def test_hard_bends_flags_an_in_plane_flat_bend():
    pts = [(0, 0, 0), (20, 0, 0), (20, 20, 0)]
    assert hard_bends(pts, (0, 1, 0))  # width in the bend plane: hard way
    assert not hard_bends(pts, (0, 0, 1))  # width along the bend axis: fine


# ------------------------------------------------------------------ harness
def _simple(section_name="silicone-2c-awg20", **kw):
    h = Harness("WH-001 HARNESS, TEST")
    h.run(
        "R1",
        section_name,
        start=End(_x((0, 0, 0)), connector=None, finish="solder"),
        end=End(((100, 40, 0), (-1, 0, 0)), connector=None, finish="solder"),
        **kw,
    )
    return h


def test_cut_length_adds_terminations_and_slack_rounded_to_5mm():
    h = _simple(via=[(50, 0, 0), (50, 40, 0)])
    r = h["R1"]
    h.resolve(None)
    assert r.length > 100
    assert r.cut_length % 5 == 0 and r.cut_length >= r.length
    assert h.findings() == []


def test_cbl001_bend_tighter_than_the_section_allows():
    h = _simple(via=[(50, 0, 0), (50, 40, 0)], bend_radius=1.0)
    codes = {f.code for f in h.findings()}
    assert "CBL-001" in codes


def test_cbl003_assembly_cable_longer_than_its_longest_stock():
    h = Harness("WH-002 HARNESS, USB")
    h.run(
        "USB",
        "usb-c-cable",
        start=End(_x((0, 0, 0)), connector=None, finish="solder"),
        end=End(((5000, 0, 0), (-1, 0, 0)), connector=None, finish="solder"),
    )
    assert "CBL-003" in {f.code for f in h.findings()}


def test_cbl004_crossing_links_without_a_service_loop():
    h = Harness("WH-003 HARNESS, ARM")
    h.run(
        "R",
        "servo-3c-awg24",
        start=End(_x((0, 0, 0)), connector=None, finish="solder", link="base"),
        end=End(((100, 0, 0), (-1, 0, 0)), connector=None, finish="solder", link="arm"),
    )
    assert "CBL-004" in {f.code for f in h.findings()}


def test_cbl005_flat_cable_bent_the_hard_way():
    h = Harness("WH-004 HARNESS, CAMERA")
    h.run(
        "CAM",
        "ffc-15-1.0",
        start=End(((0, 0, 0), (1, 0, 0), (0, 1, 0)), connector=None, finish="solder"),
        end=End(((60, 60, 0), (0, -1, 0)), connector=None, finish="solder"),
        via=[(60, 0, 0)],
    )
    assert "CBL-005" in {f.code for f in h.findings()}


def test_flat_cable_bent_about_its_width_is_fine():
    h = Harness("WH-005 HARNESS, CAMERA")
    h.run(
        "CAM",
        "ffc-15-1.0",
        start=End(((0, 0, 0), (1, 0, 0), (0, 1, 0)), connector=None, finish="solder"),
        end=End(((60, 0, 60), (0, 0, -1)), connector=None, finish="solder"),
        via=[(60, 0, 0)],
    )
    assert "CBL-005" not in {f.code for f in h.findings()}


# -------------------------------------------------------- ports and mating
def test_plug_is_read_from_a_pcb_port_and_mismatch_raises():
    board = PCB(40.0, 30.0, name="T-001 PCB, TEST")
    board.place(BarrelJack("2.1"), ref="J1", x=0.0, y=0.0)
    board.place(JSTConnector("PH", 3), ref="J2", x=10.0, y=5.0)
    asm = Assembly()
    asm.add_component(board)
    h = Harness("WH-006 HARNESS, POWER")
    h.run(
        "P",
        "silicone-2c-awg20",
        start=End(_x((-60, 0, 5)), connector=None, finish="solder"),
        end=End(board.port("J1")),
    )
    h.resolve(asm)
    assert h["P"]._res().plugs[1].kind == "barrel-5.5x2.1"
    bad = Harness("WH-007 HARNESS, BAD")
    bad.run(
        "P",
        "silicone-2c-awg20",
        start=End(_x((-60, 0, 5)), connector=None, finish="solder"),
        end=End(board.port("J2"), connector="xt30"),
    )
    with pytest.raises(MateError):
        bad.resolve(asm)


def test_dupont_plug_on_a_pin_header():
    hdr = PinHeader(rows=1, positions=4)
    asm = Assembly()
    asm.add_component(hdr, at=(0.0, 0.0, 0.0))
    pins = next(i for i in hdr.interfaces if i.type.value == "HeaderPins")
    h = Harness("WH-008 HARNESS, SERIAL")
    h.run(
        "S",
        "hookup-4c-awg26",
        start=End(_x((-50, 0, 10)), connector=None, finish="solder"),
        end=End(pins),
    )
    h.resolve(asm)
    assert h["S"]._res().plugs[1].kind == "dupont-4"


def test_cable_plug_part_and_bom():
    p = CablePlug("jst-ph-3")
    info = p.__bom__()
    assert info["part_number"] == "PHR-3" and info["extra"]["crimps"] == 3
    assert CablePlug("ffc-15-1.0").__bom__() == {"exclude": True}


# ---------------------------------------------------------------- exports
def test_build_and_tables():
    h = _simple(via=[(50, 0, 0), (50, 40, 0)])
    asm = Assembly()
    top = h.build(asm)
    names = [c.name.value for c in _walk(top) if getattr(c, "name", None) is not None]
    assert sum(" CABLE, R1" in n for n in names) == 1
    assert any(n.endswith("CABLE ASSY, R1") for n in names)
    rows = list(csv.DictReader(io.StringIO(h.cables_csv())))
    assert rows[0]["run"] == "R1" and float(rows[0]["cut_mm"]) == h["R1"].cut_length
    cut = h.cut_list()
    assert cut[0]["section"] == "silicone-2c-awg20" and cut[0]["buy_m"] >= 0.5
    bom = h.bom_rows()
    assert any(
        b["part_number"] == section("silicone-2c-awg20").part_number for b in bom
    )


def test_write_creates_the_csv_files(tmp_path):
    h = _simple(via=[(50, 0, 0)])
    files = h.write(tmp_path)
    names = {FsPath(f).name for f in files}
    assert {"cables.csv", "connectors.csv", "cut_list.csv"} <= names


def test_cadbuildr_bom_cut_list_integration():
    bom = pytest.importorskip("cadbuildr.bom")
    h = _simple(via=[(50, 0, 0), (50, 40, 0)])
    asm = Assembly()
    h.build(asm)
    result = bom.build_bom(asm)
    text = repr(result)
    assert section("silicone-2c-awg20").part_number in text


def _walk(c):
    yield c
    for ch in getattr(c, "components", None) or []:
        yield from _walk(ch)


# -------------------------------------------------------------- robot side
class _Pose:
    def __init__(self, ang, pivot):
        self.a, self.p = ang, pivot
        c, s = math.cos(ang), math.sin(ang)
        self.R = [[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]

    def apply(self, q):
        c, s = math.cos(self.a), math.sin(self.a)
        x, y = q[0] - self.p[0], q[1] - self.p[1]
        return (self.p[0] + c * x - s * y, self.p[1] + s * x + c * y, q[2])


class _Joint:
    def __init__(self):
        self.name, self.parent, self.child = "j", "base", "arm"
        self.limits, self.kind = (-math.pi / 2, math.pi / 2), "revolute"


class _Robot:
    """Duck-typed robot: one revolute joint about z at the origin."""

    joints = [_Joint()]

    def parent_joint(self, link):
        return self.joints[0] if link == "arm" else None

    def fk(self, pose):
        a = pose.get("j", 0.0)
        return {"base": _Pose(0.0, (0, 0, 0)), "arm": _Pose(a, (0, 0, 0))}


def _arm_harness(extra):
    h = Harness("WH-010 HARNESS, ARM")
    h.run(
        "A",
        "servo-3c-awg24",
        start=End(
            ((-30, 0, 10), (0, 0, 1)), connector=None, finish="solder", link="base"
        ),
        end=End(((60, 0, 10), (0, 0, 1)), connector=None, finish="solder", link="arm"),
        via=[
            Via((-30, 0, 30), link="base"),
            ServiceLoop(extra, toward=(0, 0, 1)),
            Via((20, 0, 30), link="arm"),
        ],
    )
    return h


def test_reach_passes_with_enough_service_loop():
    h = _arm_harness(80.0)
    assert h.reach(_Robot()) == []
    assert h["A"].reach_margin > 0
    assert "CBL-004" not in {f.code for f in h.findings()}


def test_reach_fails_when_the_loop_is_too_small():
    h = _arm_harness(2.0)
    found = h.reach(_Robot())
    assert [f.code for f in found] == ["CBL-002"]


def test_link_parts_flexible_and_sources():
    h = _arm_harness(80.0)
    base, arm = h.link_parts("base"), h.link_parts("arm")
    assert base and arm
    assert not any(h.collide_part(n) for n in h.part_names())
    assert h.flexible()
    src = h.sources()
    assert any(getattr(v, "part_number", None) for v in src.values())


def test_posed_keeps_the_routed_length():
    h = _arm_harness(80.0)
    length = h["A"].length
    from cadbuildr.electronics.cables.harness import _posed_parts

    robot = _Robot()
    for deg in (0, 45, 90, -90):
        body = _posed_parts(h, h["A"], robot.fk({"j": math.radians(deg)}))[0]
        assert isinstance(body, CableBody)
        assert body.length == pytest.approx(length, abs=1.0)
    assert h.posed(robot, {"j": 1.0}).components  # one cable assembly per run


def test_posed_moves_the_ties_with_their_links():
    h, robot = _arm_harness(80.0), _Robot()
    links = [k for k in robot.fk({"j": 0.0})]
    h.ties = [Tie((10.0, 5.0, 0.0), (1.0, 0.0, 0.0), 3.0, link=k) for k in links]
    pose = {"j": math.radians(90)}
    tf = robot.fk(pose)
    ties = [
        c for c in h.posed(robot, pose).components if "CABLE TIE" in str(c.name.value)
    ]
    assert len(ties) == len(links)
    for tie, k in zip(ties, links):
        assert list(tie.frame.position) == pytest.approx(
            list(tf[k].apply((10.0, 5.0, 0.0))), abs=1e-6
        )


def test_faceted_wire_has_flat_sides():
    from cadbuildr.foundation import Polygon

    line = [(0.0, 0.0, 0.0), (10.0, 1.0, 0.0), (20.0, 0.0, 2.0), (30.0, 0.0, 0.0)]
    wire = CableWire(line, 1.2, "#c4231f", facets=6)
    sweep = wire.operations[-1]
    assert isinstance(sweep.profile, Polygon) and len(sweep.profile.lines) == 6
    assert not isinstance(CableWire(line, 1.2, "red").operations[-1].profile, Polygon)


def test_real_motion_robot_reach():
    pytest.importorskip("cadbuildr.motion")
    pytest.importorskip("cadbuildr.robotics")
    sys.path.insert(0, str(EXAMPLES))
    try:
        import servo_bus_harness as demo
    finally:
        sys.path.remove(str(EXAMPLES))
    out = demo.report()
    assert out.startswith("no CBL findings")
    assert demo.bus["BUS-1"].reach_margin > 0


def test_manifest_lists_the_cables_library():
    from cadbuildr.foundation.library import get_manifest

    m = get_manifest("cadbuildr.electronics.cables")
    assert "errors" not in m, m.get("errors")
    assert m["library"]["id"] == "electronics.cables"


def test_fpc_port_kinds_alias_the_ffc_plug():
    spec = plug("fpc-22")
    assert (
        spec.kind == "fpc-22" and spec.pins == 22 and spec.pitch == 0.5 and spec.moulded
    )
    assert plug("fpc-15").pitch == 1.0
    with pytest.raises(UnknownConnector):
        plug("fpc-30")


def test_bare_wire_port_takes_no_plug():
    from cadbuildr.electronics import ScrewTerminal

    board = PCB(30.0, 20.0, name="T-003 PCB, TERMINAL")
    board.place(ScrewTerminal(), ref="J1", x=0.0, y=0.0)
    asm = Assembly()
    asm.add_component(board)
    h = Harness("WH-009 HARNESS, POWER")
    h.run(
        "P",
        "silicone-2c-awg20",
        start=End(_x((-60, 0, 5)), connector=None, finish="solder"),
        end=End(board.port("J1")),
    )
    h.resolve(asm)
    assert h["P"]._res().plugs == (None, None)
    assert h.findings() == [] or all(f.code != "CBL-003" for f in h.findings())


def test_custom_section_reaches_the_bom_and_files(tmp_path):
    sec = custom_round("MY-4C-AWG22", conductors=4, od=3.8, unit_cost=1.2)
    h = Harness("WH-011 HARNESS, CUSTOM")
    h.run(
        "C",
        sec,
        start=End(_x((0, 0, 0)), connector=None, finish="solder"),
        end=End(((80, 0, 0), (-1, 0, 0)), connector=None, finish="solder"),
    )
    rows = h.bom_rows()
    line = next(r for r in rows if r["part_number"] == "MY-4C-AWG22")
    assert line["unit_usd"] == 1.2
    assert len(h.write(tmp_path)) >= 3


def test_ffc_fold_is_allowed_where_marked():
    def cam(fold):
        h = Harness("WH-012 HARNESS, CAMERA")
        h.run(
            "CAM",
            "ffc-22-0.5",
            start=End(
                ((0, 0, 0), (1, 0, 0), (0, 1, 0)), connector=None, finish="solder"
            ),
            end=End(((60, 47, 0), (0, -1, 0)), connector=None, finish="solder"),
            via=[Via((60, 0, 0), fold=fold)],
        )
        return h

    assert "CBL-005" in {f.code for f in cam(False).findings()}
    folded = cam(True)
    assert "CBL-005" not in {f.code for f in folded.findings()}
    assert folded.cable_rows()[0]["folds"] == 1


def test_a_jumper_wire_goes_into_a_servo_socket_and_brings_its_ends():
    from cadbuildr.foundation import Extrusion, Part, Point, Sketch, Square
    from cadbuildr.foundation import make_anchor

    from cadbuildr.electronics.interfaces import ConnectorPort

    servo = Part()
    sketch = Sketch(servo.xy())
    servo.add_operation(
        Extrusion(Square.from_center_and_side(Point(sketch, 0.0, 0.0), 20.0), end=-10.0)
    )
    servo.add_anchor(make_anchor("bus", (0.0, 0.0, 0.0)))
    port = servo.add_interface(
        ConnectorPort(kind="jst-eh-3", width=9.5, height=3.8), "bus"
    )
    assembly = Assembly()
    assembly.add_component(servo)
    harness = Harness("JUMPERS")
    free = End(
        ((0.0, 0.0, 180.0), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0)), connector="dupont-m-3"
    )
    harness.run("J1", "jumper-3c", End(port, connector="dupont-m-3"), free)
    harness.resolve(assembly)
    assert [row["part_number"] for row in harness.bom_rows()] == ["JUMPER-MM-3C-200MM"]
    assert harness.crimp_rows() == []


def test_step_down_module_has_its_four_ports():
    from cadbuildr.electronics import StepDownModule

    names = {i.anchor.name.value for i in StepDownModule().interfaces}
    assert {"port_J-IN", "port_J-OUT", "port_J-DC", "port_J-USB"} <= names


def _hinge_ribbon(**kw):
    from cadbuildr.electronics.cables import Section

    sec = Section(name="FLEX", shape="flat", conductors=20, description="flex",
                  part_number="FLEX", width=10.0, thickness=0.1, buy="assembly",
                  lengths=(200.0,), **kw)  # fmt: skip
    h = Harness("WH-013 HARNESS, HINGE")
    h.run(
        "R",
        sec,
        start=End(
            ((0, 40, 0), (0, -1, 0), (1, 0, 0)),
            connector=None,
            finish="attached",
            link="lid",
        ),
        end=End(
            ((50, -40, 0), (0, 1, 0), (1, 0, 0)),
            connector=None,
            finish="attached",
            link="tray",
        ),
        via=[
            Via((0, 0, 0), link="lid", axial=True),
            Via((50, 0, 0), link="tray", axial=True),
        ],
    )
    return h


def test_ribbon_is_a_tube_along_the_hinge_axis():
    h = _hinge_ribbon(rolled=(3.0, 2.0))
    paths = [p for _, p in h["R"]._res().pieces]
    assert [p.rolled for p in paths] == [False, True, True, False]
    assert h["R"].length == pytest.approx(130.0 - 2 * 1.5)  # flat ends on the tube
    assert h.findings() == []
    assert len(h._run_parts(h["R"], link="lid")) == 2
    h.build(Assembly())


def test_flat_axial_stretch_needs_a_rolled_size():
    with pytest.raises(RouteError):
        _hinge_ribbon().resolve()
    with pytest.raises(UnknownSection):
        _hinge_ribbon(rolled=(2.0, 3.0))


def test_solder_plug_fits_the_micro_usb_port():
    from cadbuildr.electronics import USBMicroB
    from cadbuildr.electronics.cables import PlugSpec, register_plug

    board = PCB(30.0, 20.0, name="T-004 PCB, USB")
    board.place(USBMicroB(), ref="J1", x=0.0, y=7.5)
    asm = Assembly()
    asm.ground(board)
    h = Harness("WH-014 HARNESS, USB")
    h.run(
        "P",
        "hookup-2c-awg28",
        start=End(board.port("J1"), connector="usb-micro-b-solder"),
        end=End(((40, 60, 3), (-1, 0, 0)), connector=None, finish="solder"),
        via=[(0, 60, 3)],
    )
    h.build(asm)
    assert "USB-MICRO-B-PLUG-SOLDER" in {r["part_number"] for r in h.bom_rows()}
    spec = plug("usb-micro-b-solder")
    assert register_plug(spec) is spec
    with pytest.raises(UnknownConnector):
        register_plug(PlugSpec(spec.kind, "other", 1.0, 1.0, 1.0, 2))


def test_round_cable_crosses_a_hinge_on_its_axis():
    def cable(axial):
        h = Harness("WH-015 HARNESS, HINGE")
        h.run(
            "P",
            "hookup-2c-awg28",
            start=End(
                ((0, 40, 0), (0, -1, 0)), connector=None, finish="solder", link="lid"
            ),
            end=End(
                ((50, -40, 0), (0, 1, 0)), connector=None, finish="solder", link="tray"
            ),
            via=[
                Via((0, 0, 0), link="lid", axial=axial),
                Via((50, 0, 0), link="tray", axial=axial),
            ],
        )
        return h

    assert {f.code for f in cable(False).findings()} == {"CBL-004"}
    assert cable(True).findings() == []


class _Lid:
    """Two links and a hinge along X through the origin."""

    class _Joint:
        name, limits, parent, child = "hinge", (0.0, math.pi), "tray", "lid"

    class _TF:
        def __init__(self, a=0.0):
            self.c, self.s = math.cos(a), math.sin(a)

        def apply(self, p):
            x, y, z = p
            return (x, self.c * y - self.s * z, self.s * y + self.c * z)

    def __init__(self):
        self.joints = [self._Joint()]

    def parent_joint(self, link):
        return self.joints[0] if link == "lid" else None

    def fk(self, pose):
        return {"tray": self._TF(), "lid": self._TF(pose.get("hinge", 0.0))}


def test_cable_on_the_hinge_axis_reaches_at_every_angle():
    for off, codes in ((0.0, []), (6.0, ["CBL-002"])):
        h = Harness("WH-016 HARNESS, HINGE")
        r = h.run(
            "P",
            "hookup-2c-awg28",
            start=End(
                ((0, 40, 0), (0, -1, 0)), connector=None, finish="solder", link="lid"
            ),
            end=End(
                ((50, -40, 0), (0, 1, 0)), connector=None, finish="solder", link="tray"
            ),
            via=[
                Via((0, off, 0), link="lid", axial=True),
                Via((50, off, 0), link="tray", axial=True),
            ],
        )
        assert [f.code for f in h.reach(_Lid())] == codes
        if not off:
            assert r.reach_margin == pytest.approx(0.0, abs=1e-6)


def test_a_trrs_cable_joins_two_audio_jacks():
    from cadbuildr.electronics.cables import Harness, plug, section
    from cadbuildr.electronics.components import AudioJack

    asm = Assembly()
    jacks = [AudioJack(), AudioJack()]
    for jack, x in zip(jacks, (-60.0, 60.0)):
        jack.translate_x(x)
        asm.add_component(jack)
    h = Harness("WH-9 TRRS")
    r = h.run(
        "LINK",
        "trrs-cable",
        *(j.interface("port") for j in jacks),
        via=[(-60, -70, 2.5), (60, -70, 2.5)],
    )
    h.build(asm)
    assert plug("audio-3.5").pins == section("trrs-cable").conductors == 4
    assert [p.kind for p in r.resolved.plugs] == ["audio-3.5"] * 2
    assert h.findings() == []


def test_the_cable_leaves_an_elbow_plug_sideways():
    """The plug of a jack that points down: its cable runs level, 9.5 mm below the opening."""
    h = Harness("H")
    start = End(
        ((0.0, 0.0, 32.0), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0)),
        connector="barrel-5.5x2.1-elbow",
    )
    run = h.run("P", "dc-power-cable", start, ((0.0, -90.0, 22.5), (0.0, 1.0, 0.0)))
    points = run._res().pieces[0][1].samples
    assert points[0] == pytest.approx((0.0, -18.0, 22.5))
    assert run.length == pytest.approx(72.0)
    assert not [f for f in h.findings() if f.code == "CBL-001"]


def test_an_elbow_plug_goes_into_the_straight_socket():
    from cadbuildr.foundation.interfaces import spec_of

    p = CablePlug("barrel-5.5x2.1-elbow")
    assert [spec_of(i).kind for i in p.interfaces] == ["barrel-5.5x2.1"]
    out = p.anchor("cable").frame
    assert [float(c) for c in out.position] == pytest.approx([0.0, 18.0, 9.5])
    h = Harness("H")
    jack = BarrelJack("2.1")
    run = h.run(
        "P",
        "dc-power-cable",
        End(jack.interface("port"), connector="barrel-5.5x2.1-elbow"),
        End(((200.0, 0.0, 0.0), (1.0, 0.0, 0.0)), connector=None, finish="solder"),
    )
    assert run._res().plugs[0].kind == "barrel-5.5x2.1-elbow"
