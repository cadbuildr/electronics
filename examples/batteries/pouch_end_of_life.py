"""Kokam SLPB60216216 25 Ah pouch at end of life: 6.5 mm + 10 % swelling [S42][S44]."""

from cadbuildr.foundation import show
from cadbuildr.electronics.batteries import PouchCell

cell = PouchCell(model="Kokam SLPB60216216", end_of_life=True)
print(cell.size, "swell", cell.swell)
show(cell)
