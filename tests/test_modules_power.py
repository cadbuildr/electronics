from cadbuildr.electronics.modules import MODULES, ModulePart
from cadbuildr.electronics.power import (
    Load,
    PowerNetwork,
    Rail,
    Rated,
    Source,
    power_budget,
)


def test_every_module_builds_with_anchors():
    for key in MODULES:
        p = ModulePart(key)
        assert {"bottom", "top"} <= {a.name.value for a in p.anchors}
        assert p.spec.key == key


def _net(servo_peak=2.5, fuse=15.0, servo_window=(4.0, 8.0)):
    return PowerNetwork(
        Source("2S 18650", 6.0, 7.2, 8.4, 3.0, 30.0),
        series=[Rated("fuse", fuse), Rated("XT30", 15.0, awg=18)],
        rails=[Rail("VBAT", None), Rail("5V", 5.0, max_out_a=3.2)],
        loads=[
            Load("servo", "VBAT", 0.5, servo_peak, count=14, v_window=servo_window),
            Load("pi", "5V", 0.35, 0.6),
        ],
    )


def test_stall_current_and_overvoltage_are_caught():
    rules = {f["rule"] for f in power_budget(_net())}
    assert "PWR-001" in rules  # 14 × 2.5 A stall > 15 A fuse
    assert "PWR-003" in rules  # full 2S pack 8.4 V > servo 8.0 V overvoltage cutoff


def test_capped_design_passes():
    net = _net(servo_peak=0.9, fuse=20.0, servo_window=(4.0, 8.5))
    net.series[1] = Rated("XT30", 20.0, awg=16)
    errors = [f for f in power_budget(net) if f["severity"] == "error"]
    assert errors == []


def test_short_time_rating_downgrades_a_bounded_peak_to_warn():
    net = PowerNetwork(
        Source("2S 18650", 6.0, 7.2, 8.4, 3.0, 30.0),
        series=[Rated("XT30", 15.0, short_a=30.0), Rated("fuse", 20.0)],
        rails=[Rail("SERVO5V", 5.0, max_out_a=15.0, short_a=32.0)],
        loads=[
            Load("servo", "SERVO5V", 0.15, 1.5, count=12)
        ],  # 18 A rail, 16.7 A battery side
    )
    fs = {(f["rule"], f["parts"][0]): f["severity"] for f in power_budget(net)}
    assert fs[("PWR-004", "SERVO5V")] == "warn"
    assert fs[("PWR-001", "XT30")] == "warn"
    assert ("PWR-001", "fuse") not in fs
    net.rails[0].short_a = None
    assert {f["severity"] for f in power_budget(net) if f["rule"] == "PWR-004"} == {
        "error"
    }
