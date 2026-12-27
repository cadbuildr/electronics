import math

import numpy as np
import pytest

from cadbuildr.electronics.harness import (
    CONNECTORS,
    CableSpec,
    ConnectorPart,
    End,
    Harness,
    Segment,
    ServiceLoop,
    SlackLoop,
    SlackPath,
    RollingLoop,
    Via,
    EnvBox,
    EnvCylinder,
    check_bend,
    check_envelope,
    check_current,
    CurrentSeries,
    ThermalRule,
    trace_stats,
    check_joints,
    connector,
    fillet_path,
    wires,
)
from cadbuildr.electronics.power import Load, PowerNetwork, Rail, Source

BUS = wires(3, 22, ("black", "red", "white"), "DXL")


def test_every_connector_builds_with_mate_and_wire_anchors():
    for key in CONNECTORS:
        p = ConnectorPart(key)
        assert {"mate", "wire"} <= {a.name.value for a in p.anchors}


def test_jst_housing_widths_follow_the_datasheet_tables():
    assert connector("jst_ehr_3").width == pytest.approx(9.5)  # EHR-3: B = 9.5
    assert connector("jst_ehr_4").width == pytest.approx(12.0)
    assert connector("jst_phr_2").width == pytest.approx(5.8)  # PHR-2: B = 5.8
    assert connector("jst_phr_4").width == pytest.approx(9.8)


def test_fillet_path_honours_the_radius_and_length():
    pts = [(0, 0, 0), (50, 0, 0), (50, 50, 0)]
    p = fillet_path(pts, [None, 10.0, None], ["a"] * 3, step=0.5)
    assert len(p.corners) == 1 and p.corners[0]["radius"] == pytest.approx(10.0)
    assert p.length == pytest.approx(
        100 - 2 * 10 + math.pi / 2 * 10, abs=0.2
    )  # straight legs − tangents + quarter arc
    # samples stay on the fillet circle (centre (40, 10), r 10) inside the corner
    arc = p.points[(p.points[:, 0] > 40.5) & (p.points[:, 1] < 9.5)]
    assert np.allclose(np.linalg.norm(arc[:, :2] - (40, 10), axis=1), 10.0, atol=0.05)


def test_short_legs_clamp_the_radius_and_hrn001_fires():
    h = Harness("T")
    h.add(
        Segment(
            "S",
            End("jst_ehr_3", (0, 0, 0), (0, 0, 1), "a"),
            End("jst_ehr_3", (8, 0, 0), (0, 0, 1), "a"),
            BUS,
            [Via((0, 0, 12), "a"), Via((8, 0, 12), "a")],
        )
    )
    found = check_bend(h)
    assert found and all(f["rule"] == "HRN-001" for f in found)


def test_links_switch_mid_span_and_parts_split_per_link():
    h = Harness("T")
    h.add(
        Segment(
            "S",
            End("jst_ehr_3", (0, 0, 0), (0, 0, 1), "a"),
            End("jst_ehr_3", (100, 0, 0), (0, 0, 1), "b"),
            BUS,
            [Via((0, 0, 40), "a"), Via((100, 0, 40), "b")],
        )
    )
    path = h.segments[0].path()
    assert path.links[0] == "a" and path.links[-1] == "b"
    switch = path.s[np.argmax(np.array(path.links) == "b")]
    assert abs(switch - path.length / 2) < 3.0
    assert any(p.name.value.startswith("HRN-S-0 CABLE") for p in h.parts("a"))
    assert len(h.parts("b")) == 2  # its connector + its cable half


def test_cut_list_bom_and_mass():
    h = Harness("T")
    h.add(
        Segment(
            "S",
            End("jst_ehr_3", (0, 0, 0), (0, 0, 1), "a"),
            End("jst_ehr_3", (100, 0, 0), (0, 0, 1), "a"),
            BUS,
            [Via((0, 0, 40), "a"), Via((100, 0, 40), "a")],
        )
    )
    row = h.cut_list()[0]
    assert row["cut_mm"] % 5 == 0 and row["cut_mm"] >= row["centerline_mm"] + 6
    bom = {(r["kind"], r["part_number"]): r["qty"] for r in h.bom()}
    assert (
        bom[("connector", "JST EHR-3")] == 2
        and bom[("terminal", "JST SEH-001T-P0.6")] == 6
    )
    assert ("wire", "22 AWG silicone, red") in bom
    m = h.mass_g()
    assert 0.5 < m < 5.0  # ~0.2 m of 3×22 AWG + 2 housings + 6 crimps


