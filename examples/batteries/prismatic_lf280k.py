"""EVE LF280K prismatic LFP cell: 173.6 x 72.0 x 204.6 body, M6 female poles
123.0 mm apart, 6 mm effective thread depth [S33]."""

from cadbuildr.foundation import show
from cadbuildr.electronics.batteries import PrismaticCell

cell = PrismaticCell(model="EVE LF280K")
print(cell.spec.model, cell.size, cell.spec.pole_cc, cell.spec.thread)
show(cell)
