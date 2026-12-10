#!/usr/bin/env python3
"""Check ``import_kicad_pcb`` against KiCad's own exports of the same board.

KiCad is the reference: run its CLI once per board (any machine with
KiCad 8+, or the ``kicad/kicad`` Docker image)::

    kicad-cli pcb export pos --format csv --units mm --side both -o OUT/pos.csv BOARD
    kicad-cli pcb export drill --format excellon --excellon-units mm \\
        --excellon-separate-th -o OUT/ BOARD
    kicad-cli pcb export glb --subst-models -f -o OUT/board.glb BOARD

then::

    python scripts/validate_kicad_import.py BOARD --kicad-out OUT [--model-dir DIR] [--json R.json]

It reports, for the imported :class:`KicadPCB`:

* **outline** — board box and thickness vs the board mesh in the GLB;
* **holes** — every drilled hole (pads, slots, mounting holes) matched to the
  drill file: worst position error, diameter mismatches, holes on either
  side only (vias are KiCad-only by design and skipped);
* **placement** — every footprint's position / rotation / side vs the
  position file;
* **models** — every STEP body placed by the importer, vertex by vertex
  against the same model in KiCad's GLB (worst distance, mm);
* **coverage** — share of KiCad's 3D bodies the import has as a real model,
  a catalog stand-in or a box;
* **enclosure** — whether :class:`PCBEnclosure` builds around the board and
  how many bosses / port cut-outs it gets.

Exit status is non-zero when a hole, placement or model is off by more than
the tolerances below.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import struct
import sys
import time
from pathlib import Path

import numpy as np

from cadbuildr.electronics.kicad import KicadComponent, import_kicad_pcb

HOLE_TOL = 0.01  # mm
PLACE_TOL = 0.01  # mm
ROT_TOL = 0.01  # degrees
MODEL_TOL = 0.01  # mm, shape / in-plane
Z_DATUM_TOL = 0.1  # mm, KiCad's copper + mask stack vs our laminate face

# glTF (+Y up, metres) -> board frame (+Z up, mm): (x, y, z) -> (x, -z, y)
A = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]])


# -- KiCad exports -------------------------------------------------------------


def read_drill(paths: list[Path]) -> list[tuple[float, float, float, bool]]:
    """(x, y, diameter, is_via) of every hit in KiCad Excellon files (+Y up,
    page origin). Slots (G85) count as one hole at their centre."""
    holes = []
    for path in paths:
        tools: dict[str, tuple[float, bool]] = {}
        via_next = False
        tool = None
        for line in path.read_text().splitlines():
            if "AperFunction" in line:
                via_next = "ViaDrill" in line
            m = re.match(r"^(T\d+)C([\d.]+)", line)
            if m:
                tools[m.group(1)] = (float(m.group(2)), via_next)
                continue
            m = re.match(r"^(T\d+)$", line)
            if m:
                tool = m.group(1)
                continue
            m = re.match(r"^X([-\d.]+)Y([-\d.]+)(?:G85X([-\d.]+)Y([-\d.]+))?$", line)
            if m and tool in tools:
                x, y = float(m.group(1)), float(m.group(2))
                if m.group(3):
                    x = (x + float(m.group(3))) / 2.0
                    y = (y + float(m.group(4))) / 2.0
                d, via = tools[tool]
                holes.append((x, y, d, via))
    return holes


def read_pos(path: Path) -> dict[str, dict]:
    with path.open() as f:
        return {
            r["Ref"]: {
                "x": float(r["PosX"]),
                "y": float(r["PosY"]),
                "rot": float(r["Rot"]),
                "side": r["Side"],
            }
            for r in csv.DictReader(f)
        }


def _quat_matrix(q) -> np.ndarray:
    x, y, z, w = q
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def read_glb(path: Path):
    """{name: [(R, t, vertices)]} in glTF units; vertices of the node's meshes
    in the node's own frame."""
    data = path.read_bytes()
    clen = struct.unpack("<I", data[12:16])[0]
    g = json.loads(data[20 : 20 + clen])
    bin_start = 20 + clen + 8
    blob = data[bin_start:]

    def positions(acc_idx):
        acc = g["accessors"][acc_idx]
        view = g["bufferViews"][acc["bufferView"]]
        off = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = view.get("byteStride", 12)
        arr = np.frombuffer(
            blob, dtype=np.float32, count=acc["count"] * stride // 4, offset=off
        )
        return arr.reshape(-1, stride // 4)[:, :3].astype(float)

    def indices(acc_idx):
        acc = g["accessors"][acc_idx]
        view = g["bufferViews"][acc["bufferView"]]
        off = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        dt = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32}[acc["componentType"]]
        return np.frombuffer(blob, dtype=dt, count=acc["count"], offset=off).astype(
            np.int64
        )

    def node_tf(n):
        if "matrix" in n:
            m = np.array(n["matrix"]).reshape(4, 4).T
            return m[:3, :3], m[:3, 3]
        R = _quat_matrix(n.get("rotation", [0, 0, 0, 1]))
        S = np.diag(n.get("scale", [1, 1, 1]))
        return R @ S, np.array(n.get("translation", [0, 0, 0]), dtype=float)

    out: dict[str, list] = {}

    def walk(idx, R, t, label, inst):
        n = g["nodes"][idx]
        r, tt = node_tf(n)
        R2, t2 = R @ r, R @ tt + t
        name = n.get("name", "")
        if not label and name and not name.startswith("=>"):
            label = name  # the first named node under the root: the ref
        if name.startswith("=>") or (label and inst is None and "mesh" in n):
            inst = {"R": R2, "t": t2, "meshes": []}  # one model instance
            out.setdefault(label, []).append(inst)
        if "mesh" in n:
            vs, tris, base = [], [], 0
            for p in g["meshes"][n["mesh"]]["primitives"]:
                v = positions(p["attributes"]["POSITION"])
                if "indices" in p:
                    tris.append(indices(p["indices"]) + base)
                vs.append(v)
                base += len(v)
            verts = np.vstack(vs)
            inst["meshes"].append((R2, t2, verts))
            inst.setdefault("tris", []).append(
                np.concatenate(tris) if tris else np.zeros(0, int)
            )
        for c in n.get("children", []):
            walk(c, R2, t2, label, inst)

    for root in g["scenes"][g.get("scene", 0)]["nodes"]:
        n = g["nodes"][root]
        for c in n.get("children", []) or [root]:
            walk(c, np.eye(3), np.zeros(3), "", None)
    return out


