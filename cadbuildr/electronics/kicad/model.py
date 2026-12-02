"""Read a ``.kicad_pcb`` into plain dataclasses (KiCad 4 → 10).

Everything is converted to the CADbuildr convention on the way in:
millimetres, **+Y up** (KiCad's files are +Y down), rotations
counter-clockwise seen from the top. Footprint-local geometry stays in the
footprint's own (unrotated) frame, also +Y up; :meth:`KFootprint.to_board`
maps it onto the board, exactly as KiCad does
(``board = position + R(rotation) * local``).

Only what a mechanical model needs is read: the board outline
(``Edge.Cuts``), thickness, mask colour, and every footprint's pads, body
outline (``*.Fab`` / ``*.CrtYd``), 3D-model references and attributes.
Tracks, zones and nets are skipped.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Union

from .sexpr import Node, parse

Pt = tuple[float, float]


def _up(x: float, y: float) -> Pt:
    """KiCad file coordinates (+Y down) → CADbuildr (+Y up)."""
    return (float(x), -float(y))


def rotate(p: Pt, deg: float) -> Pt:
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


# -- graphics (outline primitives), all +Y up ---------------------------------


@dataclass
class Seg:
    a: Pt
    b: Pt


@dataclass
class Arc:
    """Circular arc from ``a`` through ``mid`` to ``b``."""

    a: Pt
    mid: Pt
    b: Pt


@dataclass
class CircleShape:
    center: Pt
    radius: float


Shape = Union[Seg, Arc, CircleShape]


def _arc_from_center(center: Pt, start: Pt, sweep_deg: float) -> Arc:
    """Arc from ``start`` around ``center`` by ``sweep_deg`` (CCW positive)."""
    rel = (start[0] - center[0], start[1] - center[1])
    m = rotate(rel, sweep_deg / 2.0)
    e = rotate(rel, sweep_deg)
    return Arc(
        start,
        (center[0] + m[0], center[1] + m[1]),
        (center[0] + e[0], center[1] + e[1]),
    )


def _bezier(p: list[Pt], n: int = 12) -> list[Seg]:
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append(
            (
                u**3 * p[0][0] + 3 * u * u * t * p[1][0] + 3 * u * t * t * p[2][0] + t**3 * p[3][0],
                u**3 * p[0][1] + 3 * u * u * t * p[1][1] + 3 * u * t * t * p[2][1] + t**3 * p[3][1],
            )
        )
    return [Seg(pts[i], pts[i + 1]) for i in range(n)]


def read_shapes(node: Node, prefix: str) -> list[Shape]:
    """The outline primitives of one ``gr_*`` / ``fp_*`` node (+Y up).

    KiCad 6+ arcs are ``(start)(mid)(end)``; KiCad 4/5 arcs are
    ``(start <centre>)(end <start point>)(angle <deg>)`` with positive
    angles clockwise on screen (so negative in +Y-up terms)."""
    kind = node.head[len(prefix) :]
    if kind == "line":
        return [Seg(_up(*node.xy("start")), _up(*node.xy("end")))]
    if kind == "arc":
        if node.child("mid") is not None:
            return [
                Arc(_up(*node.xy("start")), _up(*node.xy("mid")), _up(*node.xy("end")))
            ]
        angle = node.child("angle")
        center = _up(*node.xy("start"))
        start = _up(*node.xy("end"))
        return [_arc_from_center(center, start, -(angle.num(0) if angle else 90.0))]
    if kind == "circle":
        c = _up(*node.xy("center"))
        e = _up(*node.xy("end"))
        return [CircleShape(c, math.dist(c, e))]
    if kind == "rect":
        (x0, y0), (x1, y1) = _up(*node.xy("start")), _up(*node.xy("end"))
        corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        return [Seg(corners[i], corners[(i + 1) % 4]) for i in range(4)]
    if kind == "poly":
        pts_node = node.child("pts")
        if pts_node is None:
            return []
        out: list[Shape] = []
        verts: list = []
        for item in pts_node.children():
            if item.head == "xy":
                verts.append(_up(item.num(0), item.num(1)))
            elif item.head == "arc":
                verts.append(
                    Arc(_up(*item.xy("start")), _up(*item.xy("mid")), _up(*item.xy("end")))
                )
        # Expand into a closed chain of segments + arcs.
        pts: list[Pt] = []
        for v in verts:
            if isinstance(v, Arc):
                if pts and math.dist(pts[-1], v.a) > 1e-6:
                    out.append(Seg(pts[-1], v.a))
                out.append(v)
                pts.append(v.b)
            else:
                if pts:
                    out.append(Seg(pts[-1], v))
                pts.append(v)
        first = verts[0].a if verts and isinstance(verts[0], Arc) else (verts[0] if verts else None)
        if pts and first is not None and math.dist(pts[-1], first) > 1e-6:
            out.append(Seg(pts[-1], first))
        return [s for s in out if not (isinstance(s, Seg) and math.dist(s.a, s.b) < 1e-9)]
    if kind == "curve":
        p = [_up(it.num(0), it.num(1)) for it in node.child("pts").children("xy")]
        return _bezier(p) if len(p) == 4 else []
    return []


def _layer_of(node: Node) -> str:
    return node.value("layer", default="") or ""


def _bbox(points: list[Pt]) -> Optional[tuple[float, float, float, float]]:
    if not points:
        return None
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (min(xs), max(xs), min(ys), max(ys))


def _shape_points(shapes: list[Shape]) -> list[Pt]:
    pts: list[Pt] = []
    for s in shapes:
        if isinstance(s, Seg):
            pts += [s.a, s.b]
        elif isinstance(s, Arc):
            pts += [s.a, s.mid, s.b]
        else:
            cx, cy = s.center
            r = s.radius
            pts += [(cx - r, cy - r), (cx + r, cy + r)]
    return pts


# -- footprints ------------------------------------------------------------


@dataclass
class KPad:
    """One pad, in the footprint's local frame (+Y up)."""

    number: str
    kind: str  # thru_hole | smd | np_thru_hole | connect
    shape: str
    x: float
    y: float
    size: tuple[float, float]
    drill: float = 0.0  # round drill (min side of an oval slot)
    drill_slot: Optional[tuple[float, float]] = None

    @property
    def is_hole(self) -> bool:
        return self.drill > 0.0


