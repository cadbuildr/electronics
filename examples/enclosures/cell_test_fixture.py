"""Compression test fixture for a 260 x 100 x 60 mm prismatic cell.

Two 12 mm pressure plates clamp the cell's large faces with four M8 bolts and
nuts outside the cell outline; one plate carries a 1.5 x 1.2 mm groove for a
type K bead thermocouple from the centre of the cell face to the top edge.

Run: python cell_test_fixture.py  (or Play in the CADbuildr Prototype)
"""

from cadbuildr.foundation import show
from cadbuildr.electronics.enclosures import CellTestFixture

fixture = CellTestFixture(length=260, height=100, thickness=60, thermocouple=True)
print(f"M8 x {fixture.bolt_length:g} bolts, thermocouple groove {fixture.groove} mm")
show(fixture)