class _Pose:
    def __init__(self, R=np.eye(3), t=np.zeros(3)):
        self.R, self.t = np.asarray(R), np.asarray(t)

    def apply(self, p):
        return tuple(self.R @ np.asarray(p, float) + self.t)


class _Joint:
    def __init__(self, name, parent, child, origin, axis, limits, kind="revolute"):
        (
            self.name,
            self.parent,
            self.child,
            self.origin,
            self.axis,
            self.limits,
            self.kind,
        ) = (name, parent, child, origin, axis, limits, kind)


class _Robot:
    """Two links and one revolute joint about Y at the origin."""

    def __init__(self):
        self.j = _Joint(
            "hinge", "a", "b", (0, 0, 0), (0, 1, 0), (-math.pi / 2, math.pi / 2)
        )
        self.links = {"a": None, "b": None}

    def parent_joint(self, link):
        return self.j if link == "b" else None

    def rigid_body(self, link):
        return link

    def fk(self, pose):
        th = pose.get("hinge", 0.0)
        c, s = math.cos(th), math.sin(th)
        return {"a": _Pose(), "b": _Pose(((c, 0, s), (0, 1, 0), (-s, 0, c)))}


def _crossing(route):
    h = Harness("T")
    h.add(
        Segment(
            "X",
            End("jst_ehr_3", (-40, 0, 0), (-1, 0, 0), "a"),
            End("jst_ehr_3", (40, 0, 0), (1, 0, 0), "b"),
            BUS,
            route,
        )
    )
    return h


def test_taut_crossing_is_caught_and_a_service_loop_fixes_it():
    taut = _crossing([Via((-20, 0, 20), "a"), Via((20, 0, 20), "b")])
    found = check_joints(taut, _Robot())
    assert {f["severity"] for f in found if f["rule"] == "HRN-003"} == {
        "warn",
        "error",
    }  # no loop + stretched
    coil = _crossing(
        [
            Via((-20, 0, 20), "a"),
            ServiceLoop((0, 0, 0), (0, 1, 0), "a", "b", r=15.0, offset=8.0),
            Via((20, 0, 20), "b"),
        ]
    )
    assert [f for f in check_joints(coil, _Robot()) if f["severity"] == "error"] == []


def test_slack_loop_counts_as_service_loop():
    h = _crossing(
        [
            Via((-20, 0, 25), "a"),
            SlackLoop((-8, 0, 25), (8, 0, 25), "a", "b", (0, 0, 1), 30.0),
            Via((20, 0, 25), "b"),
        ]
    )
    assert [f for f in check_joints(h, _Robot()) if f["rule"] == "HRN-003"] == []


def test_current_vs_ampacity_and_contact_rating():
    net = PowerNetwork(
        Source("2S", 6.0, 7.2, 8.4, 3.0, 30.0),
        rails=[Rail("5V", 5.0, 15.0)],
        loads=[Load(f"s{i}", "5V", 0.15, 1.0) for i in range(5)],
    )
    h = Harness("T")
    h.add(
        Segment(
            "S",
            End("jst_ehr_3", (0, 0, 0), (0, 0, 1), "a"),
            End("jst_ehr_3", (50, 0, 0), (0, 0, 1), "a"),
            BUS,
            [Via((0, 0, 30), "a"), Via((50, 0, 30), "a")],
            loads=tuple(f"s{i}" for i in range(5)),
        )
    )
    msgs = [f["message"] for f in check_current(h, net)]
    assert any(
        "contact rating" in m for m in msgs
    )  # 5 A through an EH contact rated 3 A
    h.segments[0].loads = ("s0",)
    assert check_current(h, net) == []


