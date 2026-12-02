"""KiCad board → populated foundation ``PCB`` (and → Python source).

:func:`import_kicad_pcb` reads the file, closes the ``Edge.Cuts`` outline,
centres it on the origin and places every footprint with ``PCB.place`` —
as a library part when a rule's land pattern fits the KiCad pads (see
:mod:`.mapping`), otherwise as a :class:`~.generic.KicadPart`. Mounting
holes become ``pcb.mounting_hole`` (so ``mount_<n>`` interfaces exist);
library connectors re-export ``port_<ref>``. The board is always drilled
from KiCad's own pads.

:func:`kicad_to_python` writes the same board as a standalone, readable
foundation script — the "3D code" of the board, to edit or extend.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Union

from ..constants import BOARD_THICKNESSES
from ..footprint import Footprint, Pad
from ..pcb import PCB
from .generic import BodyHint, KicadPart, _pads_bbox, body_hint
from .mapping import candidates, fit, kicad_pads_in_frame
from .model import KBoard, KFootprint, read_kicad_pcb, rotate
from .outline import board_outline

_MOUNT = re.compile(r"^MountingHole|^MountHole|Mounting_?Hole", re.IGNORECASE)
#: Drill range (mm) of an Edge.Cuts circle treated as a mounting hole
#: (M2 .. M4 clearance); other circles are plain drills / cut-outs.
MOUNT_DRILL = (2.2, 4.6)
#: Above this many pads ``pads="auto"`` paints only through-hole lands: every
#: SMD land is a solid on the board, and thousands make the kernel crawl.
AUTO_PAD_LIMIT = 1200


@dataclass
class PlacedItem:
    ref: str
    footprint: str
    kind: str  # library | generic | mount | skipped
    rule: str = ""
    part: Any = None
    x: float = 0.0
    y: float = 0.0
    rotation: float = 0.0
    side: str = "top"
    pads: list[Pad] = field(default_factory=list)
    note: str = ""


@dataclass
class KicadImport:
    """What :func:`import_kicad_pcb` built, and how."""

    pcb: PCB
    board: KBoard
    origin: tuple[float, float]  # KiCad (+Y up) point now at the PCB origin
    width: float
    height: float
    thickness: float
    color: str
    outline: list[tuple]
    cutouts: list[list[tuple]]
    items: list[PlacedItem]
    warnings: list[str]
    round_holes: list[tuple[float, float, float]] = field(default_factory=list)

    @property
    def mapped(self) -> list[PlacedItem]:
        return [i for i in self.items if i.kind == "library"]

    @property
    def generic(self) -> list[PlacedItem]:
        return [i for i in self.items if i.kind == "generic"]

    def summary(self) -> dict[str, Any]:
        kinds = Counter(i.kind for i in self.items)
        rules = Counter(i.rule for i in self.items if i.kind == "library")
        return {
            "file": self.board.path,
            "kicad_version": self.board.version,
            "size_mm": [round(self.width, 3), round(self.height, 3)],
            "thickness": self.thickness,
            "footprints": len(self.board.footprints),
            "library": kinds.get("library", 0),
            "generic": kinds.get("generic", 0),
            "mounting_holes": kinds.get("mount", 0),
            "skipped": kinds.get("skipped", 0),
            "rules": dict(rules),
            "cutouts": len(self.cutouts),
            "warnings": list(self.warnings),
        }

    def report(self) -> str:
        s = self.summary()
        lines = [
            f"{Path(s['file']).name}: {s['size_mm'][0]:g} x {s['size_mm'][1]:g} mm, "
            f"{s['thickness']:g} mm, KiCad format {s['kicad_version']}",
            f"  {s['footprints']} footprints -> {s['library']} library parts, "
            f"{s['generic']} generic bodies, {s['mounting_holes']} mounting holes, "
            f"{s['skipped']} skipped",
        ]
        if s["rules"]:
            lines.append("  rules: " + ", ".join(f"{k} x{v}" for k, v in sorted(s["rules"].items())))
        lines += [f"  warning: {w}" for w in s["warnings"]]
        return "\n".join(lines)


def _snap_thickness(t: float) -> float:
    return min(BOARD_THICKNESSES, key=lambda v: abs(v - t))


def _unique_ref(ref: str, seen: set[str]) -> str:
    base = re.sub(r"[^A-Za-z0-9_\-]", "", ref or "") or "X"
    if base in ("REF", "X") or base.endswith("REF"):
        base = "X"
    out, n = base, 1
    while out in seen:
        n += 1
        out = f"{base}_{n}"
    seen.add(out)
    return out


def _is_mount(fp: KFootprint) -> Optional[float]:
    """Drill of a mounting-hole footprint: named like one (``MountingHole_*``),
    or a lone non-plated hole of screw size (``NPTH_2.2mm``, ref ``MH1``)."""
    holes = [p for p in fp.pads if p.is_hole]
    if not holes:
        return None
    if _MOUNT.search(fp.name):
        return max(p.drill for p in holes)
    sites = {(round(p.x, 2), round(p.y, 2)) for p in fp.pads}
    big = max(p.drill for p in holes)
    if len(sites) == 1 and big >= MOUNT_DRILL[0] and (
        re.search(r"NPTH|Hole", fp.name, re.IGNORECASE) or re.match(r"^(MH|H)\d", fp.ref)
    ):
        return big
    return None


def _generic_body(fp: KFootprint) -> Optional[tuple[float, float, float, float]]:
    b = fp.fab_bbox
    if b is None and fp.courtyard_bbox is not None:
        x0, x1, y0, y1 = fp.courtyard_bbox
        m = 0.25
        b = (x0 + m, x1 - m, y0 + m, y1 - m) if x1 - x0 > 2 * m and y1 - y0 > 2 * m else None
    if b is None:
        return None
    x0, x1, y0, y1 = b
    if fp.side == "bottom":
        y0, y1 = -y1, -y0
    return (x0, x1, y0, y1)


def _courtyard(fp: KFootprint) -> tuple[float, float]:
    b = fp.courtyard_bbox or fp.fab_bbox
    if not b:
        return (0.0, 0.0)
    return (abs(b[1] - b[0]), abs(b[3] - b[2]))


def _with_pads(part: Any, pads: list[Pad]) -> Any:
    """Make ``part`` drill ``pads`` instead of its own land pattern (keeps
    its courtyard and board cut-outs)."""
    own = part.footprint()
    fp = Footprint(own.name, pads=list(pads), courtyard=own.courtyard, cutouts=list(own.cutouts))
    part.footprint = lambda: fp  # instance attribute shadows the method
    part._kicad_pads = list(pads)
    return part


def plan(
    board: KBoard,
    *,
    use_library: bool = True,
    pads: str = "all",
) -> tuple[list[PlacedItem], list[str]]:
    """Decide, footprint by footprint, what to place (no geometry yet)."""
    items: list[PlacedItem] = []
    warnings: list[str] = []
    seen: set[str] = set()
    for fp in board.footprints:
        if not fp.pads:
            items.append(PlacedItem(fp.ref, fp.lib_id, "skipped", note="no pads (graphic)"))
            continue
        drill = _is_mount(fp)
        if drill:
            items.append(
                PlacedItem(fp.ref, fp.lib_id, "mount", x=fp.x, y=fp.y, note=f"{drill:g} mm")
            )
            items[-1].pads = [Pad(0, 0, drill=drill)]
            continue
        ref = _unique_ref(fp.ref, seen)
        item: Optional[PlacedItem] = None
        if use_library:
            for rule, part in candidates(fp):
                f = fit(fp, part.footprint().pads)
                if f is None:
                    continue
                kp = kicad_pads_in_frame(fp, f.x, f.y, f.rotation, fp.side)
                item = PlacedItem(
                    ref, fp.lib_id, "library", rule=rule, part=part,
                    x=f.x, y=f.y, rotation=f.rotation, side=fp.side, pads=kp,
                    note=f"{f.matched}/{f.total} pads, max {f.max_error:.2f} mm",
                )
                break
        if item is None:
            kp = kicad_pads_in_frame(fp, fp.x, fp.y, fp.rotation, fp.side)
            item = PlacedItem(
                ref, fp.lib_id, "generic", x=fp.x, y=fp.y,
                rotation=fp.rotation, side=fp.side, pads=kp,
            )
        if pads == "holes":
            item.pads = [p for p in item.pads if p.drill > 0] or item.pads[:1]
        elif pads == "none":
            item.pads = [p for p in item.pads if p.drill > 0]
        item.footprint = fp.lib_id
        item._fp = fp  # type: ignore[attr-defined]
        items.append(item)
    if fp_missing := [i.ref for i in items if i.kind != "skipped" and not i.ref]:
        warnings.append(f"{len(fp_missing)} footprints had no reference designator")
    return items, warnings


def import_kicad_pcb(
    source: Union[str, Path, KBoard],
    *,
    name: Optional[str] = None,
    color: Optional[str] = None,
    use_library: bool = True,
    pads: str = "auto",
    show_pads: bool = True,
) -> KicadImport:
    """Build a populated :class:`~cadbuildr.electronics.PCB` from a KiCad
    board.

    Args:
        source: ``.kicad_pcb`` path or text, or an already-read ``KBoard``.
        name: PCB name (default: title block, else file name).
        color: solder-mask colour (default: the stackup's, else green).
        use_library: map footprints to library parts when they fit (else
            every footprint is a generic body).
        pads: ``"all"`` lands, ``"holes"`` only (lighter for big boards),
            ``"none"`` (drills only), or ``"auto"``: all up to
            :data:`AUTO_PAD_LIMIT` pads, else holes only.
        show_pads: paint copper lands at all.

    The board is centred on its outline's bounding box; ``result.origin``
    is where that centre was in KiCad (+Y up) coordinates.
    """
    board = source if isinstance(source, KBoard) else read_kicad_pcb(source)
    outer, inner, leftovers = board_outline(board.edges)
    x0, x1, y0, y1 = outer.bounds()
    ox, oy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    width, height = x1 - x0, y1 - y0
    warnings: list[str] = []
    if leftovers:
        warnings.append(f"{len(leftovers)} Edge.Cuts pieces are not part of a closed loop (ignored)")
    thickness = _snap_thickness(board.thickness)
    if abs(thickness - board.thickness) > 1e-6:
        warnings.append(f"board thickness {board.thickness:g} mm snapped to {thickness:g} mm")
    mask = color or board.mask_color or "green"
    title = name or board.title or Path(board.path).stem
    outline = [(round(x - ox, 4), round(y - oy, 4), round(b, 6)) for x, y, b in outer.vertices]
    cutouts = [
        [(round(x - ox, 4), round(y - oy, 4), round(b, 6)) for x, y, b in lp.vertices]
        for lp in inner
        if lp.circle is None
    ]
    round_holes = [
        (round(lp.circle[0] - ox, 4), round(lp.circle[1] - oy, 4), round(2 * lp.circle[2], 4))
        for lp in inner
        if lp.circle is not None
    ]
    pcb = PCB(
        max(width, 5.0),
        max(height, 5.0),
        thickness=thickness,
        color=mask,
        name=title,
        show_pads=show_pads,
        outline=outline,
    )
    for c in cutouts:
        pcb.board.add_cutout(c)
    edge_mounts = [h for h in round_holes if MOUNT_DRILL[0] <= h[2] <= MOUNT_DRILL[1]]
    round_holes = [h for h in round_holes if h not in edge_mounts]
    for hx, hy, hd in round_holes:
        pcb.board.drill(hx, hy, hd)
    if pads == "auto":
        total = sum(len(f.pads) for f in board.footprints)
        pads = "all" if total <= AUTO_PAD_LIMIT else "holes"
        if pads == "holes":
            warnings.append(
                f"{total} pads: painting through-hole lands only (pads='all' to paint every land)"
            )
    items, w2 = plan(board, use_library=use_library, pads=pads)
    warnings += w2
    for hx, hy, hd in edge_mounts:  # Edge.Cuts circles of screw size
        it = PlacedItem("", "Edge.Cuts circle", "mount", x=hx + ox, y=hy + oy, note=f"{hd:g} mm")
        it.pads = [Pad(0, 0, drill=hd)]
        items.append(it)
    for it in items:
        it.x, it.y = round(it.x - ox, 4), round(it.y - oy, 4)
        if it.kind == "mount":
            if it.pads[0].drill < MOUNT_DRILL[0]:  # too small for a screw: plain hole
                pcb.board.drill(it.x, it.y, it.pads[0].drill)
            else:
                pcb.mounting_hole(it.x, it.y, it.pads[0].drill)
        elif it.kind == "library":
            pcb.place(_with_pads(it.part, it.pads), it.ref, it.x, it.y, it.rotation, it.side)
        elif it.kind == "generic":
            fp: KFootprint = it._fp  # type: ignore[attr-defined]
            body = _generic_body(fp) or _pads_bbox(it.pads)
            hint = None
            if "dnp" in fp.attrs:  # do-not-populate: pads only
                hint = BodyHint(0.0, "#1c1c1c", "none")
                it.note = "DNP: pads only"
            elif body and (body[1] - body[0]) * (body[3] - body[2]) > 0.5 * width * height:
                # a footprint the size of the board (a module's pinout drawn
                # as one footprint): its outline is the board, not a body
                hint = BodyHint(0.0, "#1c1c1c", "none")
                it.note = "board-sized footprint: pads only"
            # Frame the part on its body centre (KiCad's footprint origin is
            # arbitrary, often a pin or a point past the board edge).
            cx, cy = (body[0] + body[1]) / 2.0, (body[2] + body[3]) / 2.0
            loc = (cx, -cy) if it.side == "bottom" else (cx, cy)
            dx, dy = rotate(loc, it.rotation)
            it.x, it.y = it.x + dx, it.y + dy
            it.pads = [
                Pad(p.x - cx, p.y - cy, drill=p.drill, pad_diameter=p.pad_diameter, name=p.name)
                for p in it.pads
            ]
            body = (body[0] - cx, body[1] - cx, body[2] - cy, body[3] - cy)
            part_hint = hint or body_hint(fp.name, any(p.drill > 0 for p in it.pads))
            court = (0.0, 0.0) if part_hint.shape == "none" else _courtyard(fp)  # flat: no collisions
            it.part = KicadPart(fp.name, it.pads, body=body, courtyard=court, hint=part_hint)
            pcb.place(it.part, it.ref, it.x, it.y, it.rotation, it.side)
    pcb.kicad = KicadImport(  # type: ignore[attr-defined]
        pcb, board, (ox, oy), width, height, thickness, mask, outline, cutouts, items, warnings,
        round_holes,
    )
    return pcb.kicad  # type: ignore[attr-defined]


# -- Python source emitter -------------------------------------------------------


def _fmt(v: float) -> str:
    r = round(float(v), 4)
    if r == 0:
        r = 0.0
    s = f"{r:.4f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def _pads_src(pads: list[Pad]) -> str:
    rows = []
    for p in pads:
        rows.append(
            f"({_fmt(p.x)}, {_fmt(p.y)}, {_fmt(p.drill)}, {_fmt(p.pad_diameter)}, {p.name!r})"
        )
    return "[" + ", ".join(rows) + "]"


def _part_src(item: PlacedItem, imports: dict[str, set[str]]) -> str:
    from cadbuildr.foundation.library.stamp import stamp_of

    part = item.part
    st = stamp_of(part)
    if st:
        imports.setdefault(st["module"], set()).add(st["cls"])
        args = ", ".join(f"{k}={v!r}" for k, v in st["inputs"].items())
        return f"{st['cls']}({args})"
    family = getattr(part, "family_id", None) or getattr(part, "package", None)
    code = getattr(part, "package_code", None) or getattr(part, "code", None)
    if code:
        imports.setdefault("cadbuildr.electronics", set()).add("Catalog")
        return f"Catalog.load().build_package({code!r})"
    raise ValueError(f"cannot write {type(part).__name__} ({family}) as code")


def kicad_to_python(
    source: Union[str, Path, KBoard, KicadImport],
    *,
    func: str = "build",
    header: str = "",
    **kwargs: Any,
) -> str:
    """The board as a standalone foundation script (``build()`` returns the
    ``PCB``). Library parts are written as library calls; everything else
    as :class:`KicadPart` with its pads and body box, so the script runs
    without the ``.kicad_pcb``."""
    res = source if isinstance(source, KicadImport) else import_kicad_pcb(source, **kwargs)
    imports: dict[str, set[str]] = {
        "cadbuildr.foundation": {"show"},
        "cadbuildr.electronics": {"PCB"},
        "cadbuildr.electronics.kicad": {"KicadPart", "BodyHint", "pads", "with_pads"},
    }
    body: list[str] = []
    for c in res.cutouts:
        body.append(f"    pcb.board.add_cutout({_verts_src(c)})")
    for hx, hy, hd in res.round_holes:
        body.append(f"    pcb.board.drill({_fmt(hx)}, {_fmt(hy)}, {_fmt(hd)})")
    for it in res.items:
        if it.kind == "mount":
            call = "pcb.board.drill" if it.pads[0].drill < MOUNT_DRILL[0] else "pcb.mounting_hole"
            body.append(f"    {call}({_fmt(it.x)}, {_fmt(it.y)}, {_fmt(it.pads[0].drill)})")
    for it in res.items:
        if it.kind not in ("library", "generic"):
            continue
        pose = f"{it.ref!r}, {_fmt(it.x)}, {_fmt(it.y)}"
        if it.rotation:
            pose += f", rotation={_fmt(it.rotation)}"
        if it.side != "top":
            pose += f", side={it.side!r}"
        if it.kind == "library":
            try:
                ctor = _part_src(it, imports)
            except ValueError:
                ctor = None
            if ctor:
                body.append(f"    pcb.place(with_pads({ctor}, pads({_pads_src(it.pads)})), {pose})")
                continue
        part: KicadPart = it.part
        h = part.hint
        hint = f"BodyHint({_fmt(h.height)}, {h.color!r}, {h.shape!r}, {_fmt(h.diameter)})"
        bx = "(" + ", ".join(_fmt(v) for v in part.body) + ")"
        cy = "(" + ", ".join(_fmt(v) for v in part._courtyard) + ")"
        body.append(
            f"    pcb.place(KicadPart({part.footprint_name!r}, pads({_pads_src(it.pads)}), "
            f"body={bx}, courtyard={cy}, hint={hint}), {pose})"
        )
    imp_lines = [
        f"from {mod} import {', '.join(sorted(names))}" for mod, names in sorted(imports.items())
    ]
    s = res.summary()
    doc = header or (
        f"{res.pcb.name.value} - generated from {Path(res.board.path).name} "
        f"(KiCad format {res.board.version})."
    )
    return "\n".join(
        [
            f'"""{doc}',
            "",
            f"{s['footprints']} footprints: {s['library']} library parts, {s['generic']} "
            f"generic bodies, {s['mounting_holes']} mounting holes. Regenerate with",
            "``python -m cadbuildr.electronics.kicad code <board.kicad_pcb>``.",
            '"""',
            "",
            *imp_lines,
            "",
            "",
            f"def {func}() -> PCB:",
            "    pcb = PCB(",
            f"        {_fmt(res.width)},",
            f"        {_fmt(res.height)},",
            f"        thickness={_fmt(res.thickness)},",
            f"        color={res.color!r},",
            f"        name={res.pcb.name.value!r},",
            f"        outline={_verts_src(res.outline)},",
            "    )",
            *body,
            "    return pcb",
            "",
            "",
            'if __name__ == "__main__":',
            f"    show({func}())",
            "",
        ]
    )


def _verts_src(verts: list[tuple]) -> str:
    out = []
    for v in verts:
        if len(v) > 2 and abs(v[2]) > 1e-9:
            out.append(f"({_fmt(v[0])}, {_fmt(v[1])}, {round(v[2], 6)!r})")
        else:
            out.append(f"({_fmt(v[0])}, {_fmt(v[1])})")
    return "[" + ", ".join(out) + "]"


__all__ = [
    "import_kicad_pcb",
    "kicad_to_python",
    "KicadImport",
    "PlacedItem",
    "plan",
]
