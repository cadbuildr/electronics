"""KiCad import: reader geometry, pad placement on both sides, model lookup,
stand-ins, mounting holes, ports, and the STEP-only fallback.

Boards here are small hand-written ``.kicad_pcb`` files in both the KiCad 5
(``module``) and KiCad 6+ (``footprint``) formats. The real-board checks
against KiCad's own exports live in ``scripts/validate_kicad_import.py``
(see ``docs/KICAD_IMPORT.md``).
"""

from __future__ import annotations

import base64
import math

import pytest

from cadbuildr.electronics import PCB
from cadbuildr.electronics.board import placement_pose
from cadbuildr.electronics.enclosure import PCBEnclosure
from cadbuildr.electronics.kicad import (
    KicadComponent,
    KicadFormatError,
    StepPort,
    import_kicad_pcb,
    pcb_from_step,
    read_kicad_pcb,
)
from cadbuildr.electronics.kicad.reader import _loop_area
from cadbuildr.electronics.kicad.sexpr import parse

TINY_STEP = (
    "ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('t'),'2;1');\nENDSEC;\n"
    "DATA;\n#1=CARTESIAN_POINT('',(0.,0.,0.));\nENDSEC;\nEND-ISO-10303-21;\n"
)

# A 40 x 30 board (page box 90..130 x 40..70) with arc corners on the right,
# a slot cut-out, a rotated through-hole header on top, an SMD part on the
# bottom, a mounting hole, a micro-USB at the bottom edge and a DNP part.
BOARD_V9 = """(kicad_pcb (version 20240108) (generator "pcbnew") (generator_version "9.0")
  (general (thickness 1.2))
  (gr_line (start 90 40) (end 128 40) (layer "Edge.Cuts"))
  (gr_arc (start 128 40) (mid 129.414214 40.585786) (end 130 42) (layer "Edge.Cuts"))
  (gr_line (start 130 42) (end 130 68) (layer "Edge.Cuts"))
  (gr_arc (start 130 68) (mid 129.414214 69.414214) (end 128 70) (layer "Edge.Cuts"))
  (gr_line (start 128 70) (end 90 70) (layer "Edge.Cuts"))
  (gr_line (start 90 70) (end 90 40) (layer "Edge.Cuts"))
  (gr_rect (start 115 50) (end 120 52) (layer "Edge.Cuts"))
  (footprint "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical" (layer "F.Cu")
    (at 100 50 90)
    (property "Reference" "J1") (property "Value" "Conn_01x02")
    (pad "1" thru_hole rect (at 0 0 90) (size 1.7 1.7) (drill 1) (layers "*.Cu"))
    (pad "2" thru_hole oval (at 0 2.54 90) (size 1.7 1.7) (drill 1) (layers "*.Cu"))
    (fp_rect (start -1.27 -1.27) (end 1.27 3.81) (layer "F.Fab"))
    (model "${KIPRJMOD}/3d/PinHeader_1x02_P2.54mm_Vertical.wrl"
      (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0))))
  (footprint "Resistor_SMD:R_0805_2012Metric" (layer "B.Cu")
    (at 110 55)
    (property "Reference" "R1") (property "Value" "10k")
    (attr smd)
    (pad "1" smd roundrect (at -0.9125 0) (size 1.025 1.4) (layers "B.Cu"))
    (pad "2" smd roundrect (at 0.9125 0) (size 1.025 1.4) (layers "B.Cu"))
    (fp_rect (start -1 -0.625) (end 1 0.625) (layer "B.Fab"))
    (model "${KICAD9_3DMODEL_DIR}/Resistor_SMD.3dshapes/R_0805_2012Metric.wrl"
      (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0))))
  (footprint "MountingHole:MountingHole_3.2mm_M3" (layer "F.Cu")
    (at 94 44)
    (property "Reference" "H1")
    (attr exclude_from_pos_files exclude_from_bom)
    (pad "" np_thru_hole circle (at 0 0) (size 3.2 3.2) (drill 3.2) (layers "*.Cu")))
  (footprint "Connector_USB:USB_Micro-B_Molex_105017-0001" (layer "F.Cu")
    (at 110 68.5)
    (property "Reference" "J2") (property "Value" "USB_B_Micro")
    (pad "6" thru_hole oval (at -2.5 0) (size 1.2 1.9) (drill oval 0.6 1.3) (layers "*.Cu"))
    (pad "1" smd rect (at -1.3 -2.7) (size 0.4 1.4) (layers "F.Cu"))
    (fp_rect (start -3.75 -3.5) (end 3.75 1.45) (layer "F.CrtYd"))
    (model "kicad-embed://usb.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz -90 0 180))))
  (footprint "Capacitor_SMD:C_0603_1608Metric" (layer "F.Cu")
    (at 120 60)
    (property "Reference" "C1") (property "Value" "100n")
    (attr smd dnp)
    (pad "1" smd rect (at -0.775 0) (size 0.9 0.95) (layers "F.Cu"))
    (pad "2" smd rect (at 0.775 0) (size 0.9 0.95) (layers "F.Cu"))
    (model "${KICAD9_3DMODEL_DIR}/Capacitor_SMD.3dshapes/C_0603_1608Metric.wrl"))
  (embedded_files (file (name "usb.step") (type model) (data |EMBED|)))
)
"""

