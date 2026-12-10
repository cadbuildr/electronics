"""Reading what goes inside an enclosure.

An enclosure never asks for coordinates: it reads each content item and gets

* its **extents** (outer bounding box in the item's own frame, from
  foundation's per-part extent estimate — connector bodies hanging over a
  board edge included);
* its **seat**: the ``PlaneFace`` it rests on (``bottom``, +Z out of the
  underside). The plane height is the mounting plane; anything below it
  (through-hole leads) is the clearance a standoff must leave;
* its **mounts**: the ``ScrewHole`` interfaces of group ``mount_under`` (the
  underside of each mounting hole, +Z down) — a boss / standoff goes under
  each, a screw into the matching ``mount`` hole on top;
* its **openings**: every ``ConnectorPort`` (a cutout in the wall the mouth
  faces) and ``PanelFeature`` (a window in the lid / panel it faces).

These are the interfaces the electronics library's ready boards are getting.
For a board of the installed release that does not carry them yet,
:func:`ensure_board_interfaces` adds them from the board's own placement
list (connector table below) and the published mounting-hole positions of
the reference boards (:data:`BOARD_MOUNTS`), under the same names — so the
enclosure code only ever reads interfaces.

"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from cadbuildr.foundation import make_anchor
from cadbuildr.foundation.compute_functions import tf_in_component
from cadbuildr.foundation.interfaces import PlaneFace, ScrewHole
from cadbuildr.foundation.math_utils import compose_tf, quaternion_rotate_vector

from .errors import ContentsError
from .interfaces import ConnectorPort, PanelFeature

# --------------------------------------------------------------------------- #
# Tables for boards of the electronics release without interfaces
# --------------------------------------------------------------------------- #

# component class -> (interface type, kind, width, height, mouth centre, mouth
# direction) in the component's own frame (+Z up from the board face).
# Mouth sizes follow the electronics models (shell outline at the mouth).
_PORTS: Dict[
    str, Tuple[str, str, float, float, Tuple[float, ...], Tuple[float, ...]]
] = {
    "USBTypeA": ("port", "usb-a", 14.5, 6.5, (0.0, -6.5, 3.25), (0.0, -1.0, 0.0)),
    "USBMicroB": ("port", "usb-micro-b", 7.5, 2.5, (0.0, 2.5, 1.25), (0.0, 1.0, 0.0)),
    "RJ45": ("port", "rj45", 16.0, 13.5, (0.0, -10.5, 6.75), (0.0, -1.0, 0.0)),
    "BarrelJack": (
        "port",
        "barrel-5.5x2.1",
        9.0,
        11.0,
        (0.0, -7.0, 5.5),
        (0.0, -1.0, 0.0),
    ),
    # width follows ``positions * pitch`` (see ensure_board_interfaces)
    "ScrewTerminal": (
        "port",
        "screw-terminal",
        10.16,
        5.0,
        (0.0, -4.0, 4.0),
        (0.0, -1.0, 0.0),
    ),
}

# Published mounting-hole centres (board-centred, mm) and screw size of the
# electronics reference boards. Uno R3: Arduino's drawing; Raspberry Pi 4 /
# 3B+: 58 x 49 mm pattern 3.5 mm in from the edges; Pico: 11.4 x 47 mm pattern
# (2.1 mm holes). Nano and ESP32-DevKitC have no mounting holes (held by
# corner ledges instead).
BOARD_MOUNTS: Dict[str, Tuple[str, List[Tuple[float, float]]]] = {
    "ArduinoUno": (
        "M3",
        [(-19.05, 24.13), (31.75, 8.89), (31.75, -19.05), (-20.32, -24.13)],
    ),
    # Raspberry Pi HAT (65 x 56.5 mm): the Pi's 58 x 49 pattern, 3.5 mm in.
    "PiHat": ("M2.5", [(-29.0, 24.5), (29.0, 24.5), (-29.0, -24.5), (29.0, -24.5)]),
    "RaspberryPi": (
        "M2.5",
        [(-39.0, 24.5), (19.0, 24.5), (-39.0, -24.5), (19.0, -24.5)],
    ),
    "RaspberryPiPico": ("M2", [(-5.7, 23.5), (5.7, 23.5), (-5.7, -23.5), (5.7, -23.5)]),
}

# Features seen through the lid: component class -> kind.
_TOP_FEATURES = {"TactileButton": "button", "LED": "led"}


def _is_board(component: Any) -> bool:
    return all(hasattr(component, a) for a in ("board", "placements", "thickness"))


def _has(component: Any, name: str) -> bool:
    return any(n.anchor.name.value == name for n in component.interfaces)


def _in_group(component: Any, group: str) -> List[Any]:
    return [
        n
        for n in component.interfaces
        if n.group is not None and n.group.value == group
    ]


def _top_of(part: Any) -> float:
    from cadbuildr.foundation.interference import estimate_part_extents

    ext = estimate_part_extents(part)
    zs = [float(c[2]) for b in ext.boxes for c in b.corners()]
    return max(zs) if zs else 0.0


def ensure_board_interfaces(pcb: Any, *, features: bool = True) -> Any:
    """Give a ready board (an electronics ``PCB``) the interfaces an enclosure
    reads, when it does not carry them yet: ``bottom`` (``PlaneFace``),
    ``mount_<n>`` / ``mount_<n>_under`` (``ScrewHole``, groups ``mount`` /
    ``mount_under``), ``port_<ref>`` (``ConnectorPort``, group ``ports``) and
    ``feature_<ref>`` (``PanelFeature``, group ``features``). Idempotent;
    returns the board."""
    if not _is_board(pcb):
        return pcb
    t = float(pcb.thickness)
    if not _has(pcb, "bottom"):
        bottom = pcb.add_anchor(make_anchor("bottom", (0.0, 0.0, 0.0), z_down=True))
        pcb.add_interface(PlaneFace(name="bottom"), bottom)
    cls = type(pcb).__name__
    if not _in_group(pcb, "mount_under") and cls in BOARD_MOUNTS:
        size, holes = BOARD_MOUNTS[cls]
        for i, (x, y) in enumerate(holes, start=1):
            top = pcb.add_anchor(make_anchor(f"mount_{i}", (x, y, t)))
            pcb.add_interface(ScrewHole(size=size, depth=t), top, group="mount")
            under = pcb.add_anchor(
                make_anchor(f"mount_{i}_under", (x, y, 0.0), z_down=True)
            )
            pcb.add_interface(ScrewHole(size=size, depth=t), under, group="mount_under")
    has_ports = bool(_in_group(pcb, "ports"))
    has_features = bool(_in_group(pcb, "features"))
    for pl in pcb.placements:
        name = type(pl.component).__name__
        try:
            place = pcb.board.anchor(f"place_{pl.ref}")
        except Exception:
            continue
        pt, pq = tf_in_component(place.frame, pcb)
        lift = float(getattr(pl.component, "seat_offset_z", 0.0))
        if name in _PORTS and not has_ports:
            _, kind, w, h, pos, direction = _PORTS[name]
            if name == "ScrewTerminal":
                w = float(pl.component.positions) * float(pl.component.pitch)
            pos = (pos[0], pos[1], pos[2] + lift)
            _add_feature(
                pcb,
                f"port_{pl.ref}",
                "ports",
                ConnectorPort(kind=kind, width=w, height=h),
                pt,
                pq,
                pos,
                direction,
            )
        elif features and name in _TOP_FEATURES and not has_features:
            kind = _TOP_FEATURES[name]
            size = (
                float(getattr(pl.component, "diameter", 3.4)) if kind == "led" else 3.4
            )
            top = _top_of(pl.component) + lift
            _add_feature(
                pcb,
                f"feature_{pl.ref}",
                "features",
                PanelFeature(kind=kind, width=size, height=size),
                pt,
                pq,
                (0.0, 0.0, top),
                (0.0, 0.0, 1.0),
            )
    return pcb


def _add_feature(pcb, name, group, spec, pt, pq, pos, direction) -> None:
    t, _ = compose_tf(pt, pq, list(pos), [1.0, 0.0, 0.0, 0.0])
    z = quaternion_rotate_vector(pq, list(direction))
    if abs(z[2]) > 0.9:
        x = quaternion_rotate_vector(pq, [1.0, 0.0, 0.0])
    else:  # +X along the opening width, horizontal; +Y up
        up = np.array([0.0, 0.0, 1.0])
        x = list(np.cross(up, np.asarray(z)))
    anchor = pcb.add_anchor(make_anchor(name, t, z_axis=z, x_axis=x))
    pcb.add_interface(spec, anchor, group=group)


# --------------------------------------------------------------------------- #
# The read-out
# --------------------------------------------------------------------------- #


@dataclass
class Mount:
    """A mounting hole of a content item, in the item's frame (seat plane)."""

    name: str
    x: float
    y: float
    size: str
    node: Any = None  # the ``mount_<n>_under`` ScrewHole
    top: Any = None  # the matching ``mount_<n>`` ScrewHole, if any

    @property
    def d(self) -> float:
        return float(str(self.size).lstrip("Mm"))


