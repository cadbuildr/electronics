"""``Enclosure``: a case generated around what goes inside.

::

    from cadbuildr.vendors.arduino import ArduinoUno
    from cadbuildr.electronics.enclosures import Enclosure, PrintedShell

    case = Enclosure(contents=[ArduinoUno()], style=PrintedShell(vents="slots"))
    case.check()      # every boss under its hole, every cutout on its port

The assembly is a connect sequence: the style grounds its base and joins its
lid / panels / screws; each content's ``bottom`` connects to its seat; then
every mounting hole closes a loop on its boss and every port / feature on its
cutout / window — a moved connector fails loudly (``LoopMismatch``).
"""

from __future__ import annotations

from typing import Any, ClassVar, Dict, List, Optional, Sequence

from cadbuildr.foundation import Assembly
from cadbuildr.foundation.library import Num, OneOf
from cadbuildr.electronics._library import (
    assembly,
)  # ids electronics.enclosures:<Class>

from .errors import EnclosureError, FitError
from .fit import Fit, compute_fit
from .hardware import GLANDS, CableGland, MembraneVent, membrane_vent_spec
from .styles import STYLES, Style, make_style
from .styles.base import din912, screw_length


class Enclosure(Assembly):
    """Case around ``contents`` in a manufacturing ``style``.

    Args:
        contents: Parts / Assemblies to hold (ready boards, battery holders...).
        style: a style instance (``PrintedShell()``, ``SheetMetalShell()``,
            ``FlatPackBox()``, ``ExtrudedBox()``) or its name.
        clearance: gap between the contents and the inner walls.
        standoff: seat height above the floor (raised to clear leads).
        headroom: gap above the tallest item.
        gap: spacing between items.
        arrange: ``row`` (X), ``column`` (Y) or ``grid``.
        columns: items per row for ``arrange="grid"``.
        rotate: per-item turn about Z (multiples of 90 deg).
        min_inner: minimum cavity (x, y, h).
        screws: put stdlib DIN 912 screws in the content mounting holes.
        glands: cable glands as ``[(wall, thread), ...]`` (wall ``auto`` /
            ``+x``/``-x``/``+y``/``-y``), or ``(wall, thread, cable_od)`` with the
            measured cable OD (mm) so ``check()`` holds it against the clamp range.
        membrane_vents: screw-in pressure-equalisation vents ``[(wall, size)]``
            (``MEMBRANE_VENTS``: Gore PolyVent ``M12`` drawn, ``M6`` hole only).
        degassing_vent: ``(wall, model, hole)`` thermal-runaway vent
            (``DEGASSING_VENTS``); ``hole`` from its datasheet (unknown in the map).
        ip: IP intent (``"IP54"``, ``"IP67"``, ``"IPX7"``...). IP6X / IPX7 /
            IPX8 forbid vent openings and require a gasket and a membrane vent;
            IPX5 / IPX6 require a gasket (IEC 60529 [S136][S144]).
        panel_parts: panel-mount parts as ``[(wall, kind), ...]`` (``PANEL_PARTS``:
            rocker / toggle switch, panel USB-C, IEC inlet, DC jack, pot).
        name: assembly name.
    """

    def __init__(
        self,
        contents: Sequence[Any] = (),
        style: Any = "printed",
        *,
        clearance: float = 1.0,
        standoff: float = 4.0,
        headroom: float = 3.0,
        gap: float = 4.0,
        arrange: str = "row",
        columns: Optional[int] = None,
        rotate: Optional[Sequence[float]] = None,
        min_inner: Optional[Sequence[float]] = None,
        screws: bool = True,
        glands: Sequence[Any] = (),
        panel_parts: Sequence[Any] = (),
        membrane_vents: Sequence[Any] = (),
        degassing_vent: Optional[Sequence[Any]] = None,
        ip: Optional[str] = None,
        name: Optional[str] = None,
    ):
        super().__init__()
        self.name.value = name or "enclosure"
        style = make_style(style)
        self.ip = parse_ip(ip) if ip else None
        self.vents_spec = list(membrane_vents or [])
        for v in self.vents_spec:
            membrane_vent_spec(v[1] if isinstance(v, (tuple, list)) else str(v))
        if self.ip:
            check_ip_intent(self.ip, style, self.vents_spec)
        contents = list(contents or [])
        from .contents import read_content

        infos = [read_content(c) for c in contents]
        if rotate is None:
            rotate = style.rotations(infos)
        opts = dict(
            clearance=clearance,
            standoff=standoff,
            headroom=headroom,
            gap=gap,
            arrange=arrange,
            columns=columns,
            rotate=rotate,
            min_inner=min_inner,
        )
        opts.update(style.fit_options())
        fit = style.prepare(compute_fit(contents, **opts))
        self.style, self.fit, self.contents = style, fit, contents
        self.glands_spec = list(glands or [])
        fit.glands = self.glands_spec
        self.panel_spec = list(panel_parts or [])
        fit.panel_parts = self.panel_spec
        fit.membrane_vents = self.vents_spec
        self.degassing_spec = list(degassing_vent) if degassing_vent else None
        fit.degassing_vents = [self.degassing_spec] if self.degassing_spec else []
        shell = style.build(self, fit)
        self.shell = shell
        self.base = shell.base
        self.parts: Dict[str, Any] = dict(shell.parts)
        self.checks: List[str] = list(fit.skipped) + list(shell.notes)
        self._place_contents(fit, shell, screws)
        self._add_glands(fit, shell)
        self._add_vents(shell)
        leads = self.gland_table()
        self.gland_checks_by_content = False
        for c in contents:  # contents that check their leads (CellPack.check())
            if hasattr(c, "lead_glands"):
                c.lead_glands = list(leads)
                self.gland_checks_by_content = True
        self._expose_mounting()

    def _expose_mounting(self) -> None:
        """Re-export the shell's outside mounting interfaces (DIN clip, wall
        ears, rim) on the assembly, so a parent connects the whole case."""
        from cadbuildr.foundation import Part

        owners = [self.base] + [
            p
            for p in self.shell.parts.values()
            if isinstance(p, Part) and p is not self.base
        ]
        for owner in owners:
            for node in owner.interfaces:
                name = node.anchor.name.value
                group = node.group.value if node.group is not None else None
                if (owner is self.base and name in ("din", "rim")) or group in (
                    "wall",
                    "rack",
                    "slot",
                ):
                    self.expose(node, name, group=group)

    # -- contents -----------------------------------------------------------

    def _place_contents(self, fit: Fit, shell: Any, screws: bool) -> None:
        for p in fit.placed:
            seat = shell.seats.get(p.index)
            if seat is None:
                raise EnclosureError(
                    f"style {self.style.name} gave no seat for {p.info.label}"
                )
            self.connect(p.info.seat_node, seat, name=f"seat_{p.tag}")
        for m in fit.mounts:
            top = shell.boss_tops.get(m.key)
            if top is None:
                self.checks.append(
                    f"{m.placed.info.label}.{m.mount.name}: no boss in the {self.style.name} style"
                )
                continue
            self.connect(m.mount.node, top, name=f"{m.key}-check")
            if screws and m.mount.top is not None:
                depth = float(m.mount.top.spec.depth or 1.6)
                screw = din912(m.mount.size, screw_length(depth, 4.0))
                self.connect(
                    screw.interface("head_seat"), m.mount.top, name=f"screw_{m.key}"
                )
                self.parts[f"screw_{m.key}"] = screw
        for o in fit.openings:
            node = shell.openings.get(o.key)
            if node is None:
                self.checks.append(
                    f"{o.placed.info.label}.{o.opening.name}: no opening on {o.wall}"
                )
                continue
            self.connect(node, o.opening.node, name=f"{o.key}-check")
        for key, cap in shell.parts.items():
            if key.startswith("cap_"):
                self.connect(
                    cap.interface("cap"), shell.openings[key[len("cap_") :]], name=key
                )

    def _add_glands(self, fit: Fit, shell: Any) -> None:
        from .panel_parts import PanelMountPart

        for i, spec in enumerate(self.glands_spec, start=1):
            hole = shell.parts.get(f"gland_hole_{i}")
            if hole is None:
                continue
            thread = spec[1] if isinstance(spec, (tuple, list)) else str(spec)
            gland = CableGland(thread=thread)
            self.connect(gland.interface("seat"), hole, name=f"gland_{i}")
            self.parts[f"gland_{i}"] = gland
        for i, spec in enumerate(self.panel_spec, start=1):
            hole = shell.parts.get(f"panel_hole_{i}")
            if hole is None:
                continue
            kind = spec[1] if isinstance(spec, (tuple, list)) else str(spec)
            item = PanelMountPart(kind=kind)
            self.connect(item.interface("seat"), hole, name=f"panel_part_{i}")
            self.parts[f"panel_part_{i}"] = item

    def _add_vents(self, shell: Any) -> None:
        for i, spec in enumerate(self.vents_spec, start=1):
            hole = shell.parts.get(f"vent_hole_{i}")
            size = spec[1] if isinstance(spec, (tuple, list)) else str(spec)
            if hole is None:
                continue
            if membrane_vent_spec(size)["envelope"] is None:
                self.checks.append(
                    f"membrane vent {i} ({size}): hole cut, body not drawn (envelope unknown)"
                )
                continue
            vent = MembraneVent(size=size)
            self.connect(vent.interface("seat"), hole, name=f"vent_{i}")
            self.parts[f"vent_{i}"] = vent

    def gland_table(self) -> List[tuple]:
        """``[(thread, clamp_min, clamp_max, cable_od or None, strict), ...]`` of
        the glands; ``strict`` when the ``ip`` intent is IPX5 or tighter (a
        missing cable OD is then a warning)."""
        from .hardware import gland_spec

        ip = self.ip
        strict = bool(ip and (ip_sealed(ip) or (ip["water"] or 0) >= 5))
        out = []
        for spec in self.glands_spec:
            spec = tuple(spec) if isinstance(spec, (tuple, list)) else ("auto", spec)
            lo, hi = gland_spec(spec[1])["cable"]
            out.append(
                (
                    spec[1],
                    lo,
                    hi,
                    float(spec[2]) if len(spec) > 2 and spec[2] is not None else None,
                    strict,
                )
            )
        return out

    def __checks__(self) -> List[Dict[str, Any]]:
        """Sealing checks in the ``assembly.check()`` shape: gland vs the
        measured cable OD, snap closure over a gasket and the
        ``ip`` intent."""
        return sealing_issues(self)

    def bom(self) -> List[Dict[str, Any]]:
        """Grouped bill of materials of the case (contents excluded):
        ``[{item, qty, category, process?}]``."""
        from .bom import enclosure_bom

        return enclosure_bom(self)

    # -- reporting ----------------------------------------------------------

    @property
    def outer_size(self) -> tuple:
        """Outer (x, y, z) of the shell, mm."""
        return getattr(self.shell, "outer", None) or ()

    def summary(self) -> Dict[str, Any]:
        f = self.fit
        return {
            "style": self.style.name,
            "inner": [round(f.inner[0], 2), round(f.inner[1], 2), round(f.inner_h, 2)],
            "outer": [round(v, 2) for v in self.outer_size],
            "contents": [p.info.label for p in f.placed],
            "bosses": len(self.shell.boss_tops),
            "openings": sorted(self.shell.openings),
            "notes": list(self.checks),
        }