def _eh_run(name="S"):
    h = Harness("T")
    h.add(
        Segment(
            name,
            End("jst_ehr_3", (0, 0, 0), (0, 0, 1), "a"),
            End("jst_ehr_3", (50, 0, 0), (0, 0, 1), "a"),
            BUS,
            [Via((0, 0, 30), "a"), Via((50, 0, 30), "a")],
            current_a=5.0,
        )
    )  # static: 5 A > 3 A contact
    return h


def _errors(fs):
    return [f["message"] for f in fs if f["severity"] == "error"]


def test_trace_stats_window_rms_peak_and_run():
    dt = 0.01
    c = np.full(300, 1.0)
    c[100:130] = 5.0  # a 0.3 s burst
    st = trace_stats(c, dt, 3.0, window_s=1.0)
    assert st["peak"] == pytest.approx(5.0)
    assert st["over_s"] == pytest.approx(0.30)
    assert st["rms"] == pytest.approx(
        math.sqrt((70 * 1 + 30 * 25) / 100), rel=1e-6
    )  # worst 1 s window holds the burst


def test_current_series_overrides_static_and_passes_short_peaks():
    h, dt = _eh_run(), 0.01
    assert any(
        "contact rating" in m for m in _errors(check_current(h))
    )  # static 5 A fails
    c = np.full(400, 1.5)
    c[100:128] = 4.9  # 0.28 s at 4.9 A (< 2 × 3 A, < 0.5 s), 1 s RMS ≈ 2.9 A
    fs = check_current(h, series=CurrentSeries(dt, {"S": [c]}))
    assert _errors(fs) == []
    assert any(f["severity"] == "info" and "time series" in f["message"] for f in fs)


@pytest.mark.parametrize(
    "burst_a, burst_n, base, expect",
    [
        (6.5, 10, 1.0, "peak"),  # above 2 × 3 A
        (4.0, 60, 1.0, "continuously"),  # 0.6 s above the rating (> 0.5 s)
        (3.4, 40, 2.8, "RMS"),  # short excursion, but the 1 s RMS > 3 A
    ],
)
def test_current_series_violations(burst_a, burst_n, base, expect):
    c = np.full(300, base)
    c[50 : 50 + burst_n] = burst_a
    msgs = _errors(check_current(_eh_run(), series=CurrentSeries(0.01, {"S": [c]})))
    assert any(expect in m and "contact rating" in m for m in msgs), msgs


def test_thermal_rule_is_parameterised():
    c = np.full(300, 1.0)
    c[50:80] = 5.0  # 0.3 s at 5 A
    s = CurrentSeries(0.01, {"S": [c]})
    assert _errors(check_current(_eh_run(), series=s)) == []
    strict = ThermalRule(window_s=1.0, peak_factor=1.5, peak_s=0.2)
    msgs = _errors(check_current(_eh_run(), series=s, rule=strict))
    assert any("peak" in m for m in msgs) and any("continuously" in m for m in msgs)


def test_flat_ribbon_and_bundle_od():
    ffc = CableSpec("FFC", 15, None, flat=(16.0, 0.15), min_bend=2.0)
    assert ffc.bundle_od == pytest.approx(0.15) and ffc.min_bend_radius(True) == 2.0
    assert BUS.bundle_od == pytest.approx(1.6 * 2.155)
    assert BUS.min_bend_radius(True) == pytest.approx(
        6 * 1.6
    )  # loose wires: per-wire OD


def test_parts_serialise_to_a_dag():
    from cadbuildr.foundation import Assembly
    from cadbuildr.foundation.dag_utils import show_dag

    h = _crossing(
        [
            Via((-20, 0, 20), "a"),
            ServiceLoop((0, 0, 0), (0, 1, 0), "a", "b", r=15.0, offset=8.0),
            Via((20, 0, 20), "b"),
        ]
    )
    a = Assembly()
    for p in h.parts():
        a.add_component(p)
    dag = show_dag(a)
    assert (
        "Sweep" in dag["serializableNodes"] and "Spline3D" in dag["serializableNodes"]
    )


