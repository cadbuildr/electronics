"""Turn a KiCad board into a CADbuildr :class:`~cadbuildr.electronics.PCB`.

``import_kicad_pcb("board.kicad_pcb")`` returns a :class:`KicadPCB`: a real
``PCB`` assembly (so it renders, has ``mount_*`` / ``port_*`` / ``top`` /
``bottom`` interfaces, and drops into :class:`PCBEnclosure`) built from

* the **Edge.Cuts outline** (lines, arcs, circles, polygons) with its inner
  cut-outs, and the board **thickness**;
* every footprint at its KiCad **position, rotation and side**, through
  ``PCB.place``, so its through-holes and slots are drilled from the pads;
* a **body** per footprint, in order of preference:

  1. its **STEP model** (``ImportStep``) with KiCad's model offset / rotation
     / scale (see :mod:`.models` for how paths are found);
  2. a **catalog stand-in** when the footprint is a package the catalog
     knows *and* the catalog land pattern matches the KiCad pads;
  3. a **box stand-in** sized from the footprint's fab / courtyard outline;

* ``MountingHole`` footprints as ``mount_<n>`` ``ScrewHole`` interfaces, and
  edge connectors (USB, RJ45, barrel jack, SD, wire-to-board) as inferred
  ``ConnectorPort``\\s.

Everything that was guessed or missing is listed in :attr:`KicadPCB.report`.
"""

from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Optional

from cadbuildr.foundation import FloatParameter, ImportStep, MoveBody, Point3D, Scale

from .._solids import add_box
from ..errors import ElectronicsError
from ..footprint import ElectronicComponent, Footprint, Pad
from ..pcb import PCB, Placement
from .models import ModelResolver
from .reader import KicadBoard, KicadFootprint, read_kicad_pcb

#: Paint of a box stand-in: a body whose 3D model was not found. Loud on
#: purpose, so a missing model is never mistaken for the real part.
STANDIN_COLOR = "#e8c000"

#: Height (mm) of a box stand-in, by footprint-name pattern (first match).
STANDIN_HEIGHTS: list[tuple[str, float]] = [
    (r"PinHeader|PinSocket|Header", 8.5),
    (r"RJ45|8P8C", 13.5),
    (r"BarrelJack|DC_?Jack", 11.0),
    (r"USB_A", 7.0),
    (r"USB_C|Type-?C", 3.2),
    (r"USB", 2.6),
    (r"CP_|Elec|Electrolytic", 8.0),
    (r"Crystal|HC49", 3.5),
    (r"Button|Switch|SW_", 4.0),
    (r"JST|PicoBlade|Molex|Connector", 5.0),
    (r"Module|ESP32|WROOM|WROVER", 3.2),
]
DEFAULT_STANDIN_HEIGHT = 1.0

#: Connector kinds inferred from footprint names, with mouth height (mm).
PORT_KINDS: list[tuple[str, str, float]] = [
    (r"USB[-_ ]?C\b|Type[-_ ]?C", "usb-c", 3.2),
    (r"USB[-_ ]?Micro|Micro[-_ ]?USB|MicroB", "usb-micro-b", 2.6),
    (r"USB[-_ ]?Mini|Mini[-_ ]?USB", "usb-mini-b", 4.0),
    (r"USB[-_ ]?A\b|USB_A_", "usb-a", 7.0),
    (r"RJ45|8P8C", "rj45", 13.5),
    (r"Barrel[-_ ]?Jack|DC[-_ ]?Jack|PJ-?0", "barrel-jack", 11.0),
    (r"micro[-_ ]?SD|uSD|SD[-_ ]?Card|TF[-_ ]?Card", "micro-sd", 1.8),
    (
        r"PicoBlade|JST|Molex_|Pico[-_ ]?Lock|\bSH[-_ ]?1|\bPH[-_ ]?2|\bXH[-_ ]?2",
        "wire-to-board",
        4.0,
    ),
]
#: A connector this close (mm) to the board edge is an edge connector.
PORT_EDGE_REACH = 3.0
#: Pads of a catalog land pattern must sit this close (mm) to the KiCad pads.
CATALOG_PAD_TOL = 0.35


