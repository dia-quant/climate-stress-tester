import numpy as np
import pandas as pd

from stresstest.engine import MEMBER_KEYS
from stresstest.protection import effective_protection

RP = (2.0, 5.0, 10.0, 25.0, 50.0, 100.0, 250.0, 500.0, 1000.0)
BASE_CURVE = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.4, 1.6]


def _depths(rows):
    return pd.DataFrame([[*k, *v] for k, v in rows], columns=[*MEMBER_KEYS, *RP])


def _prot(rp, hazard="coastal_flood"):
    return pd.DataFrame({"asset_id": ["A"], "hazard": [hazard], "protection_rp": [rp]})


def test_coastal_defence_height_is_read_from_baseline():
    # Baseline 100-year depth is 1.0 m. In the future that depth is reached at the 25-year event.
    future = [0.4, 0.6, 0.8, 1.0, 1.2, 1.4, 1.6, 1.8, 2.0]
    depths = _depths(
        [
            (("A", "coastal_flood", "baseline", "baseline", "hist"), BASE_CURVE),
            (("A", "coastal_flood", "ssp585", "2030", "p50"), BASE_CURVE),
            (("A", "coastal_flood", "ssp585", "2080", "p50"), future),
        ]
    )
    out = effective_protection(depths, _prot(100.0), RP)
    np.testing.assert_allclose(out, [100.0, 100.0, 25.0])
    np.testing.assert_allclose(effective_protection(depths, _prot(100.0), RP, dynamic=False), 100.0)


def test_overtopped_and_never_overtopped():
    depths = _depths(
        [
            (("A", "coastal_flood", "baseline", "baseline", "hist"), BASE_CURVE),
            (("A", "coastal_flood", "ssp585", "2030", "p50"), [5.0] * 9),  # overtopped by everything
            (("A", "coastal_flood", "ssp585", "2050", "p50"), [0.1] * 9),  # never reaches 1.0 m
        ]
    )
    np.testing.assert_allclose(effective_protection(depths, _prot(100.0), RP), [100.0, 2.0, 1000.0])


def test_riverine_is_anchored_to_same_model_2030():
    # The GCM is biased high versus the observed baseline. Its 2030 run is the anchor,
    # so 2030 keeps the design standard and 2080 is judged against 2030 only.
    biased_2030 = [0.5, 0.7, 0.9, 1.1, 1.3, 1.5, 1.7, 1.9, 2.1]  # 100-year depth 1.5 m
    wetter_2080 = [0.9, 1.1, 1.3, 1.5, 1.7, 1.9, 2.1, 2.3, 2.5]  # 1.5 m reached at 25 years
    depths = _depths(
        [
            (("A", "riverine_flood", "baseline", "baseline", "WATCH"), BASE_CURVE),
            (("A", "riverine_flood", "ssp585", "2030", "GCM-1"), biased_2030),
            (("A", "riverine_flood", "ssp585", "2080", "GCM-1"), wetter_2080),
        ]
    )
    np.testing.assert_allclose(effective_protection(depths, _prot(100.0, "riverine_flood"), RP), [100.0, 100.0, 25.0])


def test_standard_kept_when_height_unknown():
    depths = _depths(
        [
            (("A", "coastal_flood", "baseline", "baseline", "hist"), [0.0] * 9),  # dry baseline
            (("A", "coastal_flood", "ssp585", "2080", "p50"), [1.0] * 9),
        ]
    )
    np.testing.assert_allclose(effective_protection(depths, _prot(100.0), RP), [100.0, 100.0])
    np.testing.assert_allclose(effective_protection(depths, _prot(5000.0), RP), [5000.0, 5000.0])
    assert np.isnan(effective_protection(depths, _prot(np.nan), RP)).all()