def test_envelope_box_or_cylinder():
    """HRN-008: a run must stay inside the union of its link's declared regions (cable surface, not centre)."""
    h = Harness("env")
    h.add(
        Segment(
            "S",
            End("jst_ehr_3", (0, 0, 0), (1, 0, 0), "a"),
            End("jst_ehr_3", (60, 0, 0), (-1, 0, 0), "a"),
            BUS,
            [],
        )
    )
    h.envelope(
        "a", EnvBox((-5, -5, -5), (40, 5, 5)), EnvCylinder((0, 0, 0), (1, 0, 0), 4.0)
    )
    assert check_envelope(h) == []  # the whole run is within 4 mm of the x axis
    h2 = Harness("env2")
    h2.add(
        Segment(
            "S",
            End("jst_ehr_3", (0, 0, 0), (1, 0, 0), "a"),
            End("jst_ehr_3", (60, 0, 0), (-1, 0, 0), "a"),
            BUS,
            [],
        )
    )
    h2.envelope("a", EnvBox((-5, -5, -5), (40, 5, 5)))
    f = check_envelope(h2)
    assert len(f) == 1 and f[0]["rule"] == "HRN-008" and f[0]["value"] > 15


def test_rolling_loop_turns_the_ribbon_onto_the_joint_axis():
    """FFC across a pitch joint (axis Y): the U bends about Y with the ribbon width along Y (flat-wise only),
    radius ≥ max(5, min_bend), deep enough for the joint arc, and the crossing passes HRN-003.
    """
    ffc = CableSpec("FFC 22", 22, None, flat=(13.0, 0.15), min_bend=6.5)
    h = Harness("roll")
    h.add(
        Segment(
            "F",
            End(
                "ffc_22_05mm", (-40, 0, 0), (-1, 0, 0), "a", x=(0, 0, 1)
            ),  # leaves with its width along Z
            End("ffc_22_05mm", (40, 0, 0), (1, 0, 0), "b", x=(0, 1, 0)),
            ffc,
            [
                Via((-30, 0, 30), "a"),
                RollingLoop(
                    (-8, 0, 30), (8, 0, 30), "a", "b", (0, 1, 0), (0, 0, 1), travel=30.0
                ),
                Via((30, 0, 30), "b"),
            ],
        )
    )
    seg = h.segments[0]
    path = seg.path(step=0.5)
    loop = [
        c for c in path.corners if c["point"][2] > 40
    ]  # the U's two bends (above the legs)
    assert len(loop) == 2
    for c in loop:
        assert c["radius"] >= 6.5 - 1e-6
        n = path.normals[c["sample"]]
        assert abs(n @ np.array([0.0, 1.0, 0.0])) > 0.999  # width along the joint axis
    assert (
        max(path.points[:, 2]) >= 30 + 2.05 * 6.5 + 15 - 0.5
    )  # depth = 2.05 r + travel / 2
    in_loop = [f for f in check_bend(h) if f["context"]["point"][2] > 40]
    assert in_loop == []  # neither too tight nor edgewise
    assert [f for f in check_joints(h, _Robot()) if f["severity"] == "error"] == []


def test_slack_path_keeps_its_shape_and_counts_as_a_loop():
    h = _crossing(
        [
            Via((-20, 0, 25), "a"),
            SlackPath([(-10, 0, 25), (0, 0, 45), (10, 0, 25)], "a", "b", split=2),
            Via((20, 0, 25), "b"),
        ]
    )
    ctrl = h.segments[0].control()
    assert [c[1] for c in ctrl if c[3]] == ["a", "a", "b"]
    assert [
        f
        for f in check_joints(h, _Robot())
        if f["rule"] == "HRN-003" and f["severity"] == "warn"
    ] == []