# --------------------------------------------------------------------------- #
# The configurable: a ready board in a generated case
# --------------------------------------------------------------------------- #


def _boards() -> Dict[str, Any]:
    """The ready boards whose vendor package is installed."""
    from cadbuildr.electronics.boards._moved import installed

    names = [
        "ArduinoUno",
        "ArduinoNano",
        "RaspberryPi5",
        "OrangePi5Pro",
        "ESP32S3DevKitC1",
        "ArduinoMega",
        "ESP32DevKit",
        "RaspberryPi",
        "RaspberryPiZero",
        "RaspberryPiPico",
        "Feather",
    ]
    return installed(names)


BOARDS: Dict[str, Any] = _boards()
VENTS = ["none", "slots", "hex", "round"]
SLOT_MOUNTS = ["2020", "3030", "4040"]
MOUNTS = ["none", "wall", "din"] + SLOT_MOUNTS


@assembly(
    category="Enclosures",
    name="Board enclosure",
    standard="Generated around a ready board",
    configurations={
        "ESP32 printed": dict(board="ESP32DevKit", style="printed"),
        "Uno printed, vented": dict(board="ArduinoUno", style="printed", vents="hex"),
        "Raspberry Pi sheet metal": dict(board="RaspberryPi", style="sheet_metal"),
        "Uno laser-cut box": dict(board="ArduinoUno", style="flatpack"),
        "Pico extruded aluminium": dict(board="RaspberryPiPico", style="extruded"),
        "Uno on DIN rail": dict(board="ArduinoUno", style="printed", din=True),
        "Raspberry Pi 5 printed, vented": dict(board="RaspberryPi5", vents="hex"),
        "Orange Pi 5 Pro on 2020 slot": dict(board="OrangePi5Pro", vents="slots", mount="2020"),
    },
)
class BoardEnclosure(Enclosure):
    """A ready electronics board in a case generated around it: bosses under
    its mounting holes, cutouts on its connectors, windows over its LEDs and
    buttons. Change the board and the case re-fits.

    Example::

        from cadbuildr.electronics.enclosures import BoardEnclosure

        BoardEnclosure(board="ArduinoUno", style="printed", wall=0)

    Frame (default inputs, mm): ``rim`` PlaneFace at (0, 0, 22.4), facing +Z.

    Args:
        board: the ready board (cadbuildr-electronics).
        style: manufacturing style.
        wall: wall / sheet / panel thickness (0 = the style's default).
        clearance: gap between the board and the inner walls.
        headroom: gap above the tallest component.
        closure: printed lid closure.
        vents: vent pattern on the lid.
        ears: wall-mount ears (printed).
        din: DIN-rail clip on the back (printed).
        mount: printed mounting in one word: ``none``, ``wall`` (ears),
            ``din`` (TS35 clip) or ``2020`` / ``3030`` / ``4040`` (T-slot tabs);
            overrides ``ears`` / ``din`` when not ``none``.
        bosses: printed bosses as ``self_tap`` pilots or heat-set ``insert``
            holes.
        gasket: rim gasket groove (printed, needs a 3.6 mm wall).
        gland: cable gland on the wall with fewest openings.
        screws: stdlib screws in the board mounting holes.
    """

    BOARDS: ClassVar[dict] = BOARDS
    STYLES: ClassVar[list] = list(STYLES)
    GLANDS: ClassVar[dict] = GLANDS

    def __init__(
        self,
        board: OneOf[BOARDS] = "ArduinoUno",
        style: OneOf[STYLES] = "printed",
        wall: Num(min=0, max=6, step=0.2) = 0,
        clearance: Num(min=0, max=10, step=0.5) = 1.0,
        headroom: Num(min=1, max=60, step=1) = 3,
        closure: OneOf[["screws", "snap"]] = "screws",
        vents: OneOf[VENTS] = "none",
        ears: bool = False,
        din: bool = False,
        gasket: bool = False,
        gland: OneOf[["none", "M12", "M16", "M20", "PG7"]] = "none",
        screws: bool = True,
        mount: OneOf[MOUNTS] = "none",
        bosses: OneOf[["self_tap", "insert"]] = "self_tap",
    ):
        if board not in self.BOARDS:
            raise EnclosureError(
                f"Unknown board {board!r}; pick one of {list(self.BOARDS)}"
            )
        if style not in STYLES:
            raise EnclosureError(f"Unknown style {style!r}; pick one of {list(STYLES)}")
        kwargs: Dict[str, Any] = {}
        if wall:
            kwargs["wall"] = float(wall)
        if mount not in MOUNTS:
            raise EnclosureError(f"Unknown mount {mount!r}; pick one of {MOUNTS}")
        if mount != "none":
            ears, din = mount == "wall", mount == "din"
        if style == "printed":
            kwargs.update(
                closure=closure,
                vents=vents,
                ears=bool(ears),
                din="TS35x7.5" if din else None,
                slot=mount if mount in SLOT_MOUNTS else None,
                bosses=bosses,
                gasket=1.5 if gasket else 0.0,
            )
            if gasket and not wall:
                kwargs["wall"] = 3.8
        elif vents != "none":
            kwargs["vents"] = vents
        self.board_name = board
        self.mount = mount
        pcb = self.BOARDS[board]()
        glands = [] if gland == "none" else [("auto", gland)]
        super().__init__(
            contents=[pcb],
            style=make_style(style, **kwargs),
            clearance=clearance,
            headroom=headroom,
            screws=screws,
            glands=glands,
            name=f"{board} enclosure",
        )
        self.pcb = pcb