@dataclass
class ImportReport:
    """What :func:`import_kicad_pcb` did with each footprint, and what it guessed."""

    source: str = ""
    kicad_version: int = 0
    generator: str = ""
    size: tuple[float, float] = (0.0, 0.0)
    thickness: float = 0.0
    outline_vertices: int = 0
    outline_arcs: int = 0
    cutouts: int = 0
    footprints: int = 0
    #: ref -> "step" | "catalog:<package>" | "box" | "none"
    bodies: dict[str, str] = field(default_factory=dict)
    #: ref -> the model path(s) that could not be found
    missing_models: dict[str, list[str]] = field(default_factory=dict)
    #: ref -> why it got no 3D body (dnp, no model and no outline...)
    skipped: dict[str, str] = field(default_factory=dict)
    #: (x, y, diameter) of every mounting hole and where it came from
    mounting_holes: list[tuple[float, float, float, str]] = field(default_factory=list)
    #: ref -> (kind, edge) of every inferred connector port
    ports: dict[str, tuple[str, str]] = field(default_factory=dict)
    #: footprint side counts
    sides: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def count(self, prefix: str) -> int:
        return sum(1 for v in self.bodies.values() if v.startswith(prefix))

    @property
    def coverage(self) -> float:
        """Share of placed bodies that are the real STEP model."""
        n = len(self.bodies)
        return self.count("step") / n if n else 0.0

    def summary(self) -> str:
        w, h = self.size
        lines = [
            f"{self.source} (KiCad file version {self.kicad_version})",
            f"  board {w:.2f} x {h:.2f} x {self.thickness:g} mm, outline "
            f"{self.outline_vertices} vertices ({self.outline_arcs} arcs), {self.cutouts} cut-outs",
            f"  {self.footprints} footprints ({', '.join(f'{k} {v}' for k, v in sorted(self.sides.items()))})",
            f"  bodies: {self.count('step')} STEP, {self.count('catalog')} catalog stand-ins, "
            f"{self.count('box')} box stand-ins, {len(self.skipped)} without body "
            f"({self.coverage:.0%} real models)",
            f"  {len(self.mounting_holes)} mounting holes, {len(self.ports)} connector ports (inferred)",
        ]
        if self.missing_models:
            lines.append(
                "  missing models: "
                + ", ".join(
                    f"{r} ({os.path.basename(p[0])})"
                    for r, p in sorted(self.missing_models.items())
                )
            )
        lines += [f"  warning: {w}" for w in self.warnings]
        return "\n".join(lines)

    def __str__(self) -> str:
        return self.summary()


# -- bodies -------------------------------------------------------------------


def _p3(x: float, y: float, z: float) -> Any:
    return Point3D(
        x=FloatParameter(value=float(x)),
        y=FloatParameter(value=float(y)),
        z=FloatParameter(value=float(z)),
    )


def model_operation(step: Any, offset, rotate, scale) -> Any:
    """``step`` placed by a KiCad model transform.

    KiCad draws a model as ``T(offset) . Rz(-rz) . Ry(-ry) . Rx(-rx) . S``
    (rotation angles are negated), in the footprint's library frame with +Y
    up and z = 0 on the board's top face.
    """
    op = step
    sx, sy, sz = (float(s) for s in scale)
    if max(abs(sx - 1), abs(sy - 1), abs(sz - 1)) > 1e-9:
        op = Scale(shape=op, factor=FloatParameter(value=(sx + sy + sz) / 3.0))
    rx, ry, rz = (float(a) for a in rotate)
    for angle, axis in ((-rx, (1, 0, 0)), (-ry, (0, 1, 0))):
        if abs(angle) > 1e-9:
            op = MoveBody(
                shape=op,
                rotation_angle=FloatParameter(value=angle),
                rotation_axis=_p3(*axis),
            )
    ox, oy, oz = (float(v) for v in offset)
    if abs(rz) > 1e-9 or max(abs(ox), abs(oy), abs(oz)) > 1e-12 or op is step:
        op = MoveBody(
            shape=op,
            translation=_p3(ox, oy, oz),
            rotation_angle=FloatParameter(value=-rz),
            rotation_axis=_p3(0, 0, 1),
        )
    return op


