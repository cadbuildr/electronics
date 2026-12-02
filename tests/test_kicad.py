"""KiCad import: parsing (KiCad 5 and 8 syntax), outline, mapping + fit,
exact holes on both sides at any rotation, code round trip, comparison,
and the Arduino header positions it was used to correct."""

from __future__ import annotations

import math
import os
import re
import runpy

import pytest

from cadbuildr.foundation.dag_utils import show_dag

from cadbuildr.electronics.kicad import (
    OPEN_BOARDS,
    KicadPart,
    compare_boards,
    import_kicad_pcb,
    kicad_rule,
    kicad_to_python,
    read_kicad_pcb,
)
from cadbuildr.electronics.kicad import mapping
from cadbuildr.electronics.kicad.compare import _placement_holes
from cadbuildr.electronics.kicad.model import rotate
from cadbuildr.electronics.kicad.sexpr import parse

# A 60 x 40 mm KiCad 8 board (file coordinates are +Y down): two rounded
# corners, an M3 hole drawn as an Edge.Cuts circle, a rectangular slot, and
# footprints on both sides at awkward rotations.
KICAD8 = """
(kicad_pcb (version 20240108) (generator "pcbnew")
  (general (thickness 1.6))
  (setup (stackup (layer "F.Mask" (type "Top Solder Mask") (color "Blue"))))
  (gr_line (start 3 0) (end 57 0) (layer "Edge.Cuts") (width 0.1))
  (gr_arc (start 57 0) (mid 59.1213 0.8787) (end 60 3) (layer "Edge.Cuts"))
  (gr_line (start 60 3) (end 60 40) (layer "Edge.Cuts"))
  (gr_line (start 0 40) (end 60 40) (layer "Edge.Cuts"))
  (gr_line (start 0 40) (end 0 3) (layer "Edge.Cuts"))
  (gr_arc (start 0 3) (mid 0.8787 0.8787) (end 3 0) (layer "Edge.Cuts"))
  (gr_circle (center 5 35) (end 6.6 35) (layer "Edge.Cuts"))
  (gr_rect (start 40 30) (end 50 34) (layer "Edge.Cuts"))
  (footprint "Resistor_SMD:R_0805_2012Metric" (layer "F.Cu") (at 20 20 90)
    (property "Reference" "R1") (property "Value" "10k")
    (pad "1" smd roundrect (at -0.9125 0 90) (size 1.025 1.4) (layers "F.Cu"))
    (pad "2" smd roundrect (at 0.9125 0 90) (size 1.025 1.4) (layers "F.Cu"))
    (model "${KICAD8_3DMODEL_DIR}/Resistor_SMD.3dshapes/R_0805_2012Metric.wrl"))
  (footprint "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm" (layer "B.Cu") (at 30 15 30)
    (property "Reference" "U1")
    (pad "1" smd rect (at -2.475 1.905) (size 1.95 0.6) (layers "B.Cu"))
    (pad "2" smd rect (at -2.475 0.635) (size 1.95 0.6) (layers "B.Cu"))
    (pad "3" smd rect (at -2.475 -0.635) (size 1.95 0.6) (layers "B.Cu"))
    (pad "4" smd rect (at -2.475 -1.905) (size 1.95 0.6) (layers "B.Cu"))
    (pad "5" smd rect (at 2.475 -1.905) (size 1.95 0.6) (layers "B.Cu"))
    (pad "6" smd rect (at 2.475 -0.635) (size 1.95 0.6) (layers "B.Cu"))
    (pad "7" smd rect (at 2.475 0.635) (size 1.95 0.6) (layers "B.Cu"))
    (pad "8" smd rect (at 2.475 1.905) (size 1.95 0.6) (layers "B.Cu")))
  (footprint "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical" (layer "F.Cu") (at 10 10)
    (property "Reference" "J1")
    (pad "1" thru_hole rect (at 0 0) (size 1.7 1.7) (drill 1) (layers "*.Cu"))
    (pad "2" thru_hole oval (at 0 2.54) (size 1.7 1.7) (drill 1) (layers "*.Cu"))
    (pad "3" thru_hole oval (at 0 5.08) (size 1.7 1.7) (drill 1) (layers "*.Cu"))
    (pad "4" thru_hole oval (at 0 7.62) (size 1.7 1.7) (drill 1) (layers "*.Cu")))
  (footprint "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical" (layer "F.Cu") (at 25 35)
    (property "Reference" "J2")
    (pad "1" thru_hole rect (at 0 0) (size 1.7 1.7) (drill 1) (layers "*.Cu"))
    (pad "2" thru_hole oval (at 0 2.0) (size 1.7 1.7) (drill 1) (layers "*.Cu"))
    (pad "3" thru_hole oval (at 0 4.0) (size 1.7 1.7) (drill 1) (layers "*.Cu")))
  (footprint "MountingHole:MountingHole_3.2mm_M3" (layer "F.Cu") (at 55 35)
    (property "Reference" "H1")
    (pad "" np_thru_hole circle (at 0 0) (size 3.2 3.2) (drill 3.2) (layers "*.Cu" "*.Mask")))
  (footprint "MyLib:Weird_Part" (layer "F.Cu") (at 45 10 45)
    (property "Reference" "U2")
    (fp_rect (start -2 -2) (end 2 2) (layer "F.Fab"))
    (pad "1" smd rect (at -1 -1) (size 0.8 0.8) (layers "F.Cu"))
    (pad "2" smd rect (at 1 -1) (size 0.8 0.8) (layers "F.Cu"))
    (pad "3" smd rect (at 0 1.5) (size 0.8 0.8) (layers "F.Cu")))
  (footprint "MyLib:Weird_Bottom" (layer "B.Cu") (at 15 30 -60)
    (property "Reference" "U3")
    (fp_rect (start -1 -1) (end 3 4) (layer "B.Fab"))
    (pad "1" thru_hole circle (at 1 0) (size 1.6 1.6) (drill 0.8) (layers "*.Cu"))
    (pad "2" thru_hole circle (at 0 2) (size 1.6 1.6) (drill 0.8) (layers "*.Cu")))
  (footprint "Symbol:OSHW-Logo_5.7x6mm_SilkScreen" (layer "F.Cu") (at 50 20)
    (property "Reference" "LOGO1"))
)
"""

