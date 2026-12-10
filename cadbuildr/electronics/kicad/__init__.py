"""Import existing boards: KiCad ``.kicad_pcb`` sources, or a vendor's
whole-board STEP when there is no source.

::

    from cadbuildr.electronics.kicad import import_kicad_pcb

    pcb = import_kicad_pcb("board.kicad_pcb", model_dirs=["~/kicad-packages3D"])
    print(pcb.report)          # bodies, missing models, inferred interfaces
    show(pcb)                  # or PCBEnclosure(pcb)

See ``docs/KICAD_IMPORT.md`` for what is read and how it was validated.
"""

from .importer import (
    STANDIN_COLOR,
    ImportReport,
    KicadComponent,
    KicadPCB,
    import_kicad_pcb,
    model_operation,
)
from .models import ModelResolver, ResolvedModel
from .reader import KicadBoard, KicadFootprint, KicadModel, KicadPad, read_kicad_pcb
from .sexpr import KicadFormatError
from .step_board import StepPCB, StepPort, pcb_from_step

__all__ = [
    "import_kicad_pcb",
    "read_kicad_pcb",
    "pcb_from_step",
    "StepPort",
    "StepPCB",
    "KicadPCB",
    "KicadComponent",
    "ImportReport",
    "KicadBoard",
    "KicadFootprint",
    "KicadModel",
    "KicadPad",
    "KicadFormatError",
    "ModelResolver",
    "ResolvedModel",
    "STANDIN_COLOR",
    "model_operation",
]