@dataclass
class KFootprint:
    lib_id: str
    ref: str
    value: str
    x: float  # board, +Y up
    y: float
    rotation: float  # degrees, CCW seen from the top
    side: str  # "top" | "bottom"
    pads: list[KPad] = field(default_factory=list)
    fab_bbox: Optional[tuple[float, float, float, float]] = None  # local x0,x1,y0,y1
    courtyard_bbox: Optional[tuple[float, float, float, float]] = None
    models: list[str] = field(default_factory=list)
    attrs: set[str] = field(default_factory=set)
    edge_shapes: list[Shape] = field(default_factory=list)  # board frame

    @property
    def name(self) -> str:
        """Footprint name without its library (``R_0805_2012Metric``)."""
        return self.lib_id.split(":", 1)[-1]

    @property
    def library(self) -> str:
        return self.lib_id.split(":", 1)[0] if ":" in self.lib_id else ""

    @property
    def model_names(self) -> list[str]:
        """3D model file stems (``SOIC-8_3.9x4.9mm_P1.27mm``)."""
        out = []
        for m in self.models:
            stem = m.replace("\\", "/").rsplit("/", 1)[-1]
            out.append(stem.rsplit(".", 1)[0])
        return out

    def to_board(self, p: Pt) -> Pt:
        """Local footprint point → board point (+Y up)."""
        r = rotate(p, self.rotation)
        return (self.x + r[0], self.y + r[1])

    def pad_positions(self) -> list[Pt]:
        return [self.to_board((p.x, p.y)) for p in self.pads]


def _read_pad(n: Node) -> KPad:
    at = n.child("at")
    size = n.child("size")
    drill_node = n.child("drill")
    drill, slot = 0.0, None
    if drill_node is not None:
        a = drill_node.args
        if a and a[0] == "oval":
            w = float(a[1]) if len(a) > 1 else 0.0
            h = float(a[2]) if len(a) > 2 else w
            slot = (w, h)
            drill = min(w, h)
        elif a:
            try:
                drill = float(a[0])
            except ValueError:
                drill = 0.0
    lx, ly = _up(at.num(0), at.num(1)) if at else (0.0, 0.0)
    return KPad(
        number=n.arg(0, "") or "",
        kind=n.arg(1, "smd") or "smd",
        shape=n.arg(2, "rect") or "rect",
        x=lx,
        y=ly,
        size=(size.num(0), size.num(1, size.num(0))) if size else (0.0, 0.0),
        drill=drill,
        drill_slot=slot,
    )


