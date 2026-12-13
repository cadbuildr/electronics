"""plane() sketches keep their position and rotation in the kernel."""

from cadbuildr.electronics.enclosures.features import plane


def test_plane_frame_is_rooted_at_the_part_origin():
    # A parentless sketch frame is read by the replicad kernel as "already in
    # component space", which dropped its pose: every cut-out landed on the
    # part's XY plane. plane() roots the frame at an identity origin frame.
    sketch = plane((10.0, 20.0, 30.0), z_axis=(1.0, 0.0, 0.0))
    frame = sketch.plane.frame
    assert list(frame.position) == [10.0, 20.0, 30.0]
    root = frame.top_frame
    assert root is not None
    assert root.name.value == "sketch_plane_origin"
    assert list(root.position) == [0.0, 0.0, 0.0]
    assert list(root.quaternion) == [1.0, 0.0, 0.0, 0.0]
    assert root.top_frame is None