def test_hrn009_corners_are_built_valid_and_sliver_free():
    """Route construction enforces HRN-009: a tight zig-zag gets its corners merged so every fillet is ≥ its floor,
    and no swept piece is a sliver — checked on exactly the pieces the sweep uses."""
    from cadbuildr.electronics.harness import (
        check_sweep_validity,
        min_piece,
        sweep_pieces,
        sweep_floor_r,
        _sections,
    )

    main = wires(
        2, 14, ("black", "red"), "main"
    )  # OD 6.4: min bend 12.8, a corner every 5 mm can't hold it
    h = Harness("T")
    h.add(
        Segment(
            "Z",
            End("jst_ehr_3", (0, 0, 0), (1, 0, 0), "a"),
            End("jst_ehr_3", (80, 10, 0), (-1, 0, 0), "a"),
            main,
            [
                Via((20, 0, 0), "a"),
                Via((25, 5, 0), "a"),
                Via((30, 0, 0), "a"),
                Via((35, 5, 0), "a"),
                Via((60, 10, 0), "a"),
            ],
        )
    )
    assert check_sweep_validity(h) == []
    path = h.segments[0].path()
    assert all(c["radius"] >= sweep_floor_r(main) - 1e-6 for c in path.corners)
    for link, i0, i1 in _sections(path):
        for a, b, kind, r in sweep_pieces(path, i0, i1):
            assert path.s[b] - path.s[a] >= 0.97 * min_piece(main)


def test_hrn009_flags_a_loop_drawn_too_tight():
    from cadbuildr.electronics.harness import check_sweep_validity

    h = _crossing(
        [SlackPath([(-3, 0, 20), (-1, 0, 23), (1, 0, 20)], "a", "b")]
    )  # loop points never move: reported
    assert any(f["rule"] == "HRN-009" for f in check_sweep_validity(h))


def test_slack_arc_fillets_into_one_exact_arc_without_slivers():
    """SlackPath.arc: circumscribed-polygon points fillet into one co-circular arc (radius r exactly), entered and left
    along its tangents — no sliver piece anywhere, split between the links mid-arc."""
    from cadbuildr.electronics.harness import (
        check_sweep_validity,
        sweep_pieces,
        _sections,
    )

    c, r = (0.0, 0.0, 20.0), 10.5
    q = (-6.0, 0.0, -30.0)
    a1 = SlackPath.tangent_point(c, (0, 1, 0), (1, 0, 0), r, q, +1)
    arc = SlackPath.arc(c, (0, 1, 0), (1, 0, 0), r, -90.0, a1, "a", "b")
    t1 = np.array(q) - np.array(arc.points[-1])
    t1 /= np.linalg.norm(t1)
    h = Harness("T")
    h.add(
        Segment(
            "X",
            End("jst_ehr_3", (-30.0, 0.0, 30.5), (-1, 0, 0), "a"),
            End("jst_ehr_3", tuple(np.array(q) + 10 * t1), tuple(-t1), "b"),
            BUS,
            [arc],
        )
    )
    assert check_sweep_validity(h) == []
    path = h.segments[0].path()
    arcs = [
        (a, b, rr)
        for link, i0, i1 in _sections(path)
        for a, b, k, rr in sweep_pieces(path, i0, i1)
        if k == "arc"
    ]
    on = [x for x in arcs if abs(x[2] - r) < 1e-3]
    assert len(on) == 2  # the one arc, split once at the link switch
    d = np.linalg.norm(path.points[on[0][0] : on[1][1] + 1] - np.array(c), axis=1)
    assert np.allclose(d, r, atol=1e-3)


def test_a_ribbon_is_checked_across_its_width():
    """HRN-006/007 sample a flat cable across its width, not only along its 0.15 mm centre line."""
    pytest.importorskip("scipy")  # HRN-006 uses the harness-checks extra
    from cadbuildr.electronics.harness import check_cable_pairs

    ffc = CableSpec("FFC", 22, None, flat=(13.0, 0.15), min_bend=6.5)
    h = Harness("T")
    h.add(
        Segment(
            "F",
            End("ffc_22_05mm", (0, 0, 0), (1, 0, 0), "a", x=(0, 1, 0)),
            End("ffc_22_05mm", (60, 0, 0), (-1, 0, 0), "a", x=(0, 1, 0)),
            ffc,
            [],
        )
    )
    # a wire crossing 5 mm to the side of the ribbon's centre line, through its width
    h.add(
        Segment(
            "W",
            End("jst_ehr_3", (30, 5, -20), (0, 0, 1), "a"),
            End("jst_ehr_3", (30, 5, 20), (0, 0, -1), "a"),
            BUS,
            [],
        )
    )
    assert any(f["rule"] == "HRN-006" for f in check_cable_pairs(h))