def _imported_footprint(fp: KicadFootprint) -> Footprint:
    """The KiCad land pattern as a library :class:`Footprint` (component frame):
    round drills as through-hole pads, oval drills as slot cut-outs, SMD pads
    as lands."""
    pads: list[Pad] = []
    cutouts: list[tuple[float, float, float, float]] = []
    for p in fp.pads:
        land = max(p.size) if p.size else 0.0
        if p.slot is not None:
            w, h = p.slot
            quarter = round(p.angle / 90.0) % 2
            if abs(p.angle / 90.0 - round(p.angle / 90.0)) > 1e-3:
                w = h = min(w, h)  # slanted slot: keep the round part
                pads.append(Pad(p.x, p.y, drill=w, pad_diameter=land, name=p.name))
                continue
            if quarter:
                w, h = h, w
            cutouts.append((p.x, p.y, w, h))
            pads.append(
                Pad(
                    p.x, p.y, drill=0.0, pad_diameter=min(p.size or (w, h)), name=p.name
                )
            )
        elif p.drill > 0:
            pads.append(Pad(p.x, p.y, drill=p.drill, pad_diameter=land, name=p.name))
        elif p.kind == "smd":
            pads.append(
                Pad(
                    p.x,
                    p.y,
                    drill=0.0,
                    pad_diameter=min(p.size) if p.size else 0.0,
                    name=p.name,
                )
            )
    return Footprint(name=fp.name, pads=pads, courtyard=(0.0, 0.0), cutouts=cutouts)


def _standin_height(name: str) -> float:
    for pattern, h in STANDIN_HEIGHTS:
        if re.search(pattern, name, re.IGNORECASE):
            return h
    return DEFAULT_STANDIN_HEIGHT


class KicadComponent(ElectronicComponent):
    """One KiCad footprint as a placeable component: its imported land
    pattern plus a body (STEP model or box stand-in).

    ``body`` is ``"step"``, ``"box"`` or ``"none"``.
    """

    def __init__(
        self, fp: KicadFootprint, footprint: Footprint, body: str, operations=()
    ):
        super().__init__()
        self.kicad = fp
        self.body = body
        self.ref = fp.ref
        self.value = fp.value
        self.package = fp.name
        self._footprint = footprint
        for op in operations:
            self.add_operation(op)
        if body == "box":
            x0, x1, y0, y1 = fp.body_box
            add_box(
                self,
                x1 - x0,
                y1 - y0,
                _standin_height(fp.lib_id),
                cx=(x0 + x1) / 2,
                cy=(y0 + y1) / 2,
            )
            self.paint(STANDIN_COLOR)

    def footprint(self) -> Footprint:
        return self._footprint


# -- ports --------------------------------------------------------------------


def _port_kind(fp: KicadFootprint) -> Optional[tuple[str, float]]:
    text = f"{fp.lib_id} {fp.value} {fp.descr}"
    for pattern, kind, height in PORT_KINDS:
        if re.search(pattern, text, re.IGNORECASE):
            return kind, height
    return None


