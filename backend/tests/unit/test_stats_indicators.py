"""Indicator math of the management statistics (documentation/statistiky_vedeni.md, chapter 5)."""

import math

import pytest

from app.services.stats.indicators import (
    fit_logistic,
    fmt_ci,
    fmt_num,
    fmt_pct,
    signal,
    standardized_rate,
)


def test_standardized_rate_matches_kzp_formula():
    y = [1, 0, 0, 0]
    p = [0.2, 0.1, 0.1, 0.2]
    alpha = 0.06
    r = standardized_rate(y, p, alpha)
    o, e = 0.25, 0.15
    assert r.crude == pytest.approx(o)
    assert r.expected == pytest.approx(e)
    assert r.value == pytest.approx(o / e * alpha)
    var = (alpha / e) ** 2 * (1 / 4) ** 2 * (0.2 * 0.8 + 0.1 * 0.9 + 0.1 * 0.9 + 0.2 * 0.8)
    assert r.ci_low == pytest.approx(r.value - 1.96 * math.sqrt(var))
    assert r.ci_high == pytest.approx(r.value + 1.96 * math.sqrt(var))


def test_standardized_rate_empty_group():
    r = standardized_rate([], [], 0.05)
    assert r.n == 0 and r.value is None and r.ci_low is None


def test_whole_population_standardizes_to_alpha_with_internal_model():
    ages = [50, 60, 70, 80, 55, 65, 75, 85, 52, 77]
    males = [True, False] * 5
    y = [0, 0, 1, 1, 0, 0, 0, 1, 0, 0]
    m = fit_logistic(ages, males, y, l2=0.0)
    assert m.fitted
    p = [m.predict(a, s) for a, s in zip(ages, males)]
    alpha = sum(y) / len(y)
    # without penalty the MLE reproduces the observed total -> R(total) == alpha
    assert sum(p) == pytest.approx(sum(y), rel=1e-6)
    assert standardized_rate(y, p, alpha).value == pytest.approx(alpha, rel=1e-6)
    # older patients have higher predicted risk
    assert m.predict(85, True) > m.predict(50, True)


def test_logistic_without_events_is_constant():
    m = fit_logistic([50, 60], [True, False], [0, 0])
    assert not m.fitted
    assert m.predict(90, True) == pytest.approx(m.predict(40, False))


def test_signal_traffic_light():
    assert signal(0.07, 0.09, 0.0664) == "red"
    assert signal(0.01, 0.05, 0.0664) == "green"
    assert signal(0.05, 0.08, 0.0664) == "orange"
    assert signal(None, None, 0.0664) is None


def test_czech_formatting_like_portal():
    assert fmt_pct(0.0625) == "6,25 %"
    assert fmt_pct(0.0626, 120) == "6,26 % (120)"
    assert fmt_num(64.3249) == "64,32"
    assert fmt_ci(0.051, 0.0741) == "5,10 %; 7,41 %"
    assert fmt_ci(-0.01, 0.02) == "0,00 %; 2,00 %"  # lower bound clipped at zero
    assert fmt_pct(None) == "-"
