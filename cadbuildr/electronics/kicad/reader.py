"""Read a ``.kicad_pcb`` file into plain data: board outline and cut-outs,
thickness, and every footprint with its pads, outline layers and 3D models.

All coordinates come out in **board-centred millimetres with +Y up** (the
CADbuildr convention), not KiCad's page coordinates (+Y down): the centre of
the outline's bounding box is the origin. Both the KiCad 5 format
(``module``, version 2017...) and KiCad 6-10 (``footprint``) are read.

Footprint-local data (pads, courtyard) is given in the **component frame**
``PCB.place`` uses, so that ``PCB.place(part, ref, x, y, rotation, side)``
puts every pad back exactly where the KiCad file has it:

* top side: KiCad local ``(x, y)`` -> ``(x, -y)``;
* bottom side: KiCad stores flipped footprints already mirrored, and
  ``PCB.place`` mirrors bottom parts again, so local ``(x, y)`` is kept as is
  — which is also the library (top-view) frame the 3D model is drawn in.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from .sexpr import (
    KicadFormatError,
    Node,
    child,
    children,
    flags,
    head,
    parse,
    value,
    xy,
)

INCH = 25.4
EDGE_LAYER = "Edge.Cuts"
_JOIN_TOL = (0.005, 0.02, 0.1)  # mm, tried in turn when chaining outline edges


# -- data model ---------------------------------------------------------------


@dataclass
class KicadPad:
    """One pad, in the component frame (see module doc)."""

    name: str
    kind: str  # thru_hole | np_thru_hole | smd | connect
    shape: str
    x: float
    y: float
    size: tuple[float, float]
    drill: float = 0.0  # round drill diameter (0 = none)
    slot: Optional[tuple[float, float]] = None  # oval drill (w, h), pad-aligned
    angle: float = 0.0  # pad angle relative to the footprint, degrees

    @property
    def is_hole(self) -> bool:
        return self.drill > 0.0 or self.slot is not None


@dataclass
class KicadModel:
    """A 3D model reference of a footprint (KiCad's ``(model ...)``)."""

    path: str
    offset: tuple[float, float, float] = (0.0, 0.0, 0.0)  # mm
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0)
    rotate: tuple[float, float, float] = (0.0, 0.0, 0.0)  # degrees
    hidden: bool = False


@dataclass
class KicadFootprint:
    """One placed footprint, in board-centred mm (+Y up)."""

    ref: str
    value: str
    lib_id: str
    x: float
    y: float
    rotation: float  # degrees, counter-clockwise seen from the top
    side: str  # "top" | "bottom"
    pads: list[KicadPad] = field(default_factory=list)
    models: list[KicadModel] = field(default_factory=list)
    attrs: set[str] = field(default_factory=set)
    #: the footprint's description and keywords (``descr`` / ``tags``)
    descr: str = ""
    #: courtyard / fab bounding box in the component frame: (x0, x1, y0, y1)
    courtyard: Optional[tuple[float, float, float, float]] = None
    fab: Optional[tuple[float, float, float, float]] = None

    @property
    def name(self) -> str:
        """Footprint name without the library nickname."""
        return self.lib_id.split(":", 1)[-1]

    @property
    def body_box(self) -> Optional[tuple[float, float, float, float]]:
        """Best-known body extent in the component frame: fab outline, then
        courtyard, then the pads' bounding box."""
        if self.fab:
            return self.fab
        if self.courtyard:
            return self.courtyard
        if self.pads:
            xs = [p.x + s * p.size[0] / 2 for p in self.pads for s in (-1, 1)]
            ys = [p.y + s * p.size[1] / 2 for p in self.pads for s in (-1, 1)]
            return min(xs), max(xs), min(ys), max(ys)
        return None

    def to_board(self, lx: float, ly: float) -> tuple[float, float]:
        """A component-frame point in board coordinates (inverse of the
        frame mapping above + ``PCB.place``'s pose)."""
        t = math.radians(self.rotation)
        c, s = math.cos(t), math.sin(t)
        if self.side == "top":
            return self.x + lx * c - ly * s, self.y + lx * s + ly * c
        return self.x + lx * c + ly * s, self.y + lx * s - ly * c