def _read_footprint(n: Node) -> KFootprint:
    at = n.child("at")
    x, y = _up(at.num(0), at.num(1)) if at else (0.0, 0.0)
    rot = at.num(2) if at else 0.0
    layer = _layer_of(n)
    ref = value = ""
    for prop in n.children("property"):  # KiCad 8+
        if prop.arg(0) == "Reference":
            ref = prop.arg(1, "") or ""
        elif prop.arg(0) == "Value":
            value = prop.arg(1, "") or ""
    for t in n.children("fp_text"):  # KiCad 4-7
        if t.arg(0) == "reference" and not ref:
            ref = t.arg(1, "") or ""
        elif t.arg(0) == "value" and not value:
            value = t.arg(1, "") or ""
    attrs: set[str] = set()
    for a in n.children("attr"):
        attrs |= a.flags()
    fp = KFootprint(
        lib_id=n.arg(0, "") or "",
        ref=ref,
        value=value,
        x=x,
        y=y,
        rotation=rot,
        side="bottom" if layer.startswith("B.") else "top",
        pads=[_read_pad(p) for p in n.children("pad")],
        models=[m.arg(0, "") or "" for m in n.children("model") if "hide" not in m.flags()],
        attrs=attrs,
    )
    fab: list[Shape] = []
    crt: list[Shape] = []
    for g in n.children():
        if not g.head.startswith("fp_") or g.head == "fp_text":
            continue
        lay = _layer_of(g)
        if lay.endswith(".Fab"):
            fab += read_shapes(g, "fp_")
        elif lay.endswith(".CrtYd"):
            crt += read_shapes(g, "fp_")
        elif lay == "Edge.Cuts":
            for s in read_shapes(g, "fp_"):
                fp.edge_shapes.append(_shape_to_board(s, fp))
    fp.fab_bbox = _bbox(_shape_points(fab))
    fp.courtyard_bbox = _bbox(_shape_points(crt))
    return fp


def _shape_to_board(s: Shape, fp: KFootprint) -> Shape:
    if isinstance(s, Seg):
        return Seg(fp.to_board(s.a), fp.to_board(s.b))
    if isinstance(s, Arc):
        return Arc(fp.to_board(s.a), fp.to_board(s.mid), fp.to_board(s.b))
    return CircleShape(fp.to_board(s.center), s.radius)


# -- the board ---------------------------------------------------------------


@dataclass
class KBoard:
    path: str
    version: str
    generator: str
    thickness: float
    mask_color: str
    title: str
    edges: list[Shape]
    footprints: list[KFootprint]

    def footprint(self, ref: str) -> KFootprint:
        for f in self.footprints:
            if f.ref == ref:
                return f
        raise KeyError(f"no footprint {ref!r} on {self.path}")


_MASK_COLORS = {
    "green": "green",
    "red": "red",
    "blue": "blue",
    "black": "black",
    "white": "#f2f2f2",
    "yellow": "#d8b400",
    "purple": "#5b2a86",
    "matte black": "black",
}


def _read_mask_color(root: Node) -> str:
    setup = root.child("setup")
    stack = setup.child("stackup") if setup else None
    if stack is None:
        return ""
    for layer in stack.children("layer"):
        if layer.arg(0) == "F.Mask":
            col = (layer.value("color", default="") or "").strip()
            return _MASK_COLORS.get(col.lower(), col if col.startswith("#") else "")
    return ""


def read_kicad_pcb(source: Union[str, Path]) -> KBoard:
    """Parse a ``.kicad_pcb`` file (path, or its text) into a :class:`KBoard`."""
    text = str(source)
    path = "<string>"
    if not text.lstrip().startswith("("):
        path = str(source)
        text = Path(source).read_text(encoding="utf-8", errors="replace")
    root = Node(parse(text))
    if root.head != "kicad_pcb":
        raise ValueError(f"{path}: not a KiCad board (root is {root.head!r})")
    general = root.child("general")
    thickness = 1.6
    if general is not None and general.child("thickness") is not None:
        thickness = general.child("thickness").num(0, 1.6)
    title_block = root.child("title_block")
    title = (title_block.value("title", default="") or "") if title_block else ""
    edges: list[Shape] = []
    for g in root.children():
        if g.head.startswith("gr_") and _layer_of(g) == "Edge.Cuts":
            edges += read_shapes(g, "gr_")
    fps = [
        _read_footprint(n)
        for n in root.children()
        if n.head in ("footprint", "module")
    ]
    for f in fps:
        edges += f.edge_shapes
    return KBoard(
        path=path,
        version=root.value("version", default="") or "",
        generator=root.value("generator", default="") or "",
        thickness=thickness,
        mask_color=_read_mask_color(root),
        title=title,
        edges=edges,
        footprints=fps,
    )


__all__ = [
    "Seg",
    "Arc",
    "CircleShape",
    "Shape",
    "KPad",
    "KFootprint",
    "KBoard",
    "read_kicad_pcb",
    "read_shapes",
    "rotate",
]