# The same kind of board in KiCad 5 syntax: (module ...), fp_text references,
# and an arc as (start <centre>) (end <start point>) (angle 90).
KICAD5 = """
(kicad_pcb (version 20171130) (host pcbnew 5.1.6)
  (general (thickness 1.6))
  (gr_line (start 2 0) (end 20 0) (layer Edge.Cuts) (width 0.15))
  (gr_line (start 20 0) (end 20 10) (layer Edge.Cuts) (width 0.15))
  (gr_line (start 20 10) (end 0 10) (layer Edge.Cuts) (width 0.15))
  (gr_line (start 0 10) (end 0 2) (layer Edge.Cuts) (width 0.15))
  (gr_arc (start 2 2) (end 0 2) (angle 90) (layer Edge.Cuts) (width 0.15))
  (module Resistor_SMD:R_0603_1608Metric (layer F.Cu) (tedit 5B301BBD) (at 10 5 180)
    (fp_text reference R7 (at 0 -1.43) (layer F.SilkS))
    (fp_text value 4k7 (at 0 1.43) (layer F.Fab))
    (fp_line (start -0.8 0.4) (end -0.8 -0.4) (layer F.Fab) (width 0.1))
    (fp_line (start 0.8 0.4) (end 0.8 -0.4) (layer F.Fab) (width 0.1))
    (pad 1 smd roundrect (at -0.7875 0 180) (size 0.875 0.95) (layers F.Cu F.Paste F.Mask))
    (pad 2 smd roundrect (at 0.7875 0 180) (size 0.875 0.95) (layers F.Cu F.Paste F.Mask))
    (model ${KISYS3DMOD}/Resistor_SMD.3dshapes/R_0603_1608Metric.wrl
      (at (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0))))
)
"""


@pytest.fixture(scope="module")
def res():
    return import_kicad_pcb(KICAD8, name="fixture")


def _all_pads_on_board(pcb) -> dict[str, list[tuple[float, float]]]:
    out = {}
    for p in pcb.placements:
        pts = []
        for pad in p.component.footprint().pads:
            local = (pad.x, -pad.y) if p.side == "bottom" else (pad.x, pad.y)
            r = rotate(local, p.rotation)
            pts.append((p.x + r[0], p.y + r[1]))
        out[p.ref] = pts
    return out


# -- parsing -----------------------------------------------------------------


def test_sexpr_parses_quotes_escapes_and_nesting():
    tree = parse('(a "b c" (d 1.5 "x\\"y") e)')
    assert tree == ["a", "b c", ["d", "1.5", 'x"y'], "e"]
    with pytest.raises(ValueError):
        parse("(a (b)")


def test_kicad8_board_reads_size_colour_and_footprints(res):
    assert res.width == pytest.approx(60.0, abs=1e-3)
    assert res.height == pytest.approx(40.0, abs=1e-3)
    assert res.thickness == 1.6 and res.color == "blue"
    board = res.board
    assert {f.ref for f in board.footprints} >= {"R1", "U1", "J1", "J2", "H1", "U2", "U3"}
    u1 = board.footprint("U1")
    assert u1.side == "bottom" and u1.rotation == 30
    r1 = board.footprint("R1")
    assert r1.value == "10k" and r1.model_names == ["R_0805_2012Metric"]


