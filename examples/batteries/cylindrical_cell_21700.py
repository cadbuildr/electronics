"""A 21700 cell at its datasheet max envelope (Molicel P45B, 21.55 x 70.15 mm [S20])."""

from cadbuildr.foundation import show
from cadbuildr.electronics.batteries import CylindricalCell

cell = CylindricalCell(cell="21700")
print(cell.spec.sku, cell.d, cell.l, cell.mass_g, "g")
show(cell)