# --------------------------------------------------------------------------- #
# IP intent and sealing checks ([S136][S144])
# --------------------------------------------------------------------------- #


def parse_ip(code: str) -> Dict[str, Any]:
    """``"IP67"`` -> ``{code, solid: 6, water: 7}``; ``X`` = not rated (None)."""
    import re

    m = re.fullmatch(r"\s*IP([0-6X])([0-9X])\s*", str(code).upper())
    if not m:
        raise FitError(f"ip must look like 'IP54', 'IP67' or 'IPX7', got {code!r}")
    a, b = m.groups()
    solid = None if a == "X" else int(a)
    water = None if b == "X" else int(b)
    if water is not None and water > 8:
        raise FitError(f"{code}: IPX9 (high-pressure jets) is not covered by the map")
    return dict(code=f"IP{a}{b}", solid=solid, water=water)


def ip_sealed(ip: Dict[str, Any]) -> bool:
    """IP6X (dust-tight) or IPX7 / IPX8 (immersion): continuous gasket,
    no vent openings, membrane vent for the pressure difference."""
    return (ip["solid"] or 0) >= 6 or (ip["water"] or 0) >= 7


def _style_vents(style: Any) -> bool:
    return str(getattr(style, "vents", "none") or "none") != "none"


def check_ip_intent(ip: Dict[str, Any], style: Any, vents: Sequence[Any]) -> None:
    """Raise ``FitError`` when the style cannot meet the IP intent:

    * IP6X / IPX7 / IPX8: no vent pattern (slots, hex, round), a rim gasket
      and at least one membrane vent ("Continuous gasket; membrane vents
      (not slots)"; "Full O-ring or gasket ..., no slot vents ... A membrane
      vent handles the dP" [S136][S144]; UN 38.3 T1 ~0.9 bar dP [S131]);
    * IPX5 / IPX6: a compressed gasket [S136]."""
    code, water = ip["code"], ip["water"] or 0
    gasket = float(getattr(style, "gasket", 0.0) or 0.0)
    if ip_sealed(ip):
        if _style_vents(style):
            raise FitError(
                f"{code}: vent openings ({style.vents}) let water and dust in; slot vents and "
                f"{code} are mutually exclusive. Use vents='none' and a membrane vent"
            )
        if not vents:
            raise FitError(
                f"{code}: a sealed case needs a membrane vent for the pressure difference "
                f"(~0.9 bar at the UN 38.3 T1 altitude test); add membrane_vents=[('auto', 'M12')]"
            )
    if ip_sealed(ip) or water >= 5:
        if gasket <= 0:
            raise FitError(
                f"{code}: needs a continuous rim gasket (PrintedShell(gasket=<ISO 3601 cord>))"
            )


