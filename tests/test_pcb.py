"""Smoke + correctness tests for the PCB library.

These run without the geometry kernel: building a DAG exercises every operation
and ``transformed_pads`` lets us assert that holes really do land under the
components that asked for them (the whole point of the footprint system).
"""

from __future__ import annotations

import math

import numpy as np
import pytest
from cadbuildr.foundation import Extrusion, Part, Rectangle, Sketch

from cadbuildr.electronics import (
    PCB,
    Components,
    Placement,
    Resistor,
    ResistorSMD,
    CeramicCapacitor,
    ElectrolyticCapacitor,
    LED,
    Diode,
    PinHeader,
    ScrewTerminal,
    USBTypeA,
    USBMicroB,
    RJ45,
    BarrelJack,
    DIP,
    SOIC,
    QFP,
    Crystal,
    TactileButton,
    Footprint,
    Pad,
    footprint,
)
from cadbuildr.vendors.raspberrypi import RaspberryPi, RaspberryPiPico
from maker_boards import maker_board

ArduinoUno = maker_board("arduino", "ArduinoUno")
ArduinoNano = maker_board("arduino", "ArduinoNano")
ESP32DevKit = maker_board("espressif", "ESP32DevKit")

ALL_COMPONENTS = [
    lambda: Resistor("220"),
    lambda: ResistorSMD("10k", "0805"),
    lambda: CeramicCapacitor("100n"),
    lambda: ElectrolyticCapacitor("100u"),
    lambda: LED("red"),
    lambda: Diode(),
    lambda: PinHeader(positions=8),
    lambda: PinHeader(positions=5, rows=2),
    lambda: ScrewTerminal(3),
    lambda: USBTypeA(),
    lambda: USBMicroB(),
    lambda: RJ45(),
    lambda: BarrelJack(),
    lambda: DIP(28),
    lambda: SOIC(8),
    lambda: QFP(32),
    lambda: Crystal(),
    lambda: TactileButton(),
]


@pytest.mark.parametrize("factory", ALL_COMPONENTS)
def test_component_builds_and_has_footprint(factory):
    comp = factory()
    dag = comp.to_dag()
    assert isinstance(dag, dict) and dag
    fp = comp.footprint()
    assert isinstance(fp, Footprint)
    assert len(fp.pads) >= 1


def test_through_hole_vs_smd_classification():
    assert Resistor("1k").footprint().is_surface_mount is False
    assert ResistorSMD("1k").footprint().is_surface_mount is True
    assert SOIC(8).footprint().is_surface_mount is True
    assert DIP(8).footprint().is_surface_mount is False


def test_placement_drills_board_and_adds_component():
    pcb = PCB(60, 40)
    ops_before = len(pcb.board.operations)
    pcb.place(PinHeader(positions=8), ref="J1", x=0, y=10)
    ops_after = len(pcb.board.operations)
    # 8 drills were added (plus painted pads), and one component placed.
    assert ops_after > ops_before
    assert len(pcb.placements) == 1
    assert pcb.bom()[0].ref == "J1"


def test_from_placements_matches_builder():
    decl = PCB.from_placements(
        50,
        30,
        [
            Placement(Resistor("220"), "R1", 0, 0),
            Placement(LED("red"), "D1", 10, 0, rotation=90),
        ],
    )
    assert len(decl.placements) == 2
    decl.to_dag()


def test_decorator_attaches_footprint():
    from cadbuildr.foundation import Part

    @footprint(Footprint("CUSTOM", pads=[Pad(0, 0, drill=1.0)]))
    class Blob(Part):
        def __init__(self):
            super().__init__()

    pcb = PCB(20, 20)
    pcb.place(Blob(), ref="X1", x=0, y=0)
    assert pcb.placements[0].component.footprint().name == "CUSTOM"


def test_mounting_holes():
    pcb = PCB(50, 50)
    before = len(pcb.board.operations)
    pcb.mounting_holes_rect(3, 3)
    assert len(pcb.board.operations) == before + 4


def test_components_grouped_in_subassembly():
    """Placed parts live in a dedicated ``Components`` sub-assembly so the viewer
    can hide them all at once, while the board stays a direct child of the PCB."""
    pcb = PCB(60, 40)
    pcb.place(PinHeader(positions=4), ref="J1", x=0, y=0)
    pcb.place(Resistor("220"), ref="R1", x=10, y=0)

    # Plain add_component: the PCB has exactly two top-level children (the
    # board and the components sub-assembly), and both stay live — parts
    # placed afterwards still reach the DAG.
    assert len(pcb.components) == 2
    assert isinstance(pcb._components_asm, Components)
    assert len(pcb._components_asm.components) == 2
    pcb.to_dag()
    board_root, components_root = pcb.components
    assert board_root.operations is pcb.board.operations
    assert len(components_root.components) == 2


def test_placement_anchors_and_seat():
    """Each placement registers a board anchor; each part gets a ``seat``."""
    pcb = PCB(60, 40)
    r = Resistor("220")
    pcb.place(r, ref="R1", x=3, y=4, rotation=90, side="bottom")
    a = pcb.board.anchor("place_R1")
    assert list(a.frame.position) == pytest.approx([3, 4, 0])
    assert r.anchor("seat").name.value == "seat"
    with pytest.raises(ValueError):
        pcb.place(Resistor("1k"), ref="R1", x=0, y=0)  # duplicate ref


