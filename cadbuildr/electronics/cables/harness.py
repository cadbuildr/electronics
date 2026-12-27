"""Wire harnesses: named runs between connector ports, routed through
waypoints, with lengths, checks and the purchasing data.

::

    h = Harness("WH-100 HARNESS, SERVO BUS")
    h.run("BUS-1", "servo-3c-awg24",
          start=End(adapter.interface("bus_1"), label="ADAPTER"),
          end=End(servo.interface("bus_a"), label="SERVO-1"),
          via=[(40, 0, 20), clip.anchor("clip"), ServiceLoop(30, toward=(0, 0, 1)), (90, 0, 20)])
    h.build(asm)              # plugs + cable bodies, inside one "<harness name>" sub-assembly
    h.findings()              # CBL-001 bend radius, CBL-003 stock length, CBL-004 loop missing
    h.cables_csv(); h.connectors_csv(); h.cut_list(); h.bom_rows()

An end is a ``ConnectorPort`` / ``HeaderPins`` interface of a placed part
(the plug kind is read from it), a bare ``Anchor`` (+Z = the way the cable
leaves), or ``(point, direction)``. ``End(..., connector=None)`` is a
soldered end (no plug). Waypoints are points, anchors, :class:`Via` (with
the robot link a point rides on) or :class:`ServiceLoop` (extra length
between its two neighbours, drawn as a loop).

Robots (``cadbuildr.motion``): give each :class:`End` / :class:`Via` the
``link`` it is fixed to. :meth:`Harness.link_parts` returns the cable pieces
of one link for ``Link.make``; :meth:`Harness.flexible` the part names for
``RomSpec.flexible``; :meth:`Harness.reach` sweeps the joints a run crosses
and checks the cable still reaches (CBL-002). Nothing here imports
``cadbuildr.motion``: the robot is duck-typed (``fk``, ``joints``).
"""

from __future__ import annotations

import csv
import io
import itertools
import math
from dataclasses import dataclass, field, replace
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Union,
)

from cadbuildr.foundation import Assembly, StringParameter

from .catalog import BARE_KINDS, PlugSpec, Section, plug, section
from .errors import CableError, MateError, RouteError
from .parts import CableBody, CablePlug
from .route import (
    dedupe,
    Path,
    add,
    dist,
    fillet,
    hard_bends,
    loop_points,
    mul,
    norm,
    perpendicular,
    polyline_length,
    sub,
    unit,
)

Vec = Tuple[float, float, float]
AUTO = "auto"


# =========================================================================== inputs
@dataclass
class End:
    """One end of a run.

    ``target``: a ``ConnectorPort`` / ``HeaderPins`` interface node, an
    ``Anchor``, or ``(point, direction)`` (direction = the way the cable
    leaves). ``connector``: plug kind, ``"auto"`` (the port's kind) or
    ``None`` (soldered / bare end). ``label``: the device it lands on
    (``"SERVO-1"``) for the wiring tables. ``link``: robot link the end is
    fixed to. ``lead``: straight length out of the plug before the first bend
    (default ``max(3 x OD, 5 mm)``).
    """

    target: Any
    connector: Optional[str] = AUTO
    label: str = ""
    link: Optional[str] = None
    lead: Optional[float] = None


@dataclass
class Via:
    """A waypoint the run passes through (a clip, a channel, a hole)."""

    target: Any
    link: Optional[str] = None
    label: str = ""
    #: a flat cable folded (creased) here: the corner may turn in the
    #: ribbon's own plane (a 45 deg fold turns it 90 deg) without CBL-005
    fold: bool = False
    #: on the axis of a joint. The stretch between two neighbouring axial
    #: waypoints takes the turn of the joint as a twist and keeps its length,
    #: so it may cross two links without a ServiceLoop. A flat cable is rolled
    #: into a tube there (``Section.rolled``)
    axial: bool = False


@dataclass
class ServiceLoop:
    """Extra length between the two neighbouring waypoints, so the run can
    follow a joint: drawn as a loop bulging toward ``toward`` (default: away
    from the span, toward world +Z). Mark the loop ``moving`` (default) to
    check its bends against the moving-cable radius."""

    extra: float
    toward: Optional[Sequence[float]] = None
    moving: bool = True


@dataclass
class Point_:
    p: Vec
    link: Optional[str]
    kind: str  # end | lead | via | loop | split
    moving: bool = False
    half: int = (
        0  # loop points: 0 = first half (rides with the point before), 1 = second
    )
    fold: bool = False
    axial: bool = False


@dataclass(frozen=True)
class Finding:
    """A harness check result (``CBL-*``)."""

    code: str
    severity: str  # error | warn
    run: str
    message: str
    value: Optional[float] = None

    def __str__(self) -> str:
        return f"{self.code} {self.severity} [{self.run}] {self.message}"


@dataclass
class Resolved:
    """A run resolved in one coordinate system."""

    points: List[Point_]
    plugs: Tuple[Optional[PlugSpec], Optional[PlugSpec]]
    plug_poses: Tuple[
        Optional[Tuple[Vec, List[float]]], Optional[Tuple[Vec, List[float]]]
    ]
    width_axis: Optional[Vec]
    pieces: List[Tuple[Optional[str], Path]]  # (link, filleted path) per link section

    @property
    def length(self) -> float:
        return sum(p.length for _, p in self.pieces)