@dataclass
class Opening:
    """Something an enclosure wall or lid must open for (item frame)."""

    name: str
    kind: str
    width: float
    height: float
    position: Tuple[float, float, float]
    normal: Tuple[float, float, float]
    x_axis: Tuple[float, float, float]
    node: Any = None
    panel: bool = False  # PanelFeature (window) rather than ConnectorPort (cutout)
    round: bool = False


@dataclass
class ContentInfo:
    """What an enclosure needs to know about one item it holds."""

    component: Any
    label: str
    lo: Tuple[float, float, float]
    hi: Tuple[float, float, float]
    seat_z: float = 0.0
    seat_node: Any = None
    mounts: List[Mount] = field(default_factory=list)
    openings: List[Opening] = field(default_factory=list)

    @property
    def below(self) -> float:
        """Depth below the seat plane (leads, pins) a standoff must clear."""
        return max(0.0, self.seat_z - self.lo[2])

    @property
    def above(self) -> float:
        return self.hi[2] - self.seat_z

    @property
    def footprint(self) -> Tuple[float, float]:
        return (self.hi[0] - self.lo[0], self.hi[1] - self.lo[1])


def extents_of(component: Any) -> Tuple[np.ndarray, np.ndarray]:
    """(lo, hi) corners of a Part / Assembly's bounding box in its own frame."""
    from cadbuildr.foundation import Part
    from cadbuildr.foundation.interference import estimate_part_extents

    if isinstance(component, Part):
        ext = estimate_part_extents(component)
        boxes = list(ext.boxes)
        unknown = list(ext.unknown)
    else:
        from cadbuildr.foundation.interference import (
            _walk,
        )

        leaves, _, _, _ = _walk(component)
        boxes = [b for leaf in leaves for b in leaf.world_boxes]
        unknown = [leaf.path for leaf in leaves if not leaf.extents.known]
    if not boxes:
        raise ContentsError(
            f"{_label(component)}: cannot bound it (no solid operation"
            f"{'; unknown: ' + ', '.join(unknown[:3]) if unknown else ''}); "
            "give it extents with cadbuildr.foundation.set_part_extents"
        )
    pts = np.vstack([b.corners() for b in boxes])
    return pts.min(axis=0), pts.max(axis=0)