@dataclass
class KicadBoard:
    """Everything the importer needs from one ``.kicad_pcb`` file."""

    path: Optional[Path]
    version: int
    generator: str
    thickness: float
    #: outline as ``(x, y)`` / ``(x, y, bulge)`` vertices, counter-clockwise
    outline: list[tuple]
    #: inner closed loops (cut-outs), same vertex format
    cutouts: list[list[tuple]]
    #: round inner holes drawn on Edge.Cuts: (x, y, diameter)
    edge_holes: list[tuple[float, float, float]]
    footprints: list[KicadFootprint]
    #: name -> raw bytes (still compressed) of embedded files (KiCad 9+)
    embedded: dict[str, str] = field(default_factory=dict)
    #: KiCad page coordinates of the board origin (outline box centre)
    page_origin: tuple[float, float] = (0.0, 0.0)
    warnings: list[str] = field(default_factory=list)

    @property
    def bounds(self) -> tuple[float, float, float, float]:
        xs = [v[0] for v in self.outline]
        ys = [v[1] for v in self.outline]
        return min(xs), max(xs), min(ys), max(ys)

    @property
    def size(self) -> tuple[float, float]:
        x0, x1, y0, y1 = self.bounds
        return x1 - x0, y1 - y0


# -- geometry helpers ---------------------------------------------------------


def _rot(x: float, y: float, deg: float) -> tuple[float, float]:
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    return x * c - y * s, x * s + y * c


def _arc_from_three(p0, pm, p1) -> float:
    """Signed sweep (radians, CCW > 0) of the arc p0 -> pm -> p1 (+Y up)."""
    ax, ay = p0
    bx, by = pm
    cx, cy = p1
    d = 2.0 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-12:
        return 0.0  # collinear: a straight edge
    ux = (
        (ax * ax + ay * ay) * (by - cy)
        + (bx * bx + by * by) * (cy - ay)
        + (cx * cx + cy * cy) * (ay - by)
    ) / d
    uy = (
        (ax * ax + ay * ay) * (cx - bx)
        + (bx * bx + by * by) * (ax - cx)
        + (cx * cx + cy * cy) * (bx - ax)
    ) / d
    a0 = math.atan2(ay - uy, ax - ux)
    am = math.atan2(by - uy, bx - ux)
    a1 = math.atan2(cy - uy, cx - ux)
    tau = 2.0 * math.pi
    ccw = (a1 - a0) % tau
    mid = (am - a0) % tau
    return ccw if mid < ccw else -(tau - ccw)


@dataclass
class _Edge:
    """An outline edge: a segment (bulge 0) or arc, or a full circle."""

    p0: tuple[float, float]
    p1: tuple[float, float]
    bulge: float = 0.0
    circle: Optional[tuple[float, float, float]] = None  # (cx, cy, r)

    def reversed(self) -> "_Edge":
        return _Edge(self.p1, self.p0, -self.bulge)


def _bulge(sweep: float) -> float:
    return math.tan(sweep / 4.0)


def _bezier(pts: list[tuple[float, float]], n: int = 12) -> list[tuple[float, float]]:
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = pts
    out = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3
        out.append(
            (a * x0 + b * x1 + c * x2 + d * x3, a * y0 + b * y1 + c * y2 + d * y3)
        )
    return out


def _loop_area(verts: list[tuple]) -> float:
    """Signed area (CCW > 0) of a vertex loop, arcs included."""
    area = 0.0
    n = len(verts)
    for i in range(n):
        x0, y0 = verts[i][0], verts[i][1]
        x1, y1 = verts[(i + 1) % n][0], verts[(i + 1) % n][1]
        area += (x0 * y1 - x1 * y0) / 2.0
        b = verts[i][2] if len(verts[i]) > 2 else 0.0
        if b:
            sweep = 4.0 * math.atan(b)
            chord = math.hypot(x1 - x0, y1 - y0)
            r = chord / (2.0 * math.sin(abs(sweep) / 2.0))
            seg = r * r / 2.0 * (abs(sweep) - math.sin(abs(sweep)))
            area += math.copysign(seg, sweep)
    return area


