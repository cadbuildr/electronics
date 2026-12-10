"""cadbuildr.electronics.fpv: real-SKU FPV electronics."""

import pytest

from cadbuildr.foundation.dag_utils import show_dag
from cadbuildr.foundation.library import evaluate, get_manifest
from cadbuildr.electronics import fpv
from cadbuildr.electronics.fpv import (
    CAMERAS,
    LIPOS,
    RECEIVERS,
    STACKS,
    VTX_ANTENNAS,
    VTXS,
    FlightStack,
    LipoPack,
    LollipopAntenna,
    MicroCamera,
    Receiver,
    RxAntennaTube,
    VideoTransmitter,
    lipo_spec,
    stack_levels,
    stack_spec,
)


def _issues(obj):
    return [c for c in show_dag(obj).get("checks", []) if c["severity"] != "info"]


def test_published_figures():
    s = stack_spec("speedybee-f405-v4-55a")
    assert s["mount"] == 30.5 and s["stack_h"] == 18.3  # [S96][S97]
    assert CAMERAS["caddx-ratel-2"]["body"] == 19.0  # [S98]
    assert VTXS["tbs-unify-pro32-hv"]["size"] == (37.0, 25.0, 6.0)  # [S102]
    assert VTX_ANTENNAS["foxeer-lollipop-4-plus-mmcx"]["length"] == 60.0  # [S103]
    assert RECEIVERS["radiomaster-rp1"]["antenna_mm"] == 65.0  # [S104]
    assert lipo_spec("tattu-r-line-v3-6s-1300")["size"] == (75.0, 38.0, 38.0)
    with pytest.raises(KeyError):
        lipo_spec("nope")
    with pytest.raises(KeyError):
        stack_spec("nope")


def test_stack_levels_fit_the_published_height():
    lv = stack_levels("speedybee-f405-v4-55a")
    assert lv["esc_bot"] < lv["esc_top"] < lv["fc_bot"] < lv["fc_top"] < lv["top"]
    assert lv["top"] == pytest.approx(18.3)


@pytest.mark.parametrize(
    "build",
    [
        lambda: FlightStack("speedybee-f405-v4-55a"),
        lambda: MicroCamera("caddx-ratel-2"),
        lambda: VideoTransmitter("tbs-unify-pro32-hv"),
        lambda: LollipopAntenna("foxeer-lollipop-4-plus-mmcx"),
        lambda: Receiver("radiomaster-rp1"),
        lambda: RxAntennaTube("radiomaster-rp1"),
    ]
    + [lambda sku=sku: LipoPack(sku) for sku in sorted(LIPOS)],
)
def test_items_build_clean(build):
    assert _issues(build()) == []


def test_pigtail_lengths_are_parametric():
    short = FlightStack("speedybee-f405-v4-55a", pigtail_run=20.0, pigtail_rise=5.0)
    assert _issues(short) == []
    assert short.interface("xt60") is not None


def test_manifest_and_toolbar():
    m = get_manifest("cadbuildr.electronics.fpv")
    assert "errors" not in m, m.get("errors")
    ids = {i["id"] for i in m["items"]}
    for name in fpv.TOOLBAR["sections"][0]["items"]:
        assert f"electronics.fpv:{name}" in ids
    for item in m["items"]:
        for conf in item.get("configurations", []):
            if item["kind"] != "part":
                continue
            res = evaluate({"item": item["id"], "inputs": conf["values"]})
            assert res["ok"], (item["id"], conf["name"], res)


def test_sources_cover_the_keys():
    assert {"S45", "S96", "S97", "S98", "S102", "S103", "S104", "S105"} <= set(
        fpv.SOURCES
    )
    assert set(STACKS) == {"speedybee-f405-v4-55a"}
