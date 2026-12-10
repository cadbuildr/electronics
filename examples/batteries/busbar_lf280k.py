"""Slotted copper busbar joining two face-to-face EVE LF280K cells (M6 poles)."""

from cadbuildr.foundation import show
from cadbuildr.electronics.batteries import Busbar

bar = Busbar(model="EVE LF280K", bar="1/8 x 1", current=200.0, gap=2.0)
print("pitch", bar.pitch, "hole", bar.hole, "ampacity", bar.ampacity)
show(bar)