def _reverse_loop(verts: list[tuple]) -> list[tuple]:
    """The same loop walked the other way (bulges move and change sign)."""
    n = len(verts)
    out = []
    for i in range(n - 1, -1, -1):
        prev = verts[i - 1]  # the edge prev -> verts[i] becomes verts[i] -> prev
        b = prev[2] if len(prev) > 2 else 0.0
        out.append((verts[i][0], verts[i][1], -b) if b else (verts[i][0], verts[i][1]))
    return out


def _chain(edges: list[_Edge], tol: float) -> tuple[list[list[_Edge]], list[_Edge]]:
    """Join edges end to end into closed loops; return (loops, leftovers)."""
    pool = list(edges)
    loops: list[list[_Edge]] = []

    def close(a, b):
        return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol

    while pool:
        loop = [pool.pop(0)]
        while not close(loop[-1].p1, loop[0].p0):
            tail = loop[-1].p1
            for i, e in enumerate(pool):
                if close(e.p0, tail):
                    loop.append(pool.pop(i))
                    break
                if close(e.p1, tail):
                    loop.append(pool.pop(i).reversed())
                    break
            else:
                return loops, [*(e for lp in [loop] for e in lp), *pool]
        loops.append(loop)
    return loops, []


def _loop_vertices(loop: list[_Edge]) -> list[tuple]:
    return [
        (e.p0[0], e.p0[1], e.bulge) if e.bulge else (e.p0[0], e.p0[1]) for e in loop
    ]


# -- the reader ---------------------------------------------------------------


