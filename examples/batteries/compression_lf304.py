"""Four EVE LF304 cells between end plates, sized for the 30 kN EOL swelling force [S35]."""

from cadbuildr.foundation import show
from cadbuildr.electronics.batteries import CompressionFixture

fx = CompressionFixture(model="EVE LF304", cells=4, rod="M10")
print(
    "preload",
    fx.preload,
    "N; design",
    fx.design_force,
    "N; rod stress",
    fx.rod_stress,
    "MPa",
)
show(fx)