def _infer_port(
    comp: ElectronicComponent, fp: KicadFootprint, size: tuple[float, float]
) -> Optional[tuple[str, str]]:
    """Add a ``ConnectorPort`` on ``comp`` if ``fp`` is a connector near a
    board edge; returns (kind, edge) or ``None``."""
    found = _port_kind(fp)
    box = fp.body_box
    if not found or box is None:
        return None
    kind, height = found
    x0, x1, y0, y1 = box
    corners = [fp.to_board(x, y) for x in (x0, x1) for y in (y0, y1)]
    bx0, bx1 = min(c[0] for c in corners), max(c[0] for c in corners)
    by0, by1 = min(c[1] for c in corners), max(c[1] for c in corners)
    hw, hh = size[0] / 2.0, size[1] / 2.0
    gaps = {
        "right": (hw - bx1, (1.0, 0.0)),
        "left": (bx0 + hw, (-1.0, 0.0)),
        "top": (hh - by1, (0.0, 1.0)),
        "bottom": (by0 + hh, (0.0, -1.0)),
    }
    edge, (gap, (nx, ny)) = min(gaps.items(), key=lambda kv: kv[1][0])
    if gap > PORT_EDGE_REACH:
        return None
    # mouth: centre of the courtyard face toward that edge, half height up
    mx = bx1 if nx > 0 else bx0 if nx < 0 else (bx0 + bx1) / 2.0
    my = by1 if ny > 0 else by0 if ny < 0 else (by0 + by1) / 2.0
    width = (by1 - by0) if nx else (bx1 - bx0)
    # board -> component frame (inverse of fp.to_board, plus z)
    t = math.radians(fp.rotation)
    c, s = math.cos(t), math.sin(t)
    dx, dy = mx - fp.x, my - fp.y
    if fp.side == "top":
        lx, ly = dx * c + dy * s, -dx * s + dy * c
        ox, oy = nx * c + ny * s, -nx * s + ny * c
    else:
        lx, ly = dx * c + dy * s, dx * s - dy * c
        ox, oy = nx * c + ny * s, nx * s - ny * c
    comp.add_port(kind, width, height, (lx, ly, height / 2.0), (ox, oy, 0.0))
    return kind, edge


# -- the board ------------------------------------------------------------------


#: Drill range (mm) of a hole that takes a screw: M2 clearance to M6.
MOUNT_DRILL = (1.9, 6.5)


def _mounting_hole(fp: KicadFootprint):
    """The screw hole of a mounting-hole footprint, or ``None``.

    A footprint is a mounting hole when its name says so (``MountingHole``,
    ref ``MH<n>`` / ``H<n>``), or — inferred — when it has no 3D model and
    is one screw-sized hole with at most a ring of small pads/vias around it.
    """
    holes = [p for p in fp.pads if p.is_hole]
    if not holes:
        return None
    big = max(holes, key=lambda p: p.drill or min(p.slot or (0.0, 0.0)))
    d = big.drill or min(big.slot or (0.0, 0.0))
    named = re.search(
        r"MountingHole|Mounting_Hole", fp.lib_id, re.IGNORECASE
    ) or re.match(r"^(MH|H)\d+$", fp.ref or "")
    if named and d >= 1.0:
        return big
    if fp.models or not (MOUNT_DRILL[0] <= d <= MOUNT_DRILL[1]):
        return None
    reach = d / 2.0 + 1.5
    if all(math.hypot(p.x - big.x, p.y - big.y) <= reach for p in fp.pads):
        return big
    return None


def _catalog_match(
    fp: KicadFootprint, footprint: Footprint, catalog: Any
) -> Optional[Any]:
    """A catalog component whose land pattern matches ``fp``'s pads, or None."""
    # the footprint name, or the stem of its (standard-library) model file
    names = {fp.name} | {
        os.path.splitext(os.path.basename(m.path.replace("\\", "/")))[0]
        for m in fp.models
    }
    for pkg in catalog.packages.values():
        kfp = (pkg.kicad_fp or "").split(":", 1)[-1]
        if not kfp or kfp not in names:
            continue
        comp = pkg.build()
        ref_pads = comp.footprint().pads
        mine = [p for p in footprint.pads]
        if len(ref_pads) != len(mine):
            return None
        for rp in ref_pads:
            if min(math.hypot(rp.x - p.x, rp.y - p.y) for p in mine) > CATALOG_PAD_TOL:
                return None
        return comp
    return None