# The same kind of board in the KiCad 5 format: a 30 x 20 outline whose
# top-left corner is a legacy (centre, start, angle) arc.
BOARD_V5 = """(kicad_pcb (version 20171130) (host pcbnew 5.1.0)
  (general (thickness 1.6))
  (gr_line (start 12 10) (end 40 10) (layer Edge.Cuts) (width 0.1))
  (gr_line (start 40 10) (end 40 30) (layer Edge.Cuts) (width 0.1))
  (gr_line (start 40 30) (end 10 30) (layer Edge.Cuts) (width 0.1))
  (gr_line (start 10 30) (end 10 12) (layer Edge.Cuts) (width 0.1))
  (gr_arc (start 12 12) (end 10 12) (angle 90) (layer Edge.Cuts) (width 0.1))
  (module Resistor_THT:R_Axial (layer B.Cu) (tedit 0) (tstamp 0)
    (at 20 20 180)
    (fp_text reference R9 (at 0 0) (layer B.SilkS))
    (fp_text value 1k (at 0 0) (layer B.Fab))
    (pad 1 thru_hole circle (at 0 0 180) (size 1.6 1.6) (drill 0.8) (layers *.Cu))
    (pad 2 thru_hole oval (at 7.62 0 180) (size 1.6 1.6) (drill 0.8) (layers *.Cu))
    (model ${KISYS3DMOD}/Resistor_THT.3dshapes/R_Axial.wrl
      (at (xyz 0.1 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0))))
)
"""


def _zstd_or_skip():
    try:
        from compression import zstd  # type: ignore[import-not-found]

        return zstd.compress
    except ImportError:
        zstandard = pytest.importorskip("zstandard")
        return zstandard.ZstdCompressor().compress


@pytest.fixture
def board_dir(tmp_path):
    compress = _zstd_or_skip()
    data = base64.b64encode(compress(TINY_STEP.encode())).decode()
    (tmp_path / "3d").mkdir()
    (tmp_path / "3d" / "PinHeader_1x02_P2.54mm_Vertical.step").write_text(TINY_STEP)
    path = tmp_path / "demo.kicad_pcb"
    path.write_text(BOARD_V9.replace("EMBED", data))
    return path


# -- reader ---------------------------------------------------------------------


def test_sexpr_strings_atoms_and_data_blocks():
    node = parse('(a b "c d" (e 1.5) (data |AB\n CD|))')
    assert node == ["a", "b", "c d", ["e", "1.5"], ["data", "ABCD"]]
    with pytest.raises(KicadFormatError):
        parse("(a (b)")


