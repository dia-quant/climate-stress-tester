import numpy as np
import pytest

from stresstest.eal import expected_annual_loss

RP = np.array([2, 5, 10, 25, 50, 100, 250, 500, 1000], dtype=float)


def test_constant_loss_integrates_from_two_year_event():
    # Flat loss L for every event rarer than 2 years -> EAL = L * P(event) = L / 2
    assert expected_annual_loss(RP, np.full(9, 100.0)) == pytest.approx(50.0)


def test_single_tail_event():
    losses = np.zeros(9)
    losses[-1] = 1000.0
    # Tail: 1000 * (1/1000) + trapezoid between 500y and 1000y: 0.5 * 1000 * (1/500 - 1/1000)
    assert expected_annual_loss(RP, losses) == pytest.approx(1.0 + 0.5)


def test_protection_removes_frequent_events():
    flat = np.full(9, 100.0)
    assert expected_annual_loss(RP, flat, protection_rp=100) == pytest.approx(1.0)
    # Protection at or below the smallest return period changes nothing
    assert expected_annual_loss(RP, flat, protection_rp=2) == pytest.approx(50.0)


def test_protection_beyond_grid_keeps_only_tail():
    flat = np.full(9, 100.0)
    assert expected_annual_loss(RP, flat, protection_rp=10_000) == pytest.approx(0.01)


def test_protection_interpolates_between_grid_points():
    losses = np.linspace(0, 80, 9)
    lo = expected_annual_loss(RP, losses, protection_rp=50)
    mid = expected_annual_loss(RP, losses, protection_rp=75)
    hi = expected_annual_loss(RP, losses, protection_rp=100)
    assert hi < mid < lo


def test_vectorised_over_leading_axes():
    losses = np.stack([np.full(9, 100.0), np.zeros(9)])
    np.testing.assert_allclose(expected_annual_loss(RP, losses), [50.0, 0.0])


def test_rejects_bad_inputs():
    with pytest.raises(ValueError):
        expected_annual_loss(RP[::-1], np.ones(9))
    with pytest.raises(ValueError):
        expected_annual_loss(RP, np.ones(8))