def test_reference_boards_build():
    boards = (
        ArduinoUno(),
        ArduinoNano(),
        RaspberryPi(),
        RaspberryPiPico(),
        ESP32DevKit(),
    )
    for board in boards:
        dag = board.to_dag()
        assert isinstance(dag, dict) and dag
        assert len(board.placements) >= 5


def test_components_fit_within_board_outline():
    """Every component courtyard should sit inside the board (a cheap guard
    against fat-fingered coordinates in the reference boards)."""
    board = ArduinoUno()
    hw, hh = board.width / 2.0, board.height / 2.0
    for p in board.placements:
        cw, ch = p.component.footprint().courtyard
        assert abs(p.x) - cw / 2.0 <= hw + 0.5, f"{p.ref} off the right/left edge"
        assert abs(p.y) - ch / 2.0 <= hh + 0.5, f"{p.ref} off the top/bottom edge"


# -- placement geometry: holes must sit under the body's pads ----------------
#
# These tests read the *actual* transforms out of the built objects — the
# body's placed root frame and the frame chain of every drilled hole — so
# they hold whichever mechanism produced them.


def _quat_rotate(q, v):
    w, x, y, z = q
    qv = np.array([x, y, z])
    v = np.asarray(v, dtype=float)
    t = 2.0 * np.cross(qv, v)
    return v + w * t + np.cross(qv, t)


def _quat_mul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return [
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    ]


def _frame_in(frame, stop):
    """(position, quaternion) of ``frame`` expressed in ``stop``'s coordinates."""
    t, q = np.zeros(3), [1.0, 0.0, 0.0, 0.0]
    cursor = frame
    while cursor is not None and cursor is not stop:
        ft = np.asarray(cursor.position, dtype=float)
        fq = [float(c) for c in cursor.quaternion]
        # parent ∘ (accumulated child)
        t = ft + _quat_rotate(fq, t)
        q = _quat_mul(fq, q)
        cursor = cursor.top_frame
    return t, q


def _point_on_board(point, board):
    """Board-frame XYZ of a sketch ``Point``."""
    plane = point.sketch.plane
    t, q = _frame_in(plane.frame, board.frame)
    local = [float(point.x.value), float(point.y.value), 0.0]
    return t + _quat_rotate(q, local)


def _drill_centres(board):
    """Board-frame XYZ of the centre of every through-cut on the board."""
    centres = []
    for op in board.operations:
        if not getattr(getattr(op, "cut", None), "value", False):
            continue
        shapes = op.shape if isinstance(op.shape, list) else [op.shape]
        for shape in shapes:
            centres.append(_point_on_board(shape.center, board))
    return centres


_ASYM_PADS = [(0.0, 0.0), (5.0, 0.0), (0.0, 2.0)]


class _Asym(Part):
    """Three through-hole pads, no symmetry: any missed rotation or mirror
    moves at least one pad off its hole."""

    def __init__(self):
        super().__init__()
        sketch = Sketch(self.xy())
        self.add_operation(
            Extrusion(Rectangle.from_center_and_sides(sketch.origin, 8.0, 4.0), 1.0)
        )

    def footprint(self):
        return Footprint("ASYM", pads=[Pad(x, y, drill=0.8) for x, y in _ASYM_PADS])


@pytest.mark.parametrize("side", ["top", "bottom"])
@pytest.mark.parametrize("rotation", [0.0, 30.0, 90.0, 180.0, 270.0])
def test_holes_under_body_pads(side, rotation):
    pcb = PCB(60, 40, thickness=1.6)
    part = _Asym()
    pcb.place(part, ref="U1", x=7.0, y=-4.0, rotation=rotation, side=side)

    root = pcb._components_asm.components[-1]
    bt = np.asarray(root.frame.position, dtype=float)
    bq = [float(c) for c in root.frame.quaternion]
    # Where the body says its pads are (lead plane = body z=0) ...
    expected = [bt + _quat_rotate(bq, [x, y, 0.0]) for x, y in _ASYM_PADS]
    # ... and where the board actually drilled.
    drilled = _drill_centres(pcb.board)
    assert len(drilled) == len(expected)
    for e in expected:
        assert any(
            np.allclose(e[:2], d[:2], atol=1e-6) for d in drilled
        ), f"{side} @ {rotation}°: no hole under body pad at {e[:2]}; holes={drilled}"

    normal = _quat_rotate(bq, [0.0, 0.0, 1.0])
    if side == "bottom":
        # Flipped onto the underside, hanging below the board.
        assert normal[2] == pytest.approx(-1.0)
        assert bt[2] == pytest.approx(-0.035)  # on the copper lands
    else:
        assert normal[2] == pytest.approx(1.0)
        assert bt[2] == pytest.approx(1.635)


def test_bottom_side_mirrors_the_footprint():
    """Seen from the top, a bottom-side part's land pattern is mirrored: the
    pad at local +Y lands at board -Y (rotation 0)."""
    pcb = PCB(60, 40)
    pcb.place(_Asym(), ref="U1", x=0.0, y=0.0, side="bottom")
    ys = sorted(round(float(c[1]), 6) for c in _drill_centres(pcb.board))
    assert ys == [-2.0, 0.0, 0.0]
