"""Cross-check a hand-modelled board against a KiCad layout of the same
board: outline size, mounting holes and every through-hole pad (headers,
connectors).

The two boards may sit in different frames, so the KiCad pads are first
aligned to the library board (best quarter turn + translation, seeded from
the mounting holes); then each library hole is matched to the nearest KiCad
hole. A shield header that is 0.1 mm off shows up here.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from .model import rotate

Pt = tuple[float, float]


def _placement_holes(pcb: Any) -> dict[str, list[Pt]]:
    """``{ref: [through-hole pad positions on the board]}`` of a PCB."""
    out: dict[str, list[Pt]] = {}
    for p in pcb.placements:
        pts = []
        for pad in p.component.footprint().pads:
            if pad.drill <= 0:
                continue
            local = (pad.x, -pad.y) if p.side == "bottom" else (pad.x, pad.y)
            r = rotate(local, p.rotation)
            pts.append((p.x + r[0], p.y + r[1]))
        if pts:
            out[p.ref] = pts
    return out


def _mounts(pcb: Any) -> list[Pt]:
    from cadbuildr.foundation.math_utils import tf_relative_to_frame

    out = []
    for name in pcb.board.mounts:
        t, _ = tf_relative_to_frame(pcb.board.anchor(name).frame, [pcb.board.frame])
        out.append((float(t[0]), float(t[1])))
    return out


@dataclass
class PartCheck:
    ref: str
    holes: int
    matched: int
    max_error: float

    @property
    def ok(self) -> bool:
        return self.matched == self.holes


@dataclass
class Comparison:
    library: str
    kicad: str
    size_library: tuple[float, float]
    size_kicad: tuple[float, float]
    rotation: float
    offset: Pt
    mounts: list[tuple[Pt, float]] = field(default_factory=list)  # (lib pos, error)
    parts: list[PartCheck] = field(default_factory=list)
    tol: float = 0.3
    stylised: list[str] = field(default_factory=list)  # library refs not compared

    @property
    def mount_error(self) -> float:
        return max((e for _, e in self.mounts), default=0.0)

    def summary(self) -> dict[str, Any]:
        return {
            "library": self.library,
            "kicad": self.kicad,
            "size_delta_mm": [
                round(self.size_kicad[0] - self.size_library[0], 3),
                round(self.size_kicad[1] - self.size_library[1], 3),
            ],
            "mounts": len(self.mounts),
            "mount_max_error_mm": round(self.mount_error, 3),
            "parts_checked": len(self.parts),
            "parts_off": [p.ref for p in self.parts if not p.ok],
        }

    def report(self) -> str:
        s = self.summary()
        lines = [
            f"{self.library} vs {self.kicad}",
            f"  outline {self.size_library[0]:g} x {self.size_library[1]:g} (library) vs "
            f"{self.size_kicad[0]:.2f} x {self.size_kicad[1]:.2f} (KiCad), "
            f"delta {s['size_delta_mm'][0]:+.2f} / {s['size_delta_mm'][1]:+.2f} mm",
            f"  aligned: KiCad turned {self.rotation:g} deg, shifted "
            f"({self.offset[0]:+.2f}, {self.offset[1]:+.2f}) mm",
        ]
        for (x, y), e in self.mounts:
            flag = "ok" if e <= self.tol else "OFF"
            lines.append(f"  mount ({x:7.2f}, {y:7.2f})  error {e:5.2f} mm  {flag}")
        for p in self.parts:
            flag = "ok" if p.ok else "OFF"
            err = f"{p.max_error:.2f}" if math.isfinite(p.max_error) else "-"
            lines.append(
                f"  {p.ref:12s} {p.matched:3d}/{p.holes:<3d} holes on KiCad holes, "
                f"max error {err} mm  {flag}"
            )
        if self.stylised:
            lines.append(f"  not compared (stylised population): {', '.join(self.stylised)}")
        return "\n".join(lines)


def _is_interface(component: Any) -> bool:
    """Headers and connectors (anything with a port or a mating face) are
    what a shield or enclosure relies on; the rest of a library board's
    population is stylised and not compared."""
    names = {getattr(a.name, "value", "") for a in getattr(component, "anchors", []) or []}
    return bool(names & {"port", "mate"}) or type(component).__name__ in (
        "PinHeader", "FemaleHeader", "ScrewTerminal", "JSTConnector",
    )


def compare_boards(library_pcb: Any, kicad: Any, tol: float = 0.3) -> Comparison:
    """Compare ``library_pcb`` (a ``PCB``) with ``kicad`` (a
    :class:`~.build.KicadImport`): outline size, mounting holes, and the
    through holes of every header / connector of the library board."""
    lib_parts = _placement_holes(library_pcb)
    lib_mounts = _mounts(library_pcb)
    checked = {p.ref for p in library_pcb.placements if _is_interface(p.component)}
    lib_ifc = [q for ref, pts in lib_parts.items() if ref in checked for q in pts]

    k_parts = _placement_holes(kicad.pcb)
    k_mounts = _mounts(kicad.pcb)
    k_all = [p for pts in k_parts.values() for p in pts] + k_mounts
    if not k_all or not (lib_ifc or lib_mounts):
        raise ValueError("both boards need through holes to compare")

    def hits(points: list[Pt], targets: list[Pt], rot: float, t: Pt) -> tuple[int, float]:
        moved = [(q[0] + t[0], q[1] + t[1]) for q in (rotate(p, rot) for p in targets)]
        n, err = 0, 0.0
        for a in points:
            d = min((math.dist(a, b) for b in moved), default=math.inf)
            if d <= tol:
                n += 1
                err += d
        return n, err

    # Mounting holes are the datum when both boards have them; otherwise
    # every header pin is tried against every KiCad hole.
    use_mounts = len(lib_mounts) >= 2 and len(k_mounts) >= 2
    best = None
    for k in range(4):
        rot = 90.0 * k
        if use_mounts:
            src, dst = lib_mounts, [rotate(p, rot) for p in k_mounts]
        else:
            firsts = [pts[0] for ref, pts in lib_parts.items() if ref in checked] or lib_ifc[:1]
            src, dst = firsts, [rotate(p, rot) for p in k_all]
        for a in src:
            for b in dst:
                t = (a[0] - b[0], a[1] - b[1])
                nm, em = hits(lib_mounts, k_mounts, rot, t) if use_mounts else (0, 0.0)
                ni, ei = hits(lib_ifc, k_all, rot, t)
                key = (nm, ni, -(em + ei))
                if best is None or key > best[0]:
                    best = (key, rot, t)
    _, rot, t = best
    # Refine the translation on the matched datum holes.
    datum = lib_mounts if use_mounts else lib_ifc
    targets = k_mounts if use_mounts else k_all
    moved_d = [(q[0] + t[0], q[1] + t[1]) for q in (rotate(p, rot) for p in targets)]
    pairs = []
    for a in datum:
        b = min(moved_d, key=lambda q: math.dist(a, q))
        if math.dist(a, b) <= tol:
            pairs.append((a, b))
    if pairs:
        dx = sum(a[0] - b[0] for a, b in pairs) / len(pairs)
        dy = sum(a[1] - b[1] for a, b in pairs) / len(pairs)
        t = (t[0] + dx, t[1] + dy)
    moved = [(q[0] + t[0], q[1] + t[1]) for q in (rotate(p, rot) for p in k_all)]
    moved_m = [(q[0] + t[0], q[1] + t[1]) for q in (rotate(p, rot) for p in k_mounts)]

    def nearest(a: Pt, pool: list[Pt]) -> float:
        return min((math.dist(a, b) for b in pool), default=math.inf)

    cmp = Comparison(
        library=type(library_pcb).__name__,
        kicad=str(kicad.pcb.name.value),
        size_library=(float(library_pcb.width), float(library_pcb.height)),
        size_kicad=(kicad.width, kicad.height) if rot % 180 == 0 else (kicad.height, kicad.width),
        rotation=rot,
        offset=t,
        tol=tol,
    )
    cmp.mounts = [(m, nearest(m, moved_m or moved)) for m in lib_mounts]
    for ref, pts in lib_parts.items():
        if ref not in checked:
            continue
        errs = [nearest(p, moved) for p in pts]
        ok = [e for e in errs if e <= tol]
        cmp.parts.append(PartCheck(ref, len(pts), len(ok), max(errs) if errs else math.inf))
    cmp.stylised = sorted(set(lib_parts) - checked)
    return cmp


__all__ = ["compare_boards", "Comparison", "PartCheck"]