class _Reader:
    def __init__(self, root: Node, path: Optional[Path]):
        if head(root) != "kicad_pcb":
            raise KicadFormatError(
                f"{path or 'input'}: not a KiCad board (expected '(kicad_pcb', got '({head(root)}')"
            )
        self.root = root
        self.path = path
        self.version = int(value(root, "version", "0") or 0)
        self.legacy = self.version < 20200000  # KiCad 5 and older
        self.warnings: list[str] = []

    # page (+Y down) -> +Y up, before centring
    @staticmethod
    def up(p: tuple[float, float]) -> tuple[float, float]:
        return p[0], -p[1]

    def _layer(self, node: Node) -> str:
        return str(value(node, "layer", "") or "")

    # -- graphics on a layer, as edges in +Y-up page coordinates --------------

    def _graphic_edges(self, g: Node, place) -> list[_Edge]:
        """Edges of one gr_*/fp_* item; ``place`` maps a raw (x, y) to +Y up."""
        kind = head(g).split("_", 1)[-1]
        if kind == "line":
            return [_Edge(place(xy(child(g, "start"))), place(xy(child(g, "end"))))]
        if kind == "rect":
            (x0, y0), (x1, y1) = xy(child(g, "start")), xy(child(g, "end"))
            pts = [place(p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
            return [_Edge(pts[i], pts[(i + 1) % 4]) for i in range(4)]
        if kind == "circle":
            c = place(xy(child(g, "center")))
            e = place(xy(child(g, "end")))
            r = math.hypot(e[0] - c[0], e[1] - c[1])
            return [_Edge((c[0] + r, c[1]), (c[0] + r, c[1]), circle=(c[0], c[1], r))]
        if kind == "arc":
            if child(g, "mid") is not None:  # KiCad 6+: start / mid / end
                p0 = place(xy(child(g, "start")))
                pm = place(xy(child(g, "mid")))
                p1 = place(xy(child(g, "end")))
                return [_Edge(p0, p1, _bulge(_arc_from_three(p0, pm, p1)))]
            # KiCad 5: (start = centre) (end = arc start) (angle = sweep). The
            # sweep turns +angle in the page's own (+Y down) axes, i.e.
            # clockwise on screen; ``place`` mirrors Y, so it is -angle once
            # +Y is up. (``place`` is a rotation + Y mirror, never a scale.)
            c_raw = xy(child(g, "start"))
            s_raw = xy(child(g, "end"))
            ang = float(value(g, "angle", "0"))
            ex, ey = _rot(s_raw[0] - c_raw[0], s_raw[1] - c_raw[1], ang)
            e_raw = (c_raw[0] + ex, c_raw[1] + ey)
            return [_Edge(place(s_raw), place(e_raw), _bulge(-math.radians(ang)))]
        if kind in ("poly", "curve"):
            pts_node = child(g, "pts")
            if pts_node is None:
                return []
            edges: list[_Edge] = []
            if kind == "curve":
                raw = [xy(p) for p in children(pts_node, "xy")]
                pts = [place(p) for p in _bezier(raw)]
                return [_Edge(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
            seq: list[tuple] = []  # (point, bulge to next)
            for item in pts_node[1:]:
                if head(item) == "xy":
                    seq.append((place(xy(item)), 0.0))
                elif head(item) == "arc":
                    p0 = place(xy(child(item, "start")))
                    pm = place(xy(child(item, "mid")))
                    p1 = place(xy(child(item, "end")))
                    seq.append((p0, _bulge(_arc_from_three(p0, pm, p1))))
                    seq.append((p1, 0.0))
            for i, (p, b) in enumerate(seq):
                q = seq[(i + 1) % len(seq)][0]
                if math.hypot(q[0] - p[0], q[1] - p[1]) > 1e-9:
                    edges.append(_Edge(p, q, b))
            return edges
        return []

    # -- footprints -----------------------------------------------------------

    def _footprint_nodes(self) -> list[Node]:
        return children(self.root, "footprint") + children(self.root, "module")

    @staticmethod
    def _text(fp: Node, which: str) -> str:
        for prop in children(fp, "property"):
            if len(prop) > 2 and str(prop[1]).lower() == which:
                return str(prop[2])
        for t in children(fp, "fp_text"):
            if len(t) > 2 and str(t[1]) == which:
                return str(t[2])
        return ""

    def _model(self, m: Node) -> KicadModel:
        def triple(key: str, scale: float = 1.0, default=(0.0, 0.0, 0.0)):
            node = child(m, key)
            v = child(node, "xyz") if node is not None else None
            if v is None:
                return default
            return tuple(float(a) * scale for a in v[1:4])

        if child(m, "offset") is not None:
            offset = triple("offset")
        else:  # KiCad 5 ``(at (xyz ...))`` is in inches
            offset = triple("at", INCH)
        hidden = "hide" in flags(m) or str(value(m, "hide", "no")) == "yes"
        return KicadModel(
            path=str(m[1]),
            offset=offset,  # type: ignore[arg-type]
            scale=triple("scale", default=(1.0, 1.0, 1.0)),  # type: ignore[arg-type]
            rotate=triple("rotate"),  # type: ignore[arg-type]
            hidden=hidden,
        )

    def footprints(self) -> tuple[list[KicadFootprint], list[_Edge]]:
        """Footprints (page coords, +Y up, not centred yet) and the Edge.Cuts
        edges they carry."""
        out: list[KicadFootprint] = []
        edge_cuts: list[_Edge] = []
        for fp in self._footprint_nodes():
            at = child(fp, "at")
            fx, fy = float(at[1]), float(at[2])
            rot = float(at[3]) if len(at) > 3 else 0.0
            layer = self._layer(fp)
            side = "bottom" if layer.startswith("B.") else "top"

            def local(p: tuple[float, float]) -> tuple[float, float]:
                # KiCad local (+Y down) -> component frame (see module doc)
                return (p[0], -p[1]) if side == "top" else (p[0], p[1])

            def page_up(p: tuple[float, float]) -> tuple[float, float]:
                # footprint-local raw -> page (+Y up): pos + R(rot) (x, -y)
                rx, ry = _rot(p[0], -p[1], rot)
                return fx + rx, -fy + ry

            pads: list[KicadPad] = []
            for pad in children(fp, "pad"):
                kind = str(pad[2]) if len(pad) > 2 else "smd"
                shape = str(pad[3]) if len(pad) > 3 else "rect"
                pat = child(pad, "at")
                px, py = float(pat[1]), float(pat[2])
                pa = float(pat[3]) if len(pat) > 3 else 0.0
                size_n = child(pad, "size")
                size = (float(size_n[1]), float(size_n[2])) if size_n else (0.0, 0.0)
                drill, slot = 0.0, None
                d = child(pad, "drill")
                if d is not None:
                    args = [a for a in d[1:] if isinstance(a, str)]
                    if args and args[0] == "oval":
                        w = float(args[1])
                        h = float(args[2]) if len(args) > 2 else w
                        slot = (w, h) if abs(w - h) > 1e-6 else None
                        drill = 0.0 if slot else w
                    elif args:
                        drill = float(args[0])
                    off = child(d, "offset")
                    if off is not None:
                        ox, oy = _rot(float(off[1]), float(off[2]), -(pa - rot))
                        px, py = px + ox, py + oy
                lx, ly = local((px, py))
                # pad angles in the file are absolute; keep them footprint-relative
                rel = (pa - rot) % 360.0
                if side == "bottom":
                    rel = (-rel) % 360.0
                pads.append(
                    KicadPad(
                        name=str(pad[1]),
                        kind=kind,
                        shape=shape,
                        x=lx,
                        y=ly,
                        size=size,
                        drill=drill if kind != "smd" else 0.0,
                        slot=slot if kind != "smd" else None,
                        angle=rel,
                    )
                )

            models = [self._model(m) for m in children(fp, "model")]

            attrs: set[str] = set()
            attr = child(fp, "attr")
            if attr is not None:
                attrs |= {str(a) for a in attr[1:] if isinstance(a, str)}
            if str(value(fp, "dnp", "no")) == "yes":
                attrs.add("dnp")
            if "virtual" in attrs:
                attrs.add("board_only")

            # courtyard / fab boxes (component frame) and Edge.Cuts edges
            boxes: dict[str, list[tuple[float, float]]] = {"crtyd": [], "fab": []}
            for g in fp[1:]:
                if not isinstance(g, list) or not head(g).startswith("fp_"):
                    continue
                if head(g) == "fp_text":
                    continue
                glayer = self._layer(g)
                if glayer == EDGE_LAYER:
                    edge_cuts.extend(self._graphic_edges(g, page_up))
                    continue
                key = (
                    "crtyd"
                    if glayer.endswith("CrtYd")
                    else "fab" if glayer.endswith("Fab") else ""
                )
                if not key:
                    continue
                for e in self._graphic_edges(g, lambda p: local(p)):
                    if e.circle:
                        cx, cy, r = e.circle
                        boxes[key] += [(cx - r, cy - r), (cx + r, cy + r)]
                    else:
                        boxes[key] += [e.p0, e.p1]

            def box(pts):
                if len(pts) < 2:
                    return None
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                if max(xs) - min(xs) < 1e-6 or max(ys) - min(ys) < 1e-6:
                    return None
                return min(xs), max(xs), min(ys), max(ys)

            out.append(
                KicadFootprint(
                    ref=self._text(fp, "reference"),
                    value=self._text(fp, "value"),
                    lib_id=str(fp[1]),
                    x=fx,
                    y=-fy,
                    rotation=rot,
                    side=side,
                    pads=pads,
                    models=models,
                    attrs=attrs,
                    descr=" ".join(
                        t
                        for t in (
                            self._text(fp, "description"),
                            str(value(fp, "descr", "") or ""),
                            str(value(fp, "tags", "") or ""),
                        )
                        if t
                    ),
                    courtyard=box(boxes["crtyd"]),
                    fab=box(boxes["fab"]),
                )
            )
        return out, edge_cuts

    # -- board ----------------------------------------------------------------

    def board_edges(self) -> list[_Edge]:
        edges: list[_Edge] = []
        for g in self.root[1:]:
            if (
                isinstance(g, list)
                and head(g).startswith("gr_")
                and self._layer(g) == EDGE_LAYER
            ):
                edges.extend(self._graphic_edges(g, self.up))
        return edges

    def embedded(self) -> dict[str, str]:
        files: dict[str, str] = {}
        ef = child(self.root, "embedded_files")
        if ef is None:
            return files
        for f in children(ef, "file"):
            name, data = value(f, "name"), value(f, "data")
            if name and data:
                files[str(name)] = str(data)
        return files

    def read(self) -> KicadBoard:
        thickness = 1.6
        general = child(self.root, "general")
        if general is not None and value(general, "thickness"):
            thickness = float(value(general, "thickness"))
        footprints, fp_edges = self.footprints()
        edges = self.board_edges() + fp_edges

        circles = [e for e in edges if e.circle]
        open_edges = [e for e in edges if not e.circle]
        loops: list[list[_Edge]] = []
        for tol in _JOIN_TOL:
            loops, left = _chain(open_edges, tol)
            if not left:
                break
        else:
            self.warnings.append(
                f"{len(left)} Edge.Cuts segment(s) do not close into a loop; ignored"
            )

        polys = [_loop_vertices(lp) for lp in loops]
        # a lone circle may itself be the board (round boards)
        circle_polys = [
            [(cx + r, cy, 1.0), (cx - r, cy, 1.0)]
            for cx, cy, r in (c.circle for c in circles)
        ]
        candidates = polys + circle_polys
        if not candidates:
            raise KicadFormatError(
                f"{self.path or 'board'}: no closed board outline on Edge.Cuts"
            )
        k = max(range(len(candidates)), key=lambda i: abs(_loop_area(candidates[i])))
        outer = candidates[k]
        if _loop_area(outer) < 0:
            outer = _reverse_loop(outer)
        cutouts = [
            p if _loop_area(p) > 0 else _reverse_loop(p)
            for i, p in enumerate(polys)
            if i != k
        ]
        holes = [
            (cx, cy, 2.0 * r)
            for i, (cx, cy, r) in enumerate(c.circle for c in circles)
            if len(polys) + i != k
        ]

        # centre everything on the outline's bounding box
        xs = [v[0] for v in outer]
        ys = [v[1] for v in outer]
        ox, oy = (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0

        def shift(loop):
            return [
                (v[0] - ox, v[1] - oy, *v[2:]) if len(v) > 2 else (v[0] - ox, v[1] - oy)
                for v in loop
            ]

        for fp in footprints:
            fp.x -= ox
            fp.y -= oy
        return KicadBoard(
            path=self.path,
            version=self.version,
            generator=str(
                value(self.root, "generator", "") or value(self.root, "host", "") or ""
            ),
            thickness=thickness,
            outline=shift(outer),
            cutouts=[shift(c) for c in cutouts],
            edge_holes=[(x - ox, y - oy, d) for x, y, d in holes],
            footprints=footprints,
            embedded=self.embedded(),
            page_origin=(ox, -oy),
            warnings=self.warnings,
        )


def read_kicad_pcb(source: Any) -> KicadBoard:
    """Read a ``.kicad_pcb`` from a path or an open file (like ``open()``)."""
    if hasattr(source, "read"):
        data = source.read()
        path = (
            Path(getattr(source, "name", "")) if getattr(source, "name", "") else None
        )
    else:
        path = Path(source)
        if not path.exists():
            raise FileNotFoundError(f"no such KiCad board {str(path)!r}")
        data = path.read_bytes()
    text = data.decode("utf-8", errors="replace") if isinstance(data, bytes) else data
    return _Reader(parse(text), path).read()


__all__ = [
    "KicadPad",
    "KicadModel",
    "KicadFootprint",
    "KicadBoard",
    "read_kicad_pcb",
]