def test_reads_outline_cutout_and_thickness(board_dir):
    b = read_kicad_pcb(board_dir)
    assert b.thickness == pytest.approx(1.2)
    assert b.size == pytest.approx((40.0, 30.0))
    assert _loop_area(b.outline) > 0  # counter-clockwise
    arcs = [v for v in b.outline if len(v) > 2 and v[2]]
    assert len(arcs) == 2 and all(
        v[2] == pytest.approx(math.tan(math.pi / 8), rel=1e-5) for v in arcs
    )
    assert len(b.cutouts) == 1
    xs = [v[0] for v in b.cutouts[0]]
    assert (min(xs), max(xs)) == pytest.approx((5.0, 10.0))  # page 115..120, centre 110


def test_pads_land_where_kicad_puts_them(board_dir):
    """Every pad, through ``PCB.place``'s own placement pose, lands on its
    KiCad position: top side rotated, bottom side mirrored."""
    b = read_kicad_pcb(board_dir)
    fps = {f.ref: f for f in b.footprints}

    def via_pose(fp, pad):
        pose = placement_pose(fp.x, fp.y, fp.rotation, fp.side, b.thickness)
        x_axis, z = pose["x_axis"], pose["z_axis"]
        y_axis = (
            z[1] * x_axis[2] - z[2] * x_axis[1],
            z[2] * x_axis[0] - z[0] * x_axis[2],
            0.0,
        )
        return (
            fp.x + pad.x * x_axis[0] + pad.y * y_axis[0],
            fp.y + pad.x * x_axis[1] + pad.y * y_axis[1],
        )

    # J1 at page (100, 50) rotated 90: pad 2 at local (0, 2.54) +Y down
    j1 = fps["J1"]
    assert via_pose(j1, j1.pads[1]) == pytest.approx((100 + 2.54 - 110, -(50) + 55))
    # R1 on the bottom at page (110, 55): pads keep their page x
    r1 = fps["R1"]
    assert r1.side == "bottom"
    assert via_pose(r1, r1.pads[0]) == pytest.approx((-0.9125, 0.0))
    assert via_pose(r1, r1.pads[1]) == pytest.approx((0.9125, 0.0))
    for fp in b.footprints:
        for pad in fp.pads:
            assert via_pose(fp, pad) == pytest.approx(fp.to_board(pad.x, pad.y))


def test_kicad5_board_and_legacy_arc():
    b = read_kicad_pcb(__import__("io").StringIO(BOARD_V5))
    assert b.size == pytest.approx((30.0, 20.0))
    assert len(b.outline) == 5 and not b.warnings
    assert _loop_area(b.outline) == pytest.approx(30 * 20 - (4 - math.pi), abs=1e-6)
    (r9,) = b.footprints
    assert (r9.ref, r9.value, r9.side, r9.rotation) == ("R9", "1k", "bottom", 180.0)
    assert r9.models[0].offset == pytest.approx((2.54, 0.0, 0.0))  # inches -> mm
    # pad 2: page (20 - 7.62, 20) -> board (-12.62 + 25 ... ) centred on (25, -20)
    assert r9.to_board(r9.pads[1].x, r9.pads[1].y) == pytest.approx(
        (12.38 - 25.0, -20 + 20)
    )


def test_not_a_board():
    with pytest.raises(KicadFormatError):
        read_kicad_pcb(__import__("io").StringIO("(kicad_sch (version 1))"))
    with pytest.raises(KicadFormatError, match="outline"):
        read_kicad_pcb(__import__("io").StringIO("(kicad_pcb (version 20240108))"))


# -- importer -------------------------------------------------------------------