class Run:
    """One cable: ``section`` from ``start`` to ``end`` through ``via``.

    ``slack``: cut-length factor over the routed length (default 1.05).
    ``bend_radius``: centre-line radius the route's corners get (default the
    section's static minimum x 1.5). ``sleeve``: ``(part_number, wall_mm)``
    of a braided sleeve / heat-shrink over the whole run (adds to the OD).
    ``part_number``: in-house PN of the finished cable (default
    ``<harness prefix>-<run name>``).
    """

    def __init__(
        self,
        harness: "Harness",
        name: str,
        section_: Union[str, Section],
        start: Any,
        end: Any,
        via: Sequence[Any] = (),
        *,
        slack: float = 1.05,
        bend_radius: Optional[float] = None,
        sleeve: Optional[Tuple[str, float]] = None,
        part_number: Optional[str] = None,
        color: Optional[str] = None,
    ):
        self.harness = harness
        self.name = str(name)
        self.section = section(section_)
        self.start = start if isinstance(start, End) else End(start)
        self.end = end if isinstance(end, End) else End(end)
        self.via = list(via)
        if slack < 1.0:
            raise CableError(
                f"run {name!r}: slack {slack} < 1 would cut the cable short"
            )
        self.slack = float(slack)
        self.bend_radius = bend_radius
        self.sleeve = sleeve
        self.part_number = part_number
        self.color = color
        self.resolved: Optional[Resolved] = None

    # ---------------------------------------------------------------- numbers
    @property
    def od(self) -> float:
        return self.section.size + (2.0 * self.sleeve[1] if self.sleeve else 0.0)

    @property
    def radius(self) -> float:
        return float(self.bend_radius or 1.5 * self.section.min_bend_radius())

    @property
    def length(self) -> float:
        """Routed centre-line length (plug back to plug back), mm."""
        return self._res().length

    @property
    def loop_extra(self) -> float:
        return sum(v.extra for v in self.via if isinstance(v, ServiceLoop))

    def termination(self) -> float:
        """Cable inside the two plugs (to the contacts), mm."""
        return sum(sum(p.leaves) for p in self._res().plugs if p is not None)

    @property
    def cut_length(self) -> float:
        """Length to cut (bulk) or minimum length to buy (assembly), mm:
        (routed + terminations) x slack, rounded up to 5 mm."""
        raw = (self.length + self.termination()) * self.slack
        return math.ceil(raw / 5.0) * 5.0

    @property
    def pn(self) -> str:
        return self.part_number or f"{self.harness.prefix}-{self.name}"

    def _res(self) -> Resolved:
        if self.resolved is None:
            self.harness.resolve()
        assert self.resolved is not None
        return self.resolved

    @property
    def links(self) -> List[Optional[str]]:
        return [p.link for p in self._res().points]

    def crosses(self) -> bool:
        return len({l for l in self.links}) > 1

    def crosses_on_axis(self) -> bool:
        """Every change of link happens between two axial waypoints."""
        pts = self._res().points
        return all(
            a.axial and b.axial for a, b in zip(pts, pts[1:]) if a.link != b.link
        )


