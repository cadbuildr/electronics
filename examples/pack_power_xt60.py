"""XT60 male body envelope (21.6 x 15.7 x 8.4 [S88]), mouth toward +Y."""

from cadbuildr.foundation import show
from cadbuildr.electronics import PowerConnector, connector_for

print("connector for 25 A:", connector_for(25))
show(PowerConnector(name="XT60"))
