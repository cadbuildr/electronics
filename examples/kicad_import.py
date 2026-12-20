"""Import any KiCad 5-10 ``.kicad_pcb`` and seat it in a generated PCBEnclosure.

    python examples/kicad_import.py path/to/board.kicad_pcb [kicad-packages3D-dir]
"""

from __future__ import annotations

import sys
from pathlib import Path

from cadbuildr.electronics import PCBEnclosure
from cadbuildr.electronics.kicad import import_kicad_pcb
from cadbuildr.foundation import Assembly, show


def build(board_path: str | Path, model_dirs: list[str] | None = None) -> Assembly:
    pcb = import_kicad_pcb(Path(board_path), model_dirs=model_dirs or [])
    print(pcb.report.summary())
    tray = PCBEnclosure(pcb, wall=2.0, standoff=4.0, headroom=12.0)
    asm = Assembly()
    asm.ground(tray)
    asm.connect(pcb.interface("bottom"), tray.interface("pcb_seat"))
    return asm


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(
            "Usage: python examples/kicad_import.py <path/to/board.kicad_pcb> [kicad-packages3D-dir]"
        )
    show(build(sys.argv[1], model_dirs=sys.argv[2:]))