# =========================================================================== harness
class Harness:
    """A set of :class:`Run`\\ s built and bought together.

    ``name`` follows the BOM naming rule (``"WH-100 HARNESS, SERVO BUS"``);
    its first word is the prefix of the runs' part numbers.
    """

    def __init__(self, name: str = "WH-100 HARNESS"):
        self.name = str(name)
        self.prefix = self.name.split()[0] if self.name.split() else "WH"
        self.runs: List[Run] = []
        self._context: Any = None

    # ------------------------------------------------------------------ define
    def run(
        self,
        name: str,
        section_: Union[str, Section],
        start: Any,
        end: Any,
        via: Sequence[Any] = (),
        **kw: Any,
    ) -> Run:
        """Add a run (see :class:`Run` for keywords) and return it."""
        if any(r.name == name for r in self.runs):
            raise CableError(f"harness {self.name!r} already has a run named {name!r}")
        r = Run(self, name, section_, start, end, via, **kw)
        self.runs.append(r)
        return r

    def __getitem__(self, name: str) -> Run:
        for r in self.runs:
            if r.name == name:
                return r
        raise KeyError(
            f"no run {name!r} in {self.name!r}; runs: {[r.name for r in self.runs]}"
        )

    # ----------------------------------------------------------------- resolve
    def resolve(self, context: Any = None) -> "Harness":
        """Compute every run's route in ``context`` coordinates: an Assembly
        (anchors are read through its placements) or ``None`` (world / robot
        rest-pose coordinates: anchors are read up their frame chain)."""
        self._context = context
        for r in self.runs:
            r.resolved = _resolve(r, context)
        return self

    # ------------------------------------------------------------------- build
    def build(self, assembly: Optional[Assembly] = None) -> Assembly:
        """Resolve in ``assembly`` and add one sub-assembly named after the
        harness, with one ``<PN> CABLE ASSY, <run>`` per run (cable body +
        its plugs). Returns that harness sub-assembly. When ``cadbuildr-bom``
        is installed the crimp contacts land on it as BOM lines."""
        self.resolve(assembly)
        top = Assembly()
        top.name = StringParameter(value=self.name)
        for r in self.runs:
            top.add_component(self._run_assembly(r))
        _add_crimp_lines(top, self.crimp_rows())
        if assembly is not None:
            assembly.add_component(top)
        return top

    def _run_assembly(self, r: Run) -> Assembly:
        sub_asm = Assembly()
        sub_asm.name = StringParameter(value=f"{r.pn} CABLE ASSY, {r.name}")
        for part in self._run_parts(r, link=AUTO):
            sub_asm.add_component(part)
        return sub_asm

    def _run_parts(self, r: Run, link: Any) -> List[Any]:
        res = r._res()
        out: List[Any] = []
        n = len(res.pieces)
        for i, (lk, path) in enumerate(res.pieces):
            if link is not AUTO and lk != link:
                continue
            body = CableBody(
                r.section,
                path,
                width_axis=res.width_axis,
                od_extra=r.sleeve[1] if r.sleeve else 0.0,
                color=r.color,
                bom=self._body_bom(r, path.length, i, n),
            )
            suffix = f", {i + 1} OF {n}" if n > 1 else ""
            body.name = StringParameter(
                value=f"{r.section.pn_for(r.cut_length)} CABLE, {r.name}{suffix}"
            )
            out.append(body)
        for k, (spec, pose) in enumerate(zip(res.plugs, res.plug_poses)):
            if spec is None or pose is None:
                continue
            end = r.start if k == 0 else r.end
            end_link = res.points[0 if k == 0 else -1].link
            if link is not AUTO and end_link != link:
                continue
            out.append(_plug_part(r, k, spec, pose[0], pose[1]))
        return out

    def posed(self, robot: Any, pose: Mapping[str, float]) -> Assembly:
        """The harness drawn at robot ``pose`` (joint name -> rad), in world
        coordinates: every fixed waypoint and plug moves with its link
        (``robot.fk``) and each :class:`ServiceLoop` is re-formed between its
        moved neighbours so the run keeps its routed length — one continuous
        cable per run. Use it to show a pose; :meth:`link_parts` is what the
        robot (simulation, ROM) carries."""
        if self._context is not None or any(r.resolved is None for r in self.runs):
            self.resolve(None)
        tf = robot.fk(dict(pose))
        top = Assembly()
        top.name = StringParameter(value=self.name)
        for r in self.runs:
            sub_asm = Assembly()
            sub_asm.name = StringParameter(value=f"{r.pn} CABLE ASSY, {r.name}")
            for part in _posed_parts(self, r, tf):
                sub_asm.add_component(part)
            top.add_component(sub_asm)
        return top

    def _body_bom(self, r: Run, piece_len: float, i: int, n: int) -> Dict[str, Any]:
        s = r.section
        share = piece_len / max(r.length, 1e-9)
        cut = r.cut_length * share
        mass = s.mass_g_per_m * r.cut_length / 1000.0 * share / 1000.0
        info: Dict[str, Any] = {
            "designation": f"{s.description}, {r.name}",
            "category": "Electronics/Cables",
            "mass_kg": round(mass, 6),
            "mass_source": "estimate",
            "extra": {
                "run": r.name,
                "harness": self.name,
                "piece": f"{i + 1}/{n}",
                "route_mm": round(r.length, 1),
                "cut_mm": r.cut_length,
            },
        }
        if s.buy == "bulk":
            info.update(
                procurement="stock", stock=s.part_number, cut_length=round(cut, 1)
            )
            if s.unit_cost is not None:
                info.update(
                    unit_cost=round(s.unit_cost * cut / 1000.0, 4), currency=s.currency
                )
        elif i == 0:  # an assembly cable is bought once, counted on its first piece
            info.update(procurement="buy", part_number=s.pn_for(r.cut_length))
            if s.unit_cost is not None:
                info.update(unit_cost=s.unit_cost, currency=s.currency)
        else:
            info.update(exclude=True)
        return info

    # ------------------------------------------------------------- robot side
    def link_parts(self, link: Optional[str]) -> List[Any]:
        """Fresh cable pieces + plugs fixed to robot ``link`` (rest-pose world
        coordinates), for a ``Link.make`` factory. Resolves without an
        assembly the first time."""
        if self._context is not None or any(r.resolved is None for r in self.runs):
            self.resolve(None)
        out: List[Any] = []
        for r in self.runs:
            out += self._run_parts(r, link=link)
        return out

    def part_names(self, plugs: bool = False) -> List[str]:
        """Names of the cable pieces (and the plugs) the harness builds."""
        names = []
        for r in self.runs:
            for part in self._run_parts(r, link=AUTO):
                if plugs or isinstance(part, CableBody):
                    names.append(part.name.value)
        return names

    def flexible(self) -> Tuple[str, ...]:
        """Part names for ``RomSpec.flexible`` (cables bend out of the way)."""
        return tuple(self.part_names())

    def collide_part(self, part: str, link: str = "") -> bool:
        """For ``export_mjcf(collide_part=...)``: cables stay out of contacts."""
        return part not in set(self.part_names())

    def sources(self) -> Dict[str, Any]:
        """Part name -> procurement source for ``motion.project.bom_lines``:
        cable pieces carry ``<section PN> L<cut>`` (so each cut length is a
        line), plugs their housing PN; mass in grams."""
        out: Dict[str, Any] = {}
        for r in self.runs:
            for part in self._run_parts(r, link=AUTO):
                b = part.__bom__() or {}
                if b.get("exclude"):
                    continue
                if isinstance(part, CableBody):
                    pn = (
                        f"{r.section.part_number} L{r.cut_length:.0f}"
                        if r.section.buy == "bulk"
                        else r.section.pn_for(r.cut_length)
                    )
                else:
                    pn = b.get("part_number")
                out[part.name.value] = CableSource(
                    part_number=pn,
                    mass_g=round(1000.0 * float(b.get("mass_kg") or 0.0), 3),
                    price_usd=b.get("unit_cost"),
                )
        return out

    # ------------------------------------------------------------------ checks
    def findings(self) -> List[Finding]:
        """Static checks: CBL-001 (bend radius below the section's minimum;
        moving radius for service loops), CBL-003 (no stock length long
        enough), CBL-004 (a run crossing links without a ServiceLoop),
        CBL-005 (a flat cable bending in its own plane)."""
        out: List[Finding] = []
        for r in self.runs:
            res = r._res()
            for _, path in res.pieces:
                for b in path.bends:
                    pt = _bend_point(res.points, b.point)
                    moving = bool(pt and pt.moving)
                    need = r.section.min_bend_radius(moving) + (
                        r.sleeve[1] if r.sleeve else 0.0
                    )
                    if path.rolled:
                        need = 3.0 * r.section.rolled[0]
                    if b.radius + 1e-6 < need:
                        out.append(
                            Finding(
                                "CBL-001",
                                "error",
                                r.name,
                                f"bend at {tuple(round(c, 1) for c in b.point)} has radius {b.radius:.1f} mm "
                                f"< {need:.1f} mm ({'moving' if moving else 'static'} minimum for "
                                f"{r.section.name}): move the waypoints apart or soften the corner",
                                b.radius,
                            )
                        )
            if r.section.shape == "flat" and res.width_axis is not None:
                folds = [p.p for p in res.points if p.fold]
                bent = [
                    (stretch[i], off)
                    for stretch in _flat_stretches(res.points)
                    for i, off in hard_bends(stretch, res.width_axis)
                ]
                for corner, off in bent:
                    if any(dist(corner, f) < 1e-6 for f in folds):
                        continue  # a deliberate fold
                    out.append(
                        Finding(
                            "CBL-005",
                            "error",
                            r.name,
                            f"the flat cable bends in its own plane at {tuple(round(c, 1) for c in corner)} "
                            f"({off:.0f} deg off its width axis): fold it, turn the port, or move the waypoint "
                            "so the bend axis runs along the ribbon's width",
                            off,
                        )
                    )
            if (
                r.section.buy == "assembly"
                and r.cut_length > max(r.section.lengths) + 1e-6
            ):
                out.append(
                    Finding(
                        "CBL-003",
                        "error",
                        r.name,
                        f"needs {r.cut_length:.0f} mm but the longest {r.section.name} is "
                        f"{max(r.section.lengths):.0f} mm",
                        r.cut_length,
                    )
                )
            if (
                r.crosses()
                and not r.crosses_on_axis()
                and not any(isinstance(v, ServiceLoop) for v in r.via)
            ):
                out.append(
                    Finding(
                        "CBL-004",
                        "warn",
                        r.name,
                        "crosses a moving joint without a ServiceLoop: add one where it spans the joint",
                    )
                )
        return out

    def reach(self, robot: Any, steps: int = 7) -> List[Finding]:
        """CBL-002: sweep every joint between the links a run touches over its
        limits (each joint alone, then every combination of their limits) and
        check the taut path through the moved waypoints stays within the
        run's routed length. ``robot`` needs ``fk(pose)`` (link -> pose with
        ``apply(point)``), ``joints`` and ``parent_joint(link)``."""
        out: List[Finding] = []
        if self._context is not None or any(r.resolved is None for r in self.runs):
            self.resolve(None)
        for r in self.runs:
            if not r.crosses():
                continue
            pts = [p for p in r._res().points if p.kind not in ("loop", "split")]
            joints = _joints_between(robot, {p.link for p in pts})
            limited = [j for j in joints if getattr(j, "limits", None)]
            # rounded corners are shorter than the waypoints' polyline; a joint
            # crossed on its axis has no loop, so compare like with like
            rounding = (
                polyline_length([p.p for p in pts]) - r.length
                if r.crosses_on_axis()
                else 0.0
            )
            avail = r.length
            worst = (0.0, {})
            for pose in _poses(limited, steps):
                tf = robot.fk(pose)
                moved = [tf[p.link].apply(p.p) if p.link in tf else p.p for p in pts]
                taut = sum(dist(moved[i], moved[i + 1]) for i in range(len(moved) - 1))
                taut -= rounding
                if taut > worst[0]:
                    worst = (taut, pose)
            taut, pose = worst
            if taut > avail + 1e-6:
                where = (
                    ", ".join(f"{k}={math.degrees(v):.0f}deg" for k, v in pose.items())
                    or "rest"
                )
                out.append(
                    Finding(
                        "CBL-002",
                        "error",
                        r.name,
                        f"too short at {where}: needs {taut:.1f} mm taut, routed {avail:.1f} mm "
                        f"(add {taut - avail:.1f} mm to its ServiceLoop)",
                        taut - avail,
                    )
                )
            r.reach_margin = avail - taut  # type: ignore[attr-defined]
        return out

    # ----------------------------------------------------------------- exports
    def cable_rows(self) -> List[Dict[str, Any]]:
        rows = []
        for r in self.runs:
            a, b = r._res().plugs
            rows.append(
                {
                    "harness": self.name,
                    "run": r.name,
                    "part_number": r.pn,
                    "from": r.start.label,
                    "from_connector": a.kind if a else "solder",
                    "to": r.end.label,
                    "to_connector": b.kind if b else "solder",
                    "section": r.section.name,
                    "conductors": r.section.conductors,
                    "awg": r.section.awg or "",
                    "od_mm": round(r.od, 2),
                    "route_mm": round(r.length, 1),
                    "service_loop_mm": round(r.loop_extra, 1),
                    "cut_mm": r.cut_length,
                    "buy": r.section.pn_for(r.cut_length),
                    "sleeve": r.sleeve[0] if r.sleeve else "",
                    "folds": sum(1 for p in r._res().points if p.fold),
                    "min_bend_mm": round(
                        min(
                            (pth.min_radius or math.inf for _, pth in r._res().pieces),
                            default=math.inf,
                        ),
                        1,
                    )
                    if any(p.bends for _, p in r._res().pieces)
                    else "",
                }
            )
        return rows

    def connector_rows(self) -> List[Dict[str, Any]]:
        rows = []
        for r in self.runs:
            for k, spec in enumerate(r._res().plugs):
                end = r.start if k == 0 else r.end
                rows.append(
                    {
                        "harness": self.name,
                        "run": r.name,
                        "end": "A" if k == 0 else "B",
                        "device": end.label,
                        "kind": spec.kind if spec else "solder",
                        "housing_pn": spec.housing_pn if spec else "",
                        "crimp_pn": spec.crimp_pn if spec else "",
                        "crimps": spec.crimps if spec else 0,
                        "pins": spec.pins if spec else r.section.conductors,
                        "moulded": bool(spec and spec.moulded),
                    }
                )
        return rows

    def cut_list(self) -> List[Dict[str, Any]]:
        """Bulk cable grouped by section: the cuts and the metres to buy
        (sum of cuts + 10 % waste, rounded up to 0.5 m)."""
        groups: Dict[str, List[Run]] = {}
        for r in self.runs:
            if r.section.buy == "bulk":
                groups.setdefault(r.section.name, []).append(r)
        rows = []
        for name, runs in groups.items():
            s = runs[0].section
            total = sum(r.cut_length for r in runs)
            buy_m = math.ceil(total * 1.1 / 500.0) * 0.5
            rows.append(
                {
                    "section": name,
                    "part_number": s.part_number,
                    "cuts": len(runs),
                    "cuts_mm": " ".join(f"{r.name}:{r.cut_length:.0f}" for r in runs),
                    "total_mm": round(total, 1),
                    "buy_m": buy_m,
                    "cost": round(buy_m * s.unit_cost, 2)
                    if s.unit_cost is not None
                    else "",
                    "currency": s.currency,
                }
            )
        return rows

    def crimp_rows(self) -> List[Dict[str, Any]]:
        """Crimp contacts per part number (not geometry: BOM lines)."""
        counts: Dict[str, Tuple[int, Optional[float]]] = {}
        for r in self.runs:
            for spec in r._res().plugs:
                if spec is not None and spec.crimps and spec.crimp_pn:
                    n, c = counts.get(spec.crimp_pn, (0, spec.crimp_cost))
                    counts[spec.crimp_pn] = (n + spec.crimps, c)
        return [
            {"part_number": pn, "qty": n, "unit_cost": c}
            for pn, (n, c) in sorted(counts.items())
        ]

    def bom_rows(self) -> List[Dict[str, Any]]:
        """Purchasing lines, fields of ``motion.project.BomLine``
        (``BomLine(**row)``): bulk cable in metres (qty = whole metres to buy,
        spec says how much), assembly cables by stock length, housings,
        crimps, sleeve."""
        rows: List[Dict[str, Any]] = []
        secs = {r.section.name: r.section for r in self.runs}  # custom sections too
        for c in self.cut_list():
            rows.append(
                dict(
                    part_number=c["part_number"],
                    description=f"{c['section']} cable",
                    qty=int(math.ceil(c["buy_m"])),
                    make="buy",
                    spec=f"{c['buy_m']} m for {c['cuts']} cuts ({c['cuts_mm']})",
                    unit_usd=secs[c["section"]].unit_cost,
                    subassembly=self.name,
                )
            )
        asm: Dict[str, int] = {}
        for r in self.runs:
            if r.section.buy == "assembly":
                pn = r.section.pn_for(r.cut_length)
                asm[pn] = asm.get(pn, 0) + 1
        for pn, n in sorted(asm.items()):
            s = next(
                r.section for r in self.runs if r.section.pn_for(r.cut_length) == pn
            )
            rows.append(
                dict(
                    part_number=pn,
                    description=s.description,
                    qty=n,
                    make="buy",
                    spec=pn,
                    unit_usd=s.unit_cost,
                    subassembly=self.name,
                )
            )
        housings: Dict[str, Tuple[int, PlugSpec]] = {}
        for r in self.runs:
            for spec in r._res().plugs:
                if spec is not None and spec.ordered:
                    pn = spec.housing_pn or spec.kind
                    housings[pn] = (housings.get(pn, (0, spec))[0] + 1, spec)
        for pn, (n, spec) in sorted(housings.items()):
            rows.append(
                dict(
                    part_number=pn,
                    description=spec.description,
                    qty=n,
                    make="buy",
                    spec=spec.kind,
                    unit_usd=spec.unit_cost,
                    subassembly=self.name,
                )
            )
        for c in self.crimp_rows():
            rows.append(
                dict(
                    part_number=c["part_number"],
                    description="Crimp contact",
                    qty=c["qty"],
                    make="buy",
                    spec="crimp",
                    unit_usd=c["unit_cost"],
                    subassembly=self.name,
                )
            )
        sleeves: Dict[str, float] = {}
        for r in self.runs:
            if r.sleeve:
                sleeves[r.sleeve[0]] = sleeves.get(r.sleeve[0], 0.0) + r.cut_length
        for pn, mm in sorted(sleeves.items()):
            m = math.ceil(mm * 1.1 / 500.0) * 0.5
            rows.append(
                dict(
                    part_number=pn,
                    description="Cable sleeve",
                    qty=int(math.ceil(m)),
                    make="buy",
                    spec=f"{m} m",
                    unit_usd=None,
                    subassembly=self.name,
                )
            )
        return rows

    def cables_csv(self) -> str:
        return _csv(self.cable_rows())

    def connectors_csv(self) -> str:
        return _csv(self.connector_rows())

    def cut_list_csv(self) -> str:
        return _csv(self.cut_list())

    def write(self, folder: Any) -> List[str]:
        """Write ``cables.csv``, ``connectors.csv``, ``cut_list.csv`` and
        ``harness_bom.csv`` into ``folder``; returns the paths."""
        from pathlib import Path as _P

        d = _P(folder)
        d.mkdir(parents=True, exist_ok=True)
        out = []
        for fname, text in (
            ("cables.csv", self.cables_csv()),
            ("connectors.csv", self.connectors_csv()),
            ("cut_list.csv", self.cut_list_csv()),
            ("harness_bom.csv", _csv(self.bom_rows())),
        ):
            (d / fname).write_text(text)
            out.append(str(d / fname))
        return out