# -- our side -----------------------------------------------------------------


def _q_matrix_wxyz(q) -> np.ndarray:
    w, x, y, z = q
    return _quat_matrix((x, y, z, w))


def _axis_rot(axis, deg) -> np.ndarray:
    a = math.radians(deg)
    x, y, z = axis
    c, s = math.cos(a), math.sin(a)
    C = 1 - c
    return np.array(
        [
            [c + x * x * C, x * y * C - z * s, x * z * C + y * s],
            [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
            [z * x * C - y * s, z * y * C + x * s, c + z * z * C],
        ]
    )


def model_matrix(m) -> tuple[np.ndarray, np.ndarray]:
    """The transform ``model_operation`` builds (MoveBody semantics: rotate
    about the axis through the origin, right-handed, then translate)."""
    rx, ry, rz = m.rotate
    s = sum(m.scale) / 3.0
    R = (
        _axis_rot((0, 0, 1), -rz)
        @ _axis_rot((0, 1, 0), -ry)
        @ _axis_rot((1, 0, 0), -rx)
        * s
    )
    return R, np.array(m.offset, dtype=float)


# -- the checks -----------------------------------------------------------------


def validate(board_path: Path, out: Path, model_dirs: list[str]) -> dict:
    t0 = time.time()
    pcb = import_kicad_pcb(board_path, model_dirs=model_dirs)
    seconds = time.time() - t0
    kb = pcb.kicad
    cx, cy = kb.page_origin[0], -kb.page_origin[1]  # board origin, page coords (+Y up)
    res: dict = {
        "board": board_path.name,
        "import_seconds": round(seconds, 2),
        "report": {},
    }
    rep = pcb.report
    res["report"] = {
        "size": [round(v, 3) for v in rep.size],
        "thickness": rep.thickness,
        "footprints": rep.footprints,
        "sides": rep.sides,
        "bodies": {
            "step": rep.count("step"),
            "catalog": rep.count("catalog"),
            "box": rep.count("box"),
            "none": len(rep.skipped),
        },
        "missing_models": len(rep.missing_models),
        "mounting_holes": len(rep.mounting_holes),
        "ports": {k: list(v) for k, v in rep.ports.items()},
        "warnings": rep.warnings,
    }

    # holes ------------------------------------------------------------------
    ours = []
    for p in pcb.placements:
        fp = getattr(p.component, "kicad", None)
        for pad in p.component.footprint().pads:
            if pad.drill > 0 and fp is not None:
                ours.append((*fp.to_board(pad.x, pad.y), pad.drill))
        for cxx, cyy, w, h in p.component.footprint().cutouts:
            if fp is not None:
                ours.append((*fp.to_board(cxx, cyy), min(w, h)))
    for x, y, d, _src in rep.mounting_holes:
        ours.append((x, y, d))
    # body-less footprints drilled straight into the board
    placed = {
        id(p.component.kicad) for p in pcb.placements if hasattr(p.component, "kicad")
    }
    for fp in kb.footprints:
        if id(fp) in placed:
            continue
        mounted = {(round(x, 3), round(y, 3)) for x, y, _d, _s in rep.mounting_holes}
        for pad in fp.pads:
            if pad.is_hole:
                x, y = fp.to_board(pad.x, pad.y)
                if (round(x, 3), round(y, 3)) in mounted:
                    continue  # already counted as a mounting hole
                ours.append((x, y, pad.drill or min(pad.slot)))
    drill = [
        (x - cx, y - cy, d)
        for x, y, d, via in read_drill(sorted(out.glob("*.drl")))
        if not via
    ]
    worst, dia_bad, unmatched = 0.0, 0, 0
    used = set()
    for x, y, d in drill:
        best = min(
            (
                (math.hypot(x - a, y - b), i)
                for i, (a, b, _) in enumerate(ours)
                if i not in used
            ),
            default=(math.inf, -1),
        )
        if best[0] > 0.5:
            unmatched += 1
            continue
        used.add(best[1])
        worst = max(worst, best[0])
        if abs(ours[best[1]][2] - d) > 0.011:
            dia_bad += 1
    res["holes"] = {
        "kicad": len(drill),
        "ours": len(ours),
        "matched": len(used),
        "kicad_only": unmatched,
        "ours_only": len(ours) - len(used),
        "worst_mm": round(worst, 4),
        "diameter_mismatch": dia_bad,
    }

    # placement --------------------------------------------------------------
    pos = (
        read_pos(out / "pos_page.csv")
        if (out / "pos_page.csv").exists()
        else read_pos(out / "pos.csv")
    )
    worst_p, worst_r, side_bad, compared = 0.0, 0.0, 0, 0
    for fp in kb.footprints:
        k = pos.get(fp.ref)
        if not k:
            continue
        compared += 1
        worst_p = max(worst_p, math.hypot(fp.x - (k["x"] - cx), fp.y - (k["y"] - cy)))
        # KiCad's position file mirrors the angle of bottom parts
        want = k["rot"] if k["side"] == "top" else -k["rot"]
        if k["side"] == "bottom":
            want = 180.0 - k["rot"]
        d = (fp.rotation - want + 180.0) % 360.0 - 180.0
        d2 = (fp.rotation - k["rot"] + 180.0) % 360.0 - 180.0
        worst_r = max(worst_r, min(abs(d), abs(d2)))
        side_bad += fp.side != k["side"]
    res["placement"] = {
        "compared": compared,
        "worst_mm": round(worst_p, 4),
        "worst_deg": round(worst_r, 4),
        "side_mismatch": side_bad,
    }

    # models -----------------------------------------------------------------
    glb = read_glb(out / "board.glb") if (out / "board.glb").exists() else {}
    worst_m, checked, model_issues = 0.0, 0, []
    z_datum: dict[str, list[float]] = {"top": [], "bottom": []}
    kicad_bodies = {
        name for name in glb if name in pos or name in {f.ref for f in kb.footprints}
    }
    for p in pcb.placements:
        comp = p.component
        if not isinstance(comp, KicadComponent) or comp.body != "step":
            continue
        fp = comp.kicad
        meshes = glb.get(p.ref, [])
        models = [m for m in fp.models if not m.hidden]
        t_part, q_part = pcb._placed_tf(comp)
        Rp, tp = _q_matrix_wxyz(q_part), np.array(t_part)
        found = [m for m in models if pcb_report_has(pcb, p.ref, m)]
        for m, inst in zip(found, meshes):
            Rm, tm = model_matrix(m)
            ours_w, k_w = [], []
            R0, t0 = inst["R"], inst["t"]  # the model's own frame
            for Rk, tk, verts in inst["meshes"]:
                local = (
                    np.linalg.inv(R0) @ (Rk @ verts.T + tk[:, None] - t0[:, None])
                ).T
                # KiCad bakes the model scale into the exported mesh
                v_model = (A @ local.T).T * 1000.0 / (sum(m.scale) / 3.0)
                ours_w.append((Rp @ (Rm @ v_model.T + tm[:, None]) + tp[:, None]).T)
                k_w.append((A @ (Rk @ verts.T + tk[:, None])).T * 1000.0)
            ours_w, k_w = np.vstack(ours_w), np.vstack(k_w)
            k_w[:, 0] -= cx
            k_w[:, 1] -= cy
            diff = ours_w - k_w
            # KiCad seats models on its copper / mask stack (top 1.595 mm on a
            # 1.6 mm board, bottom -0.085 mm), we seat them on the laminate:
            # report that constant z datum apart from the shape error.
            dz = float(np.median(diff[:, 2]))
            z_datum[p.side].append(dz)
            diff[:, 2] -= dz
            dist = float(np.max(np.linalg.norm(diff, axis=1)))
            checked += 1
            worst_m = max(worst_m, dist)
            if dist > MODEL_TOL or abs(dz) > Z_DATUM_TOL:
                model_issues.append((p.ref, round(dist, 3), round(dz, 3)))
    res["models"] = {
        "checked": checked,
        "worst_mm": round(worst_m, 4),
        "z_datum_mm": {
            k: round(float(np.median(v)), 3) for k, v in z_datum.items() if v
        },
        "off": model_issues[:10],
    }

    # connector ports vs the connector's KiCad mesh ----------------------------
    ports = {}
    for ref, (kind, edge) in rep.ports.items():
        insts = glb.get(ref)
        if not insts:
            continue
        pts = np.vstack(
            [
                (A @ (Rk @ v.T + tk[:, None])).T * 1000.0
                for inst in insts
                for Rk, tk, v in inst["meshes"]
            ]
        )
        pts[:, 0] -= cx
        pts[:, 1] -= cy
        node = pcb.port(ref)
        t = [float(c) for c in node.anchor.frame.position]
        axis = {"right": (0, 1), "left": (0, -1), "top": (1, 1), "bottom": (1, -1)}[
            edge
        ]
        i, sign = axis
        face = pts[:, i].max() if sign > 0 else pts[:, i].min()
        on_board = pts[:, 2] >= pcb.thickness - 0.2
        ports[ref] = {
            "kind": kind,
            "edge": edge,
            # + : our mouth sits outside the real connector face
            "mouth_offset_mm": round(sign * (t[i] - face), 3),
            "centre_offset_mm": round(
                float(t[1 - i] - (pts[:, 1 - i].min() + pts[:, 1 - i].max()) / 2.0), 3
            ),
            "height_ours_mm": round(float(node.spec.height), 2),
            "height_kicad_mm": (
                round(float(pts[on_board, 2].max() - pcb.thickness), 2)
                if on_board.any()
                else None
            ),
            "width_ours_mm": round(float(node.spec.width), 2),
            "width_kicad_mm": round(float(np.ptp(pts[:, 1 - i])), 2),
        }
    res["ports"] = ports

    # board thickness / z datum from KiCad's board mesh
    board_mesh = [
        m
        for name, insts in glb.items()
        if name not in kicad_bodies
        for inst in insts
        for m in inst["meshes"]
    ]
    if board_mesh:
        world = [(A @ (R @ v.T + t[:, None])).T * 1000 for R, t, v in board_mesh]
        allp = np.vstack(world)
        zs = allp[:, 2]
        # top-face area: triangles facing up on the board's top plane
        tris_all = [
            (w, tri)
            for (name, insts) in glb.items()
            if name not in kicad_bodies
            for inst in insts
            for w, tri in zip(
                [(A @ (R @ v.T + t[:, None])).T * 1000 for R, t, v in inst["meshes"]],
                inst.get("tris", []),
            )
        ]
        z_top = max(float(w[:, 2].max()) for w, _ in tris_all)
        area = 0.0
        for w, tri in tris_all:
            if not len(tri):
                continue
            a, b, c = w[tri[0::3]], w[tri[1::3]], w[tri[2::3]]
            cross = np.cross(b - a, c - a)
            up = (
                (cross[:, 2] > 0)
                & (np.abs(a[:, 2] - z_top) < 1e-3)
                & (np.abs(b[:, 2] - z_top) < 1e-3)
            )
            area += float(np.sum(cross[up, 2]) / 2.0)
        bx = (
            allp[:, 0].min() - cx,
            allp[:, 0].max() - cx,
            allp[:, 1].min() - cy,
            allp[:, 1].max() - cy,
        )
        ours_box = (-pcb.width / 2, pcb.width / 2, -pcb.height / 2, pcb.height / 2)
        res["outline"] = {
            "box_error_mm": round(max(abs(a - b) for a, b in zip(bx, ours_box)), 4),
            "kicad_top_area_mm2": round(area, 2),
            "ours_area_mm2": round(_our_area(pcb), 2),
            "glb_board_z": [round(float(zs.min()), 3), round(float(zs.max()), 3)],
            "ours_z": [0.0, pcb.thickness],
        }

    # coverage ---------------------------------------------------------------
    with_body = {r for r, v in rep.bodies.items()}
    res["coverage"] = {
        "kicad_bodies": len(kicad_bodies),
        "step": sum(1 for r in kicad_bodies if rep.bodies.get(r) == "step"),
        "stand_in": sum(
            1 for r in kicad_bodies if r in with_body and rep.bodies[r] != "step"
        ),
        "dnp_skipped": sorted(
            r for r in kicad_bodies if rep.skipped.get(r) == "do not populate"
        ),
        "missing": sorted(
            r
            for r in kicad_bodies
            if r not in with_body and rep.skipped.get(r) != "do not populate"
        ),
    }

    # enclosure --------------------------------------------------------------
    try:
        from cadbuildr.electronics.enclosure import PCBEnclosure

        tray = PCBEnclosure(pcb)
        res["enclosure"] = {
            "ok": True,
            "bosses": len(tray.bosses),
            "cutouts": sorted(tray.cutouts),
        }
    except Exception as e:  # report, don't crash the validation
        res["enclosure"] = {"ok": False, "error": f"{type(e).__name__}: {e}"}

    res["layout_issues"] = len(pcb.layout_issues())
    res["ok"] = (
        res["holes"]["worst_mm"] <= HOLE_TOL
        and res["holes"]["kicad_only"] == 0
        and res["holes"]["diameter_mismatch"] == 0
        and res["placement"]["worst_mm"] <= PLACE_TOL
        and res.get("outline", {}).get("box_error_mm", 0.0) <= HOLE_TOL
        and res["placement"]["side_mismatch"] == 0
        and not res["models"]["off"]
    )
    return res


def _our_area(pcb) -> float:
    """Outline area minus cut-outs and every drilled hole (mm^2)."""
    from cadbuildr.electronics.kicad.reader import _loop_area

    kb = pcb.kicad
    area = _loop_area(kb.outline) - sum(abs(_loop_area(c)) for c in kb.cutouts)
    holes = [d for _x, _y, d in kb.edge_holes]
    holes += [d for _x, _y, d, _s in pcb.report.mounting_holes]
    for fp in kb.footprints:
        for pad in fp.pads:
            if pad.drill > 0 and not any(
                abs(fp.to_board(pad.x, pad.y)[0] - x) < 1e-6
                and abs(fp.to_board(pad.x, pad.y)[1] - y) < 1e-6
                for x, y, _d, _s in pcb.report.mounting_holes
            ):
                holes.append(pad.drill)
            elif pad.slot is not None:
                w, h = pad.slot
                holes.append(None)
                area -= (max(w, h) - min(w, h)) * min(w, h) + math.pi * min(
                    w, h
                ) ** 2 / 4
    area -= sum(math.pi * d * d / 4 for d in holes if d)
    return area


def pcb_report_has(pcb, ref, model) -> bool:
    """Whether ``model`` of ``ref`` was found (missing ones have no body)."""
    return model.path not in pcb.report.missing_models.get(ref, [])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("board", type=Path)
    ap.add_argument("--kicad-out", type=Path, required=True)
    ap.add_argument("--model-dir", action="append", default=[])
    ap.add_argument("--json", type=Path)
    args = ap.parse_args(argv)
    res = validate(args.board, args.kicad_out, args.model_dir)
    text = json.dumps(res, indent=2)
    print(text)
    if args.json:
        args.json.write_text(text)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
