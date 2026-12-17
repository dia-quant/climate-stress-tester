import numpy as np

from stresstest import quality, run


def test_check_matrix_covers_every_asset_and_check(cache, portfolio):
    m = quality.check_matrix(run(portfolio, cache, ["ssp585"], (2050,), include_heat=False))
    assert set(m["asset_id"]) == set(portfolio["asset_id"])
    for key in quality.CHECKS:
        assert m[f"{key}_status"].isin(["critical", "warning", "info", "ok"]).all()
        assert m[f"{key}_label"].map(len).gt(0).all()
    # Sorted most severe first
    assert list(m["severity"]) == sorted(m["severity"], reverse=True)


def test_data_gap_and_defence_source(cache, portfolio):
    protected = portfolio.copy()
    protected["flood_protection_rp"] = [100.0, np.nan, np.nan]
    no_snap = run(protected, cache, ["ssp585"], (2050,), include_heat=False, snap_to_land_cells=False)
    assert quality.check_matrix(no_snap).set_index("asset_id").at["C", "coverage_status"] == "warning"
    m = quality.check_matrix(run(protected, cache, ["ssp585"], (2050,), include_heat=False)).set_index("asset_id")
    assert m.at["C", "coverage_status"] == "info" and m.at["C", "coverage_label"].startswith("Snapped")
    assert m.at["A", "coverage_status"] == "ok"
    assert m.at["A", "defences_label"] == "Site Data"
    assert m.at["B", "defences_status"] == "warning"  # synthetic FLOPROS has no value: none assumed


def test_loss_status_matches_thresholds(cache, portfolio):
    result = run(portfolio, cache, ["ssp585"], (2050,), include_heat=False)
    m = quality.check_matrix(result).set_index("asset_id")
    for asset_id, row in m.iterrows():
        pct = row["worst_pct"]
        expected = "critical" if pct >= 10 else "warning" if pct > 5 else "info" if pct > 0 else "ok"
        assert row["loss_status"] == expected
        if row["loss_status"] in ("critical", "warning"):
            assert asset_id in set(result.review["asset_id"])


def test_explain_is_built_from_the_data(cache, portfolio):
    result = run(portfolio, cache, ["ssp585"], (2050,), include_heat=False)
    exp = quality.explain(result, "B", "ssp585", "2050")
    assert exp["headline"].endswith("drives this result.")
    assert any("1-in-100 year flood reaches" in p for p in exp["points"])
    assert any("elevation_m" in a for a in exp["actions"])
    no_snap = run(portfolio, cache, ["ssp585"], (2050,), include_heat=False, snap_to_land_cells=False)
    dry = quality.explain(no_snap, "C", "ssp585", "2050")
    assert dry["points"] == [] and "No flood or wind loss" in dry["headline"]