def test_import_builds_a_pcb_with_bodies_holes_and_ports(board_dir):
    pcb = import_kicad_pcb(board_dir)
    rep = pcb.report
    assert isinstance(pcb, PCB)
    assert (pcb.width, pcb.height, pcb.thickness) == pytest.approx((40.0, 30.0, 1.2))
    assert rep.bodies["J1"] == "step"  # .wrl swapped for the .step next to it
    assert rep.bodies["J2"] == "step"  # embedded, zstd
    assert (
        rep.bodies["R1"] == "catalog:R_0805"
    )  # model missing, catalog matches the pads
    assert "C1" not in rep.bodies and rep.skipped["C1"] == "do not populate"
    assert rep.missing_models["R1"][0].endswith("R_0805_2012Metric.wrl")
    # mounting hole -> ScrewHole interfaces, not a component
    assert len(rep.mounting_holes) == 1 and rep.mounting_holes[0][2] == pytest.approx(
        3.2
    )
    assert {"mount_1", "mount_1_under"} <= {a.name.value for a in pcb.board.anchors}
    # micro-USB at the bottom edge -> an inferred port facing -Y
    assert rep.ports["J2"] == ("usb-micro-b", "bottom")
    assert "port_J2" in pcb.ports
    # its oval drill is a slot, the round pads are holes
    j2 = next(p for p in pcb.placements if p.ref == "J2").component
    assert j2.footprint().cutouts == [pytest.approx((-2.5, 0.0, 0.6, 1.3))]
    # placed: everything with a body (R1 on the bottom); the DNP part is not
    assert sorted(p.ref for p in pcb.placements) == ["J1", "J2", "R1"]
    assert pcb.layout_issues() == []
    assert "1 mounting holes" in rep.summary()


def test_missing_model_without_catalog_match_gets_a_marked_box(board_dir):
    pcb = import_kicad_pcb(board_dir, use_catalog=False)
    r1 = next(p for p in pcb.placements if p.ref == "R1").component
    assert pcb.report.bodies["R1"] == "box"
    assert isinstance(r1, KicadComponent) and r1.body == "box"


def test_model_dirs_find_library_models(board_dir, tmp_path):
    lib = tmp_path / "packages3D" / "Resistor_SMD.3dshapes"
    lib.mkdir(parents=True)
    (lib / "R_0805_2012Metric.step").write_text(TINY_STEP)
    pcb = import_kicad_pcb(board_dir, model_dirs=[tmp_path / "packages3D"])
    assert pcb.report.bodies["R1"] == "step"
    assert "R1" not in pcb.report.missing_models


def test_imported_board_goes_in_an_enclosure(board_dir):
    pcb = import_kicad_pcb(board_dir)
    tray = PCBEnclosure(pcb)
    assert len(tray.bosses) == 1
    assert list(tray.cutouts) == ["port_J2"]


def test_model_transform_is_kicads():
    """``model_operation`` = T(offset) . Rz(-rz) . Ry(-ry) . Rx(-rx) . S."""
    from cadbuildr.foundation import ImportStep

    from cadbuildr.electronics.kicad import model_operation

    step = ImportStep.from_text(TINY_STEP)
    op = model_operation(step, (1.0, 2.0, 3.0), (90.0, 0.0, 180.0), (1, 1, 1))
    assert op.rotation_angle.value == pytest.approx(-180.0)
    assert [op.translation.x.value, op.translation.y.value, op.translation.z.value] == [
        1.0,
        2.0,
        3.0,
    ]
    inner = op.shape
    assert inner.rotation_angle.value == pytest.approx(-90.0)
    assert inner.rotation_axis.x.value == 1.0
    assert inner.shape is step


# -- STEP-only boards -----------------------------------------------------------


def test_pcb_from_step(tmp_path):
    path = tmp_path / "board.step"
    path.write_text(TINY_STEP)
    pcb = pcb_from_step(
        path,
        51.0,
        21.0,
        thickness=1.0,
        mounting_holes=[(sx * 23.5, sy * 5.7, 2.1) for sx in (-1, 1) for sy in (-1, 1)],
        ports=[StepPort("USB", "usb-micro-b", -25.5, 0.0, "-x", 8.0, 2.8)],
        offset=(0.0, 0.0, -1.0),
    )
    assert (pcb.width, pcb.height) == (51.0, 21.0)
    assert len(pcb.board.mounts) == 4
    assert "port_BOARD" in pcb.ports
    tray = PCBEnclosure(pcb)
    assert len(tray.bosses) == 4 and list(tray.cutouts) == ["port_BOARD"]
