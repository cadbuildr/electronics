"""An 18650 holder bracket on a honeycomb grid with a 2 mm propagation gap [S145]."""

from cadbuildr.foundation import show
from cadbuildr.electronics.batteries import CellHolder

holder = CellHolder(cell="18650", columns=4, rows=3, grid="honeycomb", gap=2.0)
print(
    "pitch",
    round(holder.pitch, 2),
    "gap",
    round(holder.gap, 2),
    "footprint",
    holder.footprint,
)
show(holder)