@dataclass(frozen=True)
class CableSource:
    """Duck-typed ``motion.massprops.Purchased`` for ``bom_lines`` sources."""

    part_number: str
    mass_g: float
    price_usd: Optional[float] = None
    qty: int = 1
    source: str = "cadbuildr.electronics.cables"
    verify: Tuple[str, ...] = ()


# =========================================================================== internals
def _csv(rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return ""
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def _add_crimp_lines(asm: Any, crimps: List[Dict[str, Any]]) -> None:
    try:
        from cadbuildr.bom import add_bom_line
    except ImportError:  # cadbuildr-bom is optional: crimps are still in bom_rows()
        return
    for c in crimps:
        add_bom_line(
            asm,
            designation="Crimp contact",
            part_number=c["part_number"],
            quantity=c["qty"],
            category="Electronics/Crimp contacts",
            unit_cost=float(c["unit_cost"] or 0.0),
            currency="USD",
        )


def _tf(anchor: Any, context: Any) -> Tuple[Vec, List[float]]:
    from cadbuildr.foundation.math_utils import tf_relative_to_frame

    if context is not None:
        from cadbuildr.foundation.compute_functions import tf_in_component

        t, q = tf_in_component(anchor.frame, context)
    else:
        t, q = tf_relative_to_frame(anchor.frame)
    return (float(t[0]), float(t[1]), float(t[2])), [float(c) for c in q]


def _rot(q: Sequence[float], v: Sequence[float]) -> Vec:
    from cadbuildr.foundation.math_utils import quaternion_rotate_vector

    r = quaternion_rotate_vector(list(q), list(v))
    return (float(r[0]), float(r[1]), float(r[2]))


def _is_interface(x: Any) -> bool:
    return type(x).__name__ == "Interface" and hasattr(x, "anchor")


def _is_anchor(x: Any) -> bool:
    return type(x).__name__ == "Anchor" and hasattr(x, "frame")


def _point_of(target: Any, context: Any) -> Vec:
    if isinstance(target, Via):
        target = target.target
    if _is_interface(target):
        target = target.anchor
    if _is_anchor(target):
        return _tf(target, context)[0]
    try:
        x, y, z = target
        return (float(x), float(y), float(z))
    except (TypeError, ValueError):
        raise RouteError(
            f"cannot read a waypoint from {target!r}: give (x, y, z), an Anchor or an interface"
        ) from None


_FLIP_X = [0.0, 1.0, 0.0, 0.0]


def _end_pose(
    end: End, run: Run, context: Any
) -> Tuple[
    Vec, Vec, Optional[PlugSpec], Optional[Tuple[Vec, List[float]]], Optional[Vec]
]:
    """(exit point, exit direction, plug spec, plug pose, width axis) of an end."""
    from cadbuildr.foundation.math_utils import quaternion_multiply

    tgt = end.target
    kind = None
    is_header = False
    if _is_interface(tgt):
        from cadbuildr.foundation.interfaces import spec_of

        spec = spec_of(tgt)
        tname = type(spec).__name__
        if tname == "ConnectorPort":
            kind = getattr(spec, "kind", None)
        elif tname == "HeaderPins":
            kind = f"dupont-{int(spec.positions)}"
            is_header = True
            if int(getattr(spec, "rows", 1) or 1) != 1:
                raise MateError(
                    f"run {run.name!r}: only 1-row headers take a dupont plug "
                    f"(got {spec.rows} rows)"
                )
        anchor = tgt.anchor
    elif _is_anchor(tgt):
        anchor = tgt
    else:
        anchor = None
    if anchor is not None:
        t, q = _tf(anchor, context)
        z = _rot(q, (0.0, 0.0, 1.0))
        xax = _rot(q, (1.0, 0.0, 0.0))
    else:
        try:
            p, d, *xa = tgt
            t = (float(p[0]), float(p[1]), float(p[2]))
            z = unit(tuple(float(c) for c in d))
        except (TypeError, ValueError):
            raise RouteError(
                f"run {run.name!r}: cannot read an end from {tgt!r}: give "
                "(point, direction[, x_axis]), an Anchor or a port interface"
            ) from None
        from cadbuildr.foundation.math_utils import quaternion_from_directions

        q = [
            float(c)
            for c in quaternion_from_directions(z, tuple(xa[0]) if xa else None)
        ]
        xax = _rot(q, (1.0, 0.0, 0.0))
    want = end.connector
    if want == AUTO:
        want = kind
    if want is not None and str(want).lower() in BARE_KINDS:
        want = None  # the device takes bare wire (solder pads, screw terminal)
    if want is None:
        return t, z, None, None, xax
    spec_p = plug(want)
    if run.section.fitted:
        spec_p = replace(spec_p, moulded=True, crimps=0, crimp_pn="")
    if kind is not None and str(kind).lower() not in (spec_p.kind, *spec_p.fits):
        raise MateError(
            f"run {run.name!r}: a {spec_p.kind!r} plug does not fit the {kind!r} port"
        )
    if spec_p.mates == "header" and kind is not None and not is_header:
        raise MateError(
            f"run {run.name!r}: {spec_p.kind!r} mates a pin header, not a {kind!r} port"
        )
    if spec_p.mates == "header":
        # HeaderSocket faces the pins: plug frame = pins frame flipped about X
        qp = quaternion_multiply(q, _FLIP_X)
        exit_dir = z  # housing runs along the pins
    else:
        qp = q
        exit_dir = z
    aside, behind = spec_p.leaves
    exit_pt = add(t, mul(exit_dir, behind))
    if spec_p.elbow:
        exit_dir = _rot(q, (0.0, 1.0, 0.0))
        exit_pt = add(exit_pt, mul(exit_dir, aside))
    return exit_pt, exit_dir, spec_p, (t, [float(c) for c in qp]), xax


def _resolve(r: Run, context: Any) -> Resolved:
    a_pt, a_dir, a_spec, a_pose, a_x = _end_pose(r.start, r, context)
    b_pt, b_dir, b_spec, b_pose, _ = _end_pose(r.end, r, context)
    lead = (
        lambda e: e.lead if e.lead is not None else max(3.0 * r.od, 5.0)
    )  # noqa: E731
    pts: List[Point_] = [
        Point_(a_pt, r.start.link, "end"),
        Point_(add(a_pt, mul(a_dir, lead(r.start))), r.start.link, "lead"),
    ]
    pending_loop: Optional[ServiceLoop] = None
    raw_via = list(r.via)
    for v in raw_via:
        if isinstance(v, ServiceLoop):
            if pending_loop is not None:
                raise RouteError(
                    f"run {r.name!r}: two ServiceLoops in a row need a waypoint between"
                )
            pending_loop = v
            continue
        link = v.link if isinstance(v, Via) else None
        p = Point_(
            _point_of(v, context),
            link,
            "via",
            fold=bool(getattr(v, "fold", False)),
            axial=bool(getattr(v, "axial", False)),
        )
        if p.axial and r.section.shape == "flat" and r.section.rolled is None:
            raise RouteError(
                f"run {r.name!r}: section {r.section.name!r} has no rolled size"
            )
        if pending_loop is not None:
            _insert_loop(pts, p, pending_loop, r)
            pending_loop = None
        pts.append(p)
    tail = [
        Point_(add(b_pt, mul(b_dir, lead(r.end))), r.end.link, "lead"),
        Point_(b_pt, r.end.link, "end"),
    ]
    if pending_loop is not None:
        _insert_loop(pts, tail[0], pending_loop, r)
    pts += tail
    # waypoints without a link ride with the previous fixed point; the second
    # half of a service loop rides with the point after it (the run splits
    # between links in the middle of the loop)
    last = r.start.link
    for p in pts:
        if p.link is None and p.kind == "via":
            p.link = last
        if p.kind != "loop":
            last = p.link
    for i, p in enumerate(pts):
        if p.kind == "loop":
            if p.half == 0:
                p.link = next(
                    (q.link for q in reversed(pts[:i]) if q.kind != "loop"),
                    r.start.link,
                )
            else:
                p.link = next(
                    (q.link for q in pts[i + 1 :] if q.kind != "loop"), r.end.link
                )
    pieces = _pieces(pts, r)
    return Resolved(pts, (a_spec, b_spec), (a_pose, b_pose), a_x, pieces)


def _insert_loop(pts: List[Point_], nxt: Point_, loop: ServiceLoop, r: Run) -> None:
    prev = pts[-1]
    span = sub(nxt.p, prev.p)
    toward = loop.toward if loop.toward is not None else perpendicular(unit(span))
    qs = loop_points(prev.p, nxt.p, float(loop.extra), toward)
    for k, q in enumerate(qs):
        pts.append(
            Point_(q, None, "loop", moving=loop.moving, half=int(k >= len(qs) / 2.0))
        )
    prev.moving = prev.moving or loop.moving
    nxt.moving = nxt.moving or loop.moving


def _pieces(pts: List[Point_], r: Run) -> List[Tuple[Optional[str], Path]]:
    """Split the route where the link changes (at the middle of that span)
    and where a rolled stretch starts or ends, and fillet each piece."""
    groups: List[Tuple[Optional[str], List[Vec], bool]] = [
        (pts[0].link, [pts[0].p], False)
    ]
    for i in range(1, len(pts)):
        a, b = pts[i - 1], pts[i]
        rolled = a.axial and b.axial and r.section.shape == "flat"
        if rolled != groups[-1][2]:
            groups.append((a.link, [a.p], rolled))
        if b.link != groups[-1][0]:
            mid = mul(add(a.p, b.p), 0.5)
            groups[-1][1].append(mid)
            groups.append((b.link, [mid], rolled))
        groups[-1][1].append(b.p)
    moving_r = max(
        r.radius, r.section.min_bend_radius(True) + (r.sleeve[1] if r.sleeve else 0.0)
    )
    moving = [q.p for q in pts if q.moving]

    def radius_at(p: Vec) -> float:
        return moving_r if any(dist(p, m) < 1e-6 for m in moving) else r.radius

    out = []
    for i, (link, ps, rolled) in enumerate(groups):
        if r.section.shape == "flat" and not rolled:
            # the flat cable ends on the outside of the tube it is rolled into
            if i and groups[i - 1][2]:
                ps = _trim(ps, r.section.rolled[0] / 2.0)
            if i + 1 < len(groups) and groups[i + 1][2]:
                ps = _trim(ps[::-1], r.section.rolled[0] / 2.0)[::-1]
        if len(dedupe(ps)) > 1:
            path = fillet(ps, radius_at)
            out.append((link, replace(path, rolled=True) if rolled else path))
    return out


def _trim(ps: List[Vec], by: float) -> List[Vec]:
    """``ps`` with ``by`` mm cut off its first straight."""
    ps = dedupe(ps)
    if dist(ps[0], ps[1]) <= by:
        raise RouteError(
            f"waypoint {ps[1]} is inside the rolled part of the cable; move it "
            f"more than {by:g} mm away from the axis"
        )
    return [add(ps[0], mul(unit(sub(ps[1], ps[0])), by))] + ps[1:]


def _flat_stretches(pts: List[Point_]) -> List[List[Vec]]:
    """The waypoints of a flat cable, cut where it is rolled into a tube."""
    out: List[List[Vec]] = [[pts[0].p]]
    for a, b in zip(pts, pts[1:]):
        if a.axial and b.axial:
            out.append([])
        out[-1].append(b.p)
    return [dedupe(ps) for ps in out]


def _bend_point(points: List[Point_], p: Vec) -> Optional[Point_]:
    for q in points:
        if dist(q.p, p) < 1e-6:
            return q
    return None


def _joints_between(robot: Any, links: set) -> List[Any]:
    """Joints on the tree paths joining ``links`` (union of each link's chain
    up to their common ancestor)."""
    chains = {}
    for l in links:
        chain = []
        cur = l
        while True:
            j = robot.parent_joint(cur)
            if j is None:
                break
            chain.append(j)
            cur = j.parent
        chains[l] = chain
    common = None
    for chain in chains.values():
        names = {j.name for j in chain}
        common = names if common is None else common & names
    common = common or set()
    seen, out = set(), []
    for chain in chains.values():
        for j in chain:
            if (
                j.name not in common
                and j.name not in seen
                and getattr(j, "kind", "revolute") != "fixed"
            ):
                seen.add(j.name)
                out.append(j)
    return out


def _poses(joints: List[Any], steps: int) -> Iterable[Dict[str, float]]:
    yield {}
    for j in joints:
        lo, hi = j.limits
        for k in range(steps):
            yield {j.name: lo + (hi - lo) * k / max(steps - 1, 1)}
    if 1 < len(joints) <= 8:
        for combo in itertools.product(
            *[(j.limits[0], 0.0, j.limits[1]) for j in joints]
        ):
            yield {j.name: v for j, v in zip(joints, combo)}


def _plug_part(
    r: Run, k: int, spec: PlugSpec, pos: Sequence[float], quat: Sequence[float]
) -> CablePlug:
    end = r.start if k == 0 else r.end
    p = CablePlug(spec.kind)
    p.spec = spec
    p.name = StringParameter(
        value=f"{spec.housing_pn or spec.kind} CONNECTOR, {r.name} {'A' if k == 0 else 'B'}"
        + (f" ({end.label})" if end.label else "")
    )
    p.frame.position = [float(c) for c in pos]
    p.frame.quaternion = [float(c) for c in quat]
    return p


def _posed_parts(h: "Harness", r: Run, tf: Mapping[str, Any]) -> List[Any]:
    """One cable body (+ plugs) for ``r`` with its links at ``tf``."""
    res = r._res()
    pts = res.points
    loops = [v for v in r.via if isinstance(v, ServiceLoop)]

    def move(q: Point_) -> Vec:
        return tf[q.link].apply(q.p) if q.link in tf else q.p

    # fixed points (moved) and, per ServiceLoop, its moved neighbours + held length
    fixed: List[Point_] = []
    gaps: List[
        Tuple[int, ServiceLoop, float, Vec]
    ] = []  # (insert after fixed[k], loop, held, toward)
    i, li = 0, 0
    while i < len(pts):
        q = pts[i]
        if q.kind != "loop":
            if q.kind != "split":
                fixed.append(
                    Point_(move(q), None, q.kind, q.moving, axial=q.axial)
                )
            i += 1
            continue
        j = i
        while j < len(pts) and pts[j].kind == "loop":
            j += 1
        a, b = pts[i - 1], pts[j]
        loop = loops[li] if li < len(loops) else ServiceLoop(0.0)
        li += 1
        held = polyline_length([a.p] + [x.p for x in pts[i:j]] + [b.p])
        toward = (
            loop.toward
            if loop.toward is not None
            else perpendicular(unit(sub(b.p, a.p)))
        )
        if a.link in tf:  # the loop's bulge turns with the link before it
            toward = sub(tf[a.link].apply(add(a.p, toward)), move(a))
        gaps.append((len(fixed) - 1, loop, held, toward))
        i = j

    def route(extras: List[float]) -> List[Path]:
        out_pts: List[Point_] = []
        g = 0
        for k, f in enumerate(fixed):
            out_pts.append(f)
            while g < len(gaps) and gaps[g][0] == k:
                _, loop, _, toward = gaps[g]
                if extras[g] > 1e-3:
                    for x in loop_points(f.p, fixed[k + 1].p, extras[g], toward):
                        out_pts.append(Point_(x, None, "loop", loop.moving))
                g += 1
        return [path for _, path in _pieces(out_pts, r)]

    # each loop takes up what its neighbours no longer span, then the whole
    # run is trimmed to its routed length (fillets shorten corners)
    extras = [
        max(held - dist(fixed[k].p, fixed[k + 1].p), 0.0) for k, _, held, _ in gaps
    ]
    paths = route(extras)
    for _ in range(4):
        err = r.length - sum(path.length for path in paths)
        live = [n for n, e in enumerate(extras) if e > 1e-3]
        if abs(err) < 0.1 or not live:
            break
        for n in live:
            extras[n] = max(extras[n] + err / len(live), 0.0)
        paths = route(extras)
    wa = res.width_axis
    lk0 = pts[0].link
    if wa is not None and lk0 in tf:
        wa = sub(tf[lk0].apply(add(pts[0].p, wa)), tf[lk0].apply(pts[0].p))
    out: List[Any] = []
    n = len(paths)
    for i, path in enumerate(paths):
        body = CableBody(
            r.section,
            path,
            width_axis=wa,
            od_extra=r.sleeve[1] if r.sleeve else 0.0,
            color=r.color,
            bom=h._body_bom(r, path.length, i, n),
        )
        suffix = f", {i + 1} OF {n}" if n > 1 else ""
        body.name = StringParameter(
            value=f"{r.section.pn_for(r.cut_length)} CABLE, {r.name}{suffix}"
        )
        out.append(body)
    for k, (spec, pose) in enumerate(zip(res.plugs, res.plug_poses)):
        if spec is None or pose is None:
            continue
        lk = pts[0 if k == 0 else -1].link
        pos, quat = pose
        if lk in tf:
            pos = tf[lk].apply(pos)
            quat = _qmul(_quat_of(tf[lk].R), quat)
        out.append(_plug_part(r, k, spec, pos, quat))
    return out


def _quat_of(R: Sequence[Sequence[float]]) -> List[float]:
    """Rotation matrix -> unit quaternion [w, x, y, z]."""
    tr = R[0][0] + R[1][1] + R[2][2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        q = [
            0.25 * s,
            (R[2][1] - R[1][2]) / s,
            (R[0][2] - R[2][0]) / s,
            (R[1][0] - R[0][1]) / s,
        ]
    elif R[0][0] > R[1][1] and R[0][0] > R[2][2]:
        s = math.sqrt(1.0 + R[0][0] - R[1][1] - R[2][2]) * 2
        q = [
            (R[2][1] - R[1][2]) / s,
            0.25 * s,
            (R[0][1] + R[1][0]) / s,
            (R[0][2] + R[2][0]) / s,
        ]
    elif R[1][1] > R[2][2]:
        s = math.sqrt(1.0 + R[1][1] - R[0][0] - R[2][2]) * 2
        q = [
            (R[0][2] - R[2][0]) / s,
            (R[0][1] + R[1][0]) / s,
            0.25 * s,
            (R[1][2] + R[2][1]) / s,
        ]
    else:
        s = math.sqrt(1.0 + R[2][2] - R[0][0] - R[1][1]) * 2
        q = [
            (R[1][0] - R[0][1]) / s,
            (R[0][2] + R[2][0]) / s,
            (R[1][2] + R[2][1]) / s,
            0.25 * s,
        ]
    n = math.sqrt(sum(c * c for c in q))
    return [c / n for c in q]


def _qmul(a: Sequence[float], b: Sequence[float]) -> List[float]:
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return [
        w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
        w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
        w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
        w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
    ]


__all__ = [
    "AUTO",
    "CableSource",
    "End",
    "Finding",
    "Harness",
    "Run",
    "ServiceLoop",
    "Via",
]