def sealing_issues(case: Any) -> List[Dict[str, Any]]:
    from cadbuildr.foundation.checks import issue

    from .hardware import gland_spec

    out: List[Dict[str, Any]] = []
    name = case.name.value
    ip = case.ip
    style = case.style
    gasket = float(getattr(style, "gasket", 0.0) or 0.0)
    if gasket and getattr(style, "closure", None) == "snap":
        out.append(
            issue(
                "warning",
                "seal.snap_gasket_load",
                f"snap hooks are sized by strain only; nothing shows they hold the {gasket:g} mm "
                f"cord at its squeeze (gasket load data unknown)"
                + (f", so the {ip['code']} claim is not backed" if ip else ""),
                [name],
                fix="close the lid with screws (closure='screws') or test the hooks against the cord's compression load",
            )
        )
    for i, spec in enumerate(
        [] if getattr(case, "gland_checks_by_content", False) else case.glands_spec,
        start=1,
    ):
        if not isinstance(spec, (tuple, list)):
            spec = ("auto", spec)
        thread = spec[1]
        lo, hi = gland_spec(thread)["cable"]
        od = spec[2] if len(spec) > 2 else None
        if od is None:
            sev = "warning" if ip and (ip["water"] or 0) >= 5 else "info"
            out.append(
                issue(
                    sev,
                    "seal.gland_cable_od",
                    f"gland {i} ({thread}, clamps {lo:g}-{hi:g} mm): cable OD not given, so the seal is unchecked",
                    [name],
                    fix=f"pass the measured cable OD: glands=[({spec[0]!r}, {thread!r}, <OD mm>)]",
                )
            )
        elif not lo <= float(od) <= hi:
            from .hardware import gland_for

            try:
                better = f"use {gland_for(float(od))}"
            except Exception:
                better = "no stocked metric gland clamps it"
            out.append(
                issue(
                    "error",
                    "seal.gland_cable_od",
                    f"gland {i} ({thread}) clamps {lo:g}-{hi:g} mm; the {float(od):g} mm cable "
                    f"{'slips through' if float(od) < lo else 'does not fit'} [S110]",
                    [name],
                    delta={"mm": round(float(od) - (lo if float(od) < lo else hi), 2)},
                    fix=better,
                )
            )
    if ip:
        code, solid, water = ip["code"], ip["solid"] or 0, ip["water"] or 0
        if solid == 5 and _style_vents(style):
            out.append(
                issue(
                    "warning",
                    "seal.ip5x_vents",
                    f"{code}: vent openings need a dust filter or a labyrinth [S136]",
                    [name],
                    fix="back the vents with a filter, or use a membrane vent",
                )
            )
        if 4 <= water < 7 and _style_vents(style):
            out.append(
                issue(
                    "warning",
                    "seal.ipx4_openings",
                    f"{code}: openings must face down behind an overlapping lip; the lid vents face up [S136]",
                    [name],
                    fix="move the vents to downward faces or use a membrane vent",
                )
            )
        if water in (7, 8):
            out.append(
                issue(
                    "info",
                    "seal.ipx7_not_ipx5",
                    f"{code} does not imply IPX5 / IPX6 (jets); claim 'IPX5/IPX7' only if both are designed for [S144]",
                    [name],
                )
            )
    for i, spec in enumerate(case.vents_spec, start=1):
        size = spec[1] if isinstance(spec, (tuple, list)) else str(spec)
        v = membrane_vent_spec(size)
        if v["chamfer"]:
            out.append(
                issue(
                    "info",
                    "seal.vent_chamfer",
                    f"membrane vent {i} ({size}): Gore requires a housing chamfer on the {v['hole']:g} mm hole "
                    f"(size not in the map) and a {v['torque'][0]:g}-{v['torque'][1]:g} N.m torque [S112]",
                    [name],
                    fix="chamfer the hole per the Gore drawing",
                )
            )
    return out


__all__ = [
    "BOARDS",
    "BoardEnclosure",
    "Enclosure",
    "check_ip_intent",
    "ip_sealed",
    "parse_ip",
    "sealing_issues",
]