def test_outline_keeps_true_arcs_counter_clockwise_and_cutouts(res):
    bulges = [v[2] for v in res.outline if len(v) > 2 and v[2]]
    assert len(bulges) == 2
    assert all(b == pytest.approx(math.tan(math.radians(90) / 4), abs=1e-3) for b in bulges)
    area = sum(
        res.outline[i][0] * res.outline[(i + 1) % len(res.outline)][1]
        - res.outline[(i + 1) % len(res.outline)][0] * res.outline[i][1]
        for i in range(len(res.outline))
    )
    assert area > 0  # CCW
    assert len(res.cutouts) == 1  # the slot; the circle became a mounting hole


def test_kicad5_arc_angle_closes_the_outline_and_fp_text_names_parts():
    r = import_kicad_pcb(KICAD5)
    assert (r.width, r.height) == (pytest.approx(20.0), pytest.approx(10.0))
    assert any(len(v) > 2 and v[2] for v in r.outline)  # the corner arc survived
    item = next(i for i in r.items if i.ref == "R7")
    assert item.kind == "library" and item.rule == "catalog-package"
    assert r.board.footprint("R7").value == "4k7"


# -- mapping + exact holes ---------------------------------------------------


def test_rules_map_only_parts_whose_pads_fit(res):
    kinds = {i.ref: (i.kind, i.rule) for i in res.items}
    assert kinds["R1"] == ("library", "catalog-package")
    assert kinds["U1"] == ("library", "catalog-package")  # bottom side, 30 deg
    assert kinds["J1"] == ("library", "header")
    assert kinds["J2"][0] == "generic"  # named a 2.54 header, but 2.0 mm pads
    assert kinds["U2"][0] == "generic" and kinds["U3"][0] == "generic"
    assert kinds["LOGO1"][0] == "skipped"
    assert sum(1 for i in res.items if i.kind == "mount") == 2


def test_every_kicad_pad_is_drilled_where_kicad_put_it(res):
    """Library or generic, top or bottom, any rotation: the placed land
    pattern equals KiCad's pads (board centred on the outline)."""
    ox, oy = res.origin
    placed = _all_pads_on_board(res.pcb)
    for fp in res.board.footprints:
        if fp.ref not in placed:
            continue
        want = sorted((round(x - ox, 6), round(y - oy, 6)) for x, y in fp.pad_positions())
        got = sorted((round(x, 6), round(y, 6)) for x, y in placed[fp.ref])
        assert len(want) == len(got)
        assert all(math.dist(a, b) < 1e-6 for a, b in zip(want, got)), fp.ref


def test_mounting_holes_expose_screw_interfaces(res):
    pcb = res.pcb
    assert len(pcb.board.mounts) == 2
    assert {n for n in ("mount_1", "mount_2")} <= {a.name.value for a in pcb.board.anchors}


def test_imported_board_builds_and_passes_checks(res):
    assert show_dag(res.pcb)["DAG"]
    errors = [i for i in res.pcb.check() if i.get("severity") == "error"]
    assert errors == []


def test_header_keeps_its_port_and_mate_interfaces(res):
    j1 = next(p.component for p in res.pcb.placements if p.ref == "J1")
    assert "mate" in {a.name.value for a in j1.anchors}


# -- code emission ---------------------------------------------------------------


def test_python_round_trip_rebuilds_the_same_board(res, tmp_path):
    src = kicad_to_python(res)
    assert "def build() -> PCB:" in src and "with_pads(PinHeader(" in src
    path = tmp_path / "board.py"
    path.write_text(src)
    pcb = runpy.run_path(str(path))["build"]()
    a, b = _all_pads_on_board(res.pcb), _all_pads_on_board(pcb)
    assert a.keys() == b.keys()
    for ref in a:
        assert all(math.dist(p, q) < 1e-3 for p, q in zip(a[ref], b[ref])), ref
    assert [type(p.component).__name__ for p in pcb.placements] == [
        type(p.component).__name__ for p in res.pcb.placements
    ]
    assert len(pcb.board.mounts) == 2


# -- extending -------------------------------------------------------------------


def test_custom_rule_claims_a_footprint_when_it_fits():
    board = read_kicad_pcb(KICAD8)
    fp = board.footprint("U2")
    pads = mapping.kicad_pads_in_frame(fp, 0.0, 0.0, 0.0, "top")
    pads = [type(p)(p.x - fp.x, p.y - fp.y, p.drill, p.pad_diameter, p.name) for p in pads]
    pads = [type(p)(*rotate((p.x, p.y), -fp.rotation), p.drill, p.pad_diameter, p.name) for p in pads]

    @kicad_rule(r"^Weird_Part$", name="my-weird", first=True)
    def _weird(fp, m):
        return KicadPart("MyWeird", pads, body=(-2, 2, -2, 2))

    try:
        r = import_kicad_pcb(board)
        item = next(i for i in r.items if i.ref == "U2")
        assert (item.kind, item.rule) == ("library", "my-weird")
        assert item.rotation % 360 == pytest.approx(45.0)
    finally:
        mapping._RULES[:] = [x for x in mapping._RULES if x.name != "my-weird"]