class KicadPCB(PCB):
    """A :class:`PCB` read from a KiCad board. Build it with
    :func:`import_kicad_pcb`; :attr:`report` lists what was imported,
    stood in for, or guessed."""

    def __init__(
        self,
        board: KicadBoard,
        model_dirs: Iterable[str | os.PathLike] = (),
        variables: Optional[Mapping[str, str]] = None,
        color: str = "green",
        show_pads: bool = False,
        stand_ins: bool = True,
        use_catalog: bool = True,
        name: Optional[str] = None,
    ):
        w, h = board.size
        super().__init__(
            width=w,
            height=h,
            thickness=board.thickness,
            color=color,
            name=name or (board.path.stem if board.path else "KiCad board"),
            show_pads=show_pads,
            outline=board.outline,
        )
        self.kicad = board
        report = ImportReport(
            source=str(board.path.name if board.path else "<stream>"),
            kicad_version=board.version,
            generator=board.generator,
            size=(w, h),
            thickness=board.thickness,
            outline_vertices=len(board.outline),
            outline_arcs=sum(1 for v in board.outline if len(v) > 2 and v[2]),
            cutouts=len(board.cutouts) + len(board.edge_holes),
            footprints=len(board.footprints),
            warnings=list(board.warnings),
        )
        self.report = report
        for loop in board.cutouts:
            self.board.cut_outline(loop)
        for x, y, d in board.edge_holes:
            if 2.0 <= d <= 6.5:
                self.mounting_hole(x, y, d)
                report.mounting_holes.append((x, y, d, "Edge.Cuts circle"))
            else:
                self.board.drill(x, y, d)

        resolver = ModelResolver(
            board.path.parent if board.path else None,
            model_dirs,
            variables,
            board.embedded,
        )
        catalog = None
        if use_catalog:
            from ..catalog import Catalog

            catalog = Catalog.load()
        steps: dict[str, Any] = {}  # one ImportStep node per model file
        used_refs: set[str] = set()

        for fp in board.footprints:
            report.sides[fp.side] = report.sides.get(fp.side, 0) + 1
            ref = fp.ref or fp.name
            if ref in used_refs or not ref or ref.startswith("#"):
                ref = f"{ref or 'FP'}_{len(used_refs) + 1}"
            used_refs.add(ref)

            hole = _mounting_hole(fp)
            if hole is not None:
                x, y = fp.to_board(hole.x, hole.y)
                d = hole.drill or min(hole.slot or (3.2, 3.2))
                self.mounting_hole(x, y, d)
                report.mounting_holes.append((x, y, d, f"{ref} ({fp.name})"))
                # the ring of vias / small holes around it, if any
                for p in fp.pads:
                    if p is not hole and p.drill > 0:
                        self.board.drill(*fp.to_board(p.x, p.y), p.drill)
                continue

            footprint = _imported_footprint(fp)
            ops: list[Any] = []
            missing: list[str] = []
            for m in fp.models:
                if m.hidden:
                    continue
                found = resolver.resolve(m.path)
                if found is None:
                    missing.append(m.path)
                    continue
                if found.source not in steps:
                    steps[found.source] = ImportStep.from_text(found.text, found.label)
                ops.append(
                    model_operation(steps[found.source], m.offset, m.rotate, m.scale)
                )
            if missing:
                report.missing_models[ref] = missing

            if "dnp" in fp.attrs:
                comp, kind = KicadComponent(fp, footprint, "none"), "none"
                report.skipped[ref] = "do not populate"
            elif ops:
                comp, kind = KicadComponent(fp, footprint, "step", ops), "step"
            else:
                comp = None
                if stand_ins and catalog is not None:
                    comp = _catalog_match(fp, footprint, catalog)
                    if comp is not None:
                        comp.footprint = (
                            lambda fp_=footprint: fp_
                        )  # drill the KiCad pads
                        comp.kicad = fp
                        kind = f"catalog:{comp.package}"
                if comp is None and stand_ins and fp.body_box and fp.models:
                    comp, kind = KicadComponent(fp, footprint, "box"), "box"
                if comp is None:
                    comp, kind = KicadComponent(fp, footprint, "none"), "none"
                    report.skipped[ref] = (
                        "no 3D model and no outline"
                        if fp.models
                        else "no 3D model in the footprint"
                    )
            if kind == "none":
                # No body to seat: still drill its holes into the board.
                for p in fp.pads:
                    x, y = fp.to_board(p.x, p.y)
                    if p.drill > 0:
                        self.board.drill(x, y, p.drill)
                    elif p.slot is not None:
                        self.board.drill(x, y, min(p.slot))
                        report.warnings.append(
                            f"{ref}: slot of a body-less footprint drilled round"
                        )
                continue

            comp.name.value = ref  # the viewer tree shows reference designators
            port = _infer_port(comp, fp, (w, h)) if kind != "none" else None
            if port:
                report.ports[ref] = port
            comp.add_seat()
            self.place(comp, ref, fp.x, fp.y, fp.rotation, fp.side)
            if kind != "none":
                report.bodies[ref] = kind
        report.warnings += sorted(set(resolver.notes))

    # Imported footprints have their own origin (often pin 1), so the
    # courtyard check uses the real fab / courtyard box, not a centred one.
    def courtyard_box(self, placement: Placement) -> tuple[float, float, float, float]:
        fp = getattr(placement.component, "kicad", None)
        box = fp.courtyard or fp.fab if fp is not None else None
        if box is None:
            return super().courtyard_box(placement)
        x0, x1, y0, y1 = box
        pts = [fp.to_board(x, y) for x in (x0, x1) for y in (y0, y1)]
        return (
            min(p[0] for p in pts),
            max(p[0] for p in pts),
            min(p[1] for p in pts),
            max(p[1] for p in pts),
        )