def _label(component: Any) -> str:
    import re

    name = getattr(getattr(component, "name", None), "value", None)
    if not name or re.fullmatch(r"(assembly|part)\d*", name):
        return type(component).__name__
    return name


def _vec(v: Sequence[float]) -> Tuple[float, float, float]:
    return (float(v[0]), float(v[1]), float(v[2]))


def read_content(component: Any) -> ContentInfo:
    """Extents, seat, mounts and openings of one content item."""
    if not hasattr(component, "interfaces"):
        raise ContentsError(
            f"an enclosure holds Parts / Assemblies, got {type(component).__name__}"
        )
    ensure_board_interfaces(component)
    lo, hi = extents_of(component)
    info = ContentInfo(component, _label(component), _vec(lo), _vec(hi))
    nodes = list(component.interfaces)
    seat = next(
        (
            n
            for n in nodes
            if n.anchor.name.value == "bottom" and n.type.value == "PlaneFace"
        ),
        None,
    )
    if seat is None:  # a plain part: rest it on its lowest face
        anchor = component.add_anchor(
            make_anchor(
                "bottom",
                (float((lo[0] + hi[0]) / 2), float((lo[1] + hi[1]) / 2), float(lo[2])),
                z_down=True,
            )
        )
        seat = component.add_interface(PlaneFace(name="bottom"), anchor)
    st, _ = tf_in_component(seat.anchor.frame, component)
    info.seat_node, info.seat_z = seat, float(st[2])
    tops = {n.anchor.name.value: n for n in _in_group(component, "mount")}
    for node in _in_group(component, "mount_under"):
        t, _ = tf_in_component(node.anchor.frame, component)
        name = node.anchor.name.value
        base = name[: -len("_under")] if name.endswith("_under") else name
        size = str(node.spec.size or "M3")
        info.mounts.append(
            Mount(base, float(t[0]), float(t[1]), size, node, tops.get(base))
        )
    # a part that is a panel feature (button cap, LED window) can also export
    # a ConnectorPort (electronics' TactileButton ``actuator``): one opening
    # per part, the feature's
    featured = {
        n.anchor.name.value[len("feature_") :]
        for n in nodes
        if n.type.value == "PanelFeature" and n.anchor.name.value.startswith("feature_")
    }
    for node in nodes:
        tname = node.type.value
        if tname not in ("ConnectorPort", "PanelFeature"):
            continue
        if tname == "ConnectorPort" and _port_ref(node.anchor.name.value) in featured:
            continue
        t, q = tf_in_component(node.anchor.frame, component)
        spec = node.spec
        info.openings.append(
            Opening(
                name=node.anchor.name.value,
                kind=str(spec.kind or tname),
                width=float(spec.width or 5.0),
                height=float(spec.height or 5.0),
                position=_vec(t),
                normal=_vec(quaternion_rotate_vector(q, [0.0, 0.0, 1.0])),
                x_axis=_vec(quaternion_rotate_vector(q, [1.0, 0.0, 0.0])),
                node=node,
                panel=tname == "PanelFeature",
                round=str(spec.kind or "") in ("led", "button"),
            )
        )
    return info


def _port_ref(name: str) -> Optional[str]:
    """``ref`` of a board port anchor ``port_<ref>`` (references hold no ``_``,
    so ``port_<ref>_<anchor>`` maps to the same ``ref``)."""
    if not name.startswith("port_"):
        return None
    return name[len("port_") :].split("_", 1)[0]


def facing(normal: Sequence[float], tol: float = 0.7) -> Optional[Tuple[int, float]]:
    """(axis, sign) of the box face a direction points at (0=X, 1=Y, 2=Z), or
    None when it is too oblique."""
    n = np.asarray(normal, dtype=float)
    axis = int(np.argmax(np.abs(n)))
    if abs(n[axis]) < tol:
        return None
    return axis, (1.0 if n[axis] > 0 else -1.0)


__all__ = [
    "BOARD_MOUNTS",
    "ContentInfo",
    "Mount",
    "Opening",
    "ensure_board_interfaces",
    "extents_of",
    "facing",
    "read_content",
]
