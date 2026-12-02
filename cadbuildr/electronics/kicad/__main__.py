"""``python -m cadbuildr.electronics.kicad <command>``

    list                         open boards you can import by name
    info    <board>              what the import maps / falls back on
    code    <board> [-o f.py]    write the board as foundation Python
    compare <name>               cross-check the library board against KiCad

``<board>`` is a ``.kicad_pcb`` path or an open-board name (``list``).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _load(board: str, **kw):
    from .build import import_kicad_pcb
    from .sources import OPEN_BOARDS, open_board

    if board in OPEN_BOARDS:
        return open_board(board, **kw)
    if not Path(board).exists():
        raise SystemExit(f"{board}: no such file and not an open board (see `list`)")
    return import_kicad_pcb(board, **kw)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m cadbuildr.electronics.kicad", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p = sub.add_parser("info")
    p.add_argument("board")
    p.add_argument("--json", action="store_true")
    p.add_argument("--verbose", "-v", action="store_true", help="one line per footprint")
    p = sub.add_parser("code")
    p.add_argument("board")
    p.add_argument("-o", "--out")
    p.add_argument("--pads", default="auto", choices=["auto", "all", "holes", "none"])
    p = sub.add_parser("compare")
    p.add_argument("name")
    args = ap.parse_args(argv)

    if args.cmd == "list":
        from .sources import OPEN_BOARDS

        for b in OPEN_BOARDS.values():
            extra = f"  (checks {b.compare})" if b.compare else ""
            print(f"{b.name:24s} {b.license:15s} {b.title}{extra}")
        return 0
    if args.cmd == "info":
        res = _load(args.board)
        if args.json:
            print(json.dumps(res.summary(), indent=2))
        else:
            print(res.report())
            if args.verbose:
                for it in res.items:
                    print(f"  {it.kind:8s} {it.ref:10s} {it.footprint:60s} {it.rule} {it.note}")
        return 0
    if args.cmd == "code":
        from .build import kicad_to_python

        src = kicad_to_python(_load(args.board, pads=args.pads))
        if args.out:
            Path(args.out).write_text(src)
            print(f"wrote {args.out} ({len(src.splitlines())} lines)")
        else:
            sys.stdout.write(src)
        return 0
    if args.cmd == "compare":
        from .compare import compare_boards
        from .sources import library_board, open_board

        lib = library_board(args.name)
        if lib is None:
            raise SystemExit(f"{args.name} has no library board to compare with")
        print(compare_boards(lib, open_board(args.name)).report())
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