def import_kicad_pcb(
    source: Any,
    model_dirs: Iterable[str | os.PathLike] = (),
    variables: Optional[Mapping[str, str]] = None,
    color: str = "green",
    show_pads: bool = False,
    stand_ins: bool = True,
    use_catalog: bool = True,
    name: Optional[str] = None,
) -> KicadPCB:
    """Read a ``.kicad_pcb`` (path or open file) into a :class:`KicadPCB`.

    Args:
        source: the board file, read like ``open()`` reads it.
        model_dirs: folders searched for 3D models (e.g. a checkout of
            KiCad's ``kicad-packages3D``), as ``<lib>.3dshapes/<file>`` or
            ``<file>``.
        variables: values for path variables (``KICAD9_3DMODEL_DIR``...);
            the environment is used for the rest, ``KIPRJMOD`` is the board's
            folder.
        color: solder-mask colour.
        show_pads: paint copper lands (off by default: a dense board has
            hundreds of pads and lands are cosmetic). Holes are always drilled.
        stand_ins: give footprints without a model a catalog or box body.
        use_catalog: allow catalog stand-ins (needs a matching land pattern).
        name: assembly name (default: the file name).

    Raises:
        KicadFormatError: not a KiCad board, or no closed Edge.Cuts outline.
    """
    board = read_kicad_pcb(source)
    return KicadPCB(
        board,
        model_dirs=model_dirs,
        variables=variables,
        color=color,
        show_pads=show_pads,
        stand_ins=stand_ins,
        use_catalog=use_catalog,
        name=name,
    )


__all__ = [
    "ImportReport",
    "KicadComponent",
    "KicadPCB",
    "import_kicad_pcb",
    "model_operation",
    "STANDIN_COLOR",
]