def test_pads_mode_holes_keeps_only_drilled_lands():
    r = import_kicad_pcb(KICAD8, pads="holes")
    j1 = next(p for p in r.pcb.placements if p.ref == "J1")
    assert all(p.drill > 0 for p in j1.component.footprint().pads)


def test_compare_finds_a_shifted_header():
    """compare_boards aligns on the mounting holes and reports a header
    moved by 1 mm on an otherwise identical board."""
    r = import_kicad_pcb(KICAD8)
    moved = KICAD8.replace("(at 10 10)\n    (property \"Reference\" \"J1\")",
                           "(at 11 10)\n    (property \"Reference\" \"J1\")")
    assert moved != KICAD8
    other = import_kicad_pcb(moved)
    cmp = compare_boards(r.pcb, other)
    by_ref = {p.ref: p for p in cmp.parts}
    assert cmp.mount_error < 1e-6
    assert not by_ref["J1"].ok and by_ref["J1"].max_error == pytest.approx(1.0, abs=1e-3)


# -- the open-board registry ----------------------------------------------------------


def test_open_boards_are_pinned_and_licensed():
    from cadbuildr.electronics import boards

    for b in OPEN_BOARDS.values():
        assert re.fullmatch(r"[0-9a-f]{40}", b.commit), b.name
        assert b.path.endswith(".kicad_pcb") and b.repo.startswith("https://")
        assert b.license
        assert not b.compare or hasattr(boards, b.compare)


@pytest.mark.skipif(
    not os.environ.get("CADBUILDR_NETWORK_TESTS"), reason="set CADBUILDR_NETWORK_TESTS=1"
)
@pytest.mark.parametrize("name", ["arduino-uno", "arduino-mega-2560", "arduino-nano"])
def test_library_arduinos_match_their_kicad_layouts(name):
    from cadbuildr.electronics.kicad.sources import library_board, open_board

    cmp = compare_boards(library_board(name), open_board(name))
    # The re-creations swap in a USB-C port and a different barrel-jack
    # footprint; every header has to land on the pin.
    headers = [p for p in cmp.parts if p.ref not in ("J-USB", "J-PWR")]
    assert cmp.mount_error < 0.05
    assert headers and all(p.ok for p in headers), cmp.report()


# -- the header positions the comparison corrected ----------------------------------------


def _pin_xs(pcb, ref):
    return sorted(round(x, 3) for x, _ in _placement_holes(pcb)[ref])


def _grid(start, n):
    return [round(start + 2.54 * k, 3) for k in range(n)]


def test_uno_shield_headers_sit_on_the_r3_grid():
    from cadbuildr.electronics.boards import ArduinoUno

    uno = ArduinoUno()
    assert _pin_xs(uno, "J-D8-13") == _grid(-15.494, 10)
    assert _pin_xs(uno, "J-D0-7") == _grid(11.43, 8)
    assert _pin_xs(uno, "J-PWRHDR") == _grid(-6.35, 8)
    assert _pin_xs(uno, "J-ANALOG") == _grid(16.51, 6)
    assert sorted({x for x in _pin_xs(uno, "J-ICSP")}) == [29.337, 31.877]


def test_mega_headers_sit_on_the_r3_grid():
    from cadbuildr.electronics.boards import ArduinoMega

    mega = ArduinoMega()
    assert _pin_xs(mega, "J-D8-13") == _grid(-32.004, 10)
    assert _pin_xs(mega, "J-D0-7") == _grid(-5.08, 8)
    assert _pin_xs(mega, "J-COMM") == _grid(17.78, 8)
    assert _pin_xs(mega, "J-PWRHDR") == _grid(-22.86, 8)
    assert _pin_xs(mega, "J-A0-7") == _grid(0.0, 8)
    assert _pin_xs(mega, "J-A8-15") == _grid(22.86, 8)
    ys = sorted({round(y, 3) for _, y in _placement_holes(mega)["J-D22-53"]})
    assert ys == _grid(-19.05, 18)


def test_nano_rows_are_600_mil_apart():
    from cadbuildr.electronics.boards import ArduinoNano

    nano = ArduinoNano()
    xs = {round(x, 3) for ref in ("J1", "J2") for x, _ in _placement_holes(nano)[ref]}
    assert xs == {-7.62, 7.62}
