"""plane() sketches hang off their part's frame, so a moved enclosure moves its shell."""

import pytest

from cadbuildr.vendors.raspberrypi import RaspberryPi5
from cadbuildr.electronics.enclosures import Enclosure
from cadbuildr.electronics.enclosures.features import plane
from cadbuildr.foundation import Part, show_dag


def test_plane_frame_is_rooted_at_the_part_frame():
    part = Part()
    sketch = plane(part, (10.0, 20.0, 30.0), z_axis=(1.0, 0.0, 0.0))
    frame = sketch.plane.frame
    assert list(frame.position) == [10.0, 20.0, 30.0]
    assert frame.top_frame is part.frame


def _parentless_frames(component):
    dag = show_dag(component)
    frame_type = dag["serializableNodes"]["Frame"]
    return [
        k
        for k, v in dag["DAG"].items()
        if v["type"] == frame_type and "top_frame" not in v.get("deps", {})
    ]


@pytest.mark.parametrize("style", ["printed", "sheet_metal", "flatpack", "extruded", "rack"])
def test_every_frame_of_an_enclosure_chains_to_its_root(style):
    # Any other parentless frame pins its part at the world origin when the
    # enclosure is moved.
    enc = Enclosure(contents=[RaspberryPi5()], style=style)
    enc.translate([200.0, 0.0, 100.0])
    assert len(_parentless_frames(enc)) == 1