def test_hrn002_flags_a_cable_through_a_solid_part():
    trimesh = pytest.importorskip("trimesh")
    pytest.importorskip("igl")
    from cadbuildr.electronics.harness import check_parts

    class Mesh:
        def __init__(self, name, center):
            box = trimesh.creation.box((10, 10, 10))
            box.apply_translation(center)
            self.name, self.vertices, self.triangles = name, box.vertices, box.faces

    h = Harness("T")
    h.add(
        Segment(
            "S",
            End("jst_ehr_3", (0, 0, 0), (1, 0, 0), "a"),
            End("jst_ehr_3", (100, 0, 0), (-1, 0, 0), "a"),
            BUS,
            [Via((50, 0, 0), "a")],
        )
    )
    hit = check_parts(h, {"BLOCK": Mesh("BLOCK", (50, 0, 0))})
    assert any(f["rule"] == "HRN-002" and "BLOCK" in f["parts"] for f in hit)
    clear = check_parts(h, {"BLOCK": Mesh("BLOCK", (50, 60, 0))})
    assert not [f for f in clear if f["rule"] == "HRN-002" and f["severity"] == "error"]


def test_a_cable_body_gets_few_points_and_keeps_its_route():
    from cadbuildr.electronics.cables.route import dist, fillet, spine_points

    corners = [(0, 0, 0), (80, 0, 0), (80, 60, 0), (80, 60, 50)]
    path = fillet(corners, 6.0)
    points = spine_points(path)
    assert points[0] == path.samples[0] and points[-1] == path.samples[-1]
    assert len(points) < 0.6 * len(path.samples)
    # every point lies on the route, and the bends have the most of them
    for p in points:
        legs = zip(path.samples, path.samples[1:])
        assert min(dist(a, p) + dist(p, b) - dist(a, b) for a, b in legs) < 1e-6
    steps = [dist(a, b) for a, b in zip(points, points[1:])]
    assert max(steps) > 3 * min(steps)
    near = [s for s, p in zip(steps, points) if dist(p, (80, 0, 0)) < 6.0]
    assert near and max(near) < 0.6 * 6.0


def test_a_cable_body_stays_on_its_route():
    castiron = pytest.importorskip("castiron")
    import numpy as np
    from cadbuildr.electronics.cables.catalog import section
    from cadbuildr.electronics.cables.parts import CableBody
    from cadbuildr.electronics.cables.route import fillet
    from cadbuildr.foundation import Assembly

    wire = section("silicone-1c-awg28")
    path = fillet([(0, 0, 0), (40, 0, 0), (40, 30, 0), (10, 30, 25)], 6.0)
    asm = Assembly()
    asm.add_component(CableBody(wire, path))
    (mesh,) = castiron.compile_meshes(asm)
    skin = np.reshape(mesh["vertices"], (-1, 3))
    line = np.array(path.samples)
    a, d = line[:-1], np.diff(line, axis=0)
    away = []
    for p in skin[:: max(1, len(skin) // 2000)]:
        f = np.clip(((p - a) * d).sum(1) / (d * d).sum(1), 0.0, 1.0)
        away.append(np.linalg.norm(p - a - f[:, None] * d, axis=1).min())
    assert max(away) < wire.od / 2 + 0.12
    middle = skin[(skin[:, 0] > 5) & (skin[:, 0] < 30) & (skin[:, 1] < 5)]
    assert np.allclose(np.hypot(middle[:, 1], middle[:, 2]), wire.od / 2, atol=0.03)
