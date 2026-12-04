"""Tests for the WattWatch engine (no Home Assistant needed)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import importlib.util
from pathlib import Path
import random

_spec = importlib.util.spec_from_file_location(
    "wattwatch_engine", Path(__file__).parents[1] / "custom_components" / "wattwatch" / "engine.py"
)
engine_mod = importlib.util.module_from_spec(_spec)
import sys
sys.modules["wattwatch_engine"] = engine_mod
_spec.loader.exec_module(engine_mod)

Engine = engine_mod.Engine
group_by_day = engine_mod.group_by_day
backtest = engine_mod.backtest
weighted_median = engine_mod.weighted_median

PROFILE = [0.15, 0.12, 0.12, 0.12, 0.12, 0.13, 0.2, 0.5, 0.6, 0.4, 0.3, 0.3,
           0.5, 0.4, 0.3, 0.3, 0.4, 0.6, 0.9, 1.0, 0.8, 0.6, 0.4, 0.2]


def make_samples(start: date, days: int, seed: int = 1, noise: float = 0.15, overrides=None):
    rnd = random.Random(seed)
    overrides = overrides or {}
    out = []
    for i in range(days):
        d = start + timedelta(days=i)
        for h in range(24):
            kwh = PROFILE[h] * (1 + rnd.uniform(-noise, noise))
            if (d, h) in overrides:
                kwh = overrides[(d, h)](kwh)
            out.append((datetime(d.year, d.month, d.day, h), kwh))
    return out


def test_weighted_median():
    assert weighted_median([1, 2, 3], [1, 1, 1]) == 2
    assert weighted_median([1, 2, 3], [10, 1, 1]) == 1


def test_learning_without_history():
    days = group_by_day(make_samples(date(2026, 1, 1), 3))
    res = Engine().analyse(days, datetime(2026, 1, 3, 15))
    assert res.learning
    assert not res.findings


def test_normal_history_gives_no_findings():
    start = date(2026, 1, 1)
    days = group_by_day(make_samples(start, 90))
    found = backtest(Engine(), days, datetime(2026, 2, 15), datetime(2026, 3, 31, 23))
    assert found == []


def test_daily_anomaly_detected_once():
    start = date(2026, 1, 1)
    bad = date(2026, 3, 10)
    # +2 kWh per hour from 08:00 to 14:00 (a heater left on)
    overrides = {(bad, h): (lambda v: v + 2.0) for h in range(8, 15)}
    days = group_by_day(make_samples(start, 80, overrides=overrides))
    found = backtest(Engine(), days, datetime(2026, 3, 9), datetime(2026, 3, 12, 23))
    daily = [f for f in found if f.detector == "daily"]
    assert len(daily) == 1
    assert daily[0].day == bad
    assert daily[0].deviation_pct > 50


def test_small_bump_ignored_on_low_sensitivity():
    start = date(2026, 1, 1)
    bad = date(2026, 3, 10)
    overrides = {(bad, h): (lambda v: v + 0.15) for h in range(8, 12)}
    days = group_by_day(make_samples(start, 80, overrides=overrides))
    assert backtest(Engine(), days, datetime(2026, 3, 9), datetime(2026, 3, 12, 23)) == []


def test_late_evening_anomaly_reported_next_morning():
    start = date(2026, 1, 1)
    bad = date(2026, 3, 10)
    overrides = {(bad, h): (lambda v: v + 3.0) for h in (22, 23)}
    days = group_by_day(make_samples(start, 80, overrides=overrides))
    found = backtest(Engine(), days, datetime(2026, 3, 10), datetime(2026, 3, 11, 23))
    assert [f.detector for f in found] == ["daily_final"]
    assert found[0].day == bad


def test_base_load_rise_needs_three_nights():
    start = date(2026, 1, 1)
    first = date(2026, 3, 10)
    overrides = {}
    for i in range(5):
        for h in range(0, 24):
            overrides[(first + timedelta(days=i), h)] = lambda v: v + 0.12  # +120 W always on
    days = group_by_day(make_samples(start, 80, overrides=overrides))
    found = backtest(Engine(), days, datetime(2026, 3, 9), datetime(2026, 3, 16, 23))
    base = [f for f in found if f.detector == "base_load"]
    assert len(base) == 1
    assert base[0].nights >= 3
    assert base[0].day == first + timedelta(days=2)


def test_excluded_day_is_not_reported():
    start = date(2026, 1, 1)
    bad = date(2026, 3, 10)
    overrides = {(bad, h): (lambda v: v + 2.0) for h in range(8, 15)}
    days = group_by_day(make_samples(start, 80, overrides=overrides))
    found = backtest(Engine(), days, datetime(2026, 3, 9), datetime(2026, 3, 12, 23), excluded={bad})
    assert found == []


def test_partial_current_hour_is_ignored():
    start = date(2026, 1, 1)
    bad = date(2026, 3, 10)
    overrides = {(bad, 15): (lambda v: v + 50)}
    days = group_by_day(make_samples(start, 80, overrides=overrides))
    # At 15:30 the 15:00 hour is still running: it must not be used.
    res = Engine().analyse(days, datetime(2026, 3, 10, 15, 30))
    assert res.hour == 14
    assert not res.findings


group_temps = engine_mod.group_temps
fit_expected = engine_mod.fit_expected


def _heating_series(start: date, days: int, cold_day: date, seed: int = 5):
    """Heating ~0.25 kWh per hour per °C below 18 °C; one very cold day."""
    rnd = random.Random(seed)
    energy, temps = [], []
    for i in range(days):
        d = start + timedelta(days=i)
        base_t = 15 + 1.5 * math.sin(i / 6) + rnd.uniform(-0.5, 0.5)
        if d == cold_day:
            base_t = 4.0
        for h in range(24):
            t = base_t + 3 * math.sin((h - 9) / 24 * 2 * math.pi)
            heat = max(0.0, 18 - t) * 0.06
            kwh = PROFILE[h] * (1 + rnd.uniform(-0.1, 0.1)) + heat
            when = datetime(d.year, d.month, d.day, h)
            energy.append((when, kwh))
            temps.append((when, t))
    return group_by_day(energy), group_temps(temps)


import math  # noqa: E402


def test_fit_expected_uses_temperature_when_it_explains():
    xs = [float(x) for x in range(20)]
    ys = [100 - 3 * x for x in xs]
    m = fit_expected(ys, [1.0] * 20, xs, 5.0)
    assert m.uses_temp and abs(m.expected - 85) < 0.5 and m.slope < 0


def test_fit_expected_ignores_unrelated_temperature():
    rnd = random.Random(2)
    xs = [rnd.uniform(5, 20) for _ in range(30)]
    ys = [10 + rnd.uniform(-1, 1) for _ in range(30)]
    m = fit_expected(ys, [1.0] * 30, xs, 12.0)
    assert not m.uses_temp


def test_cold_day_is_explained_by_temperature():
    start = date(2026, 1, 1)
    cold = date(2026, 3, 10)
    days, temps = _heating_series(start, 80, cold)
    without = backtest(Engine(), days, datetime(2026, 3, 10), datetime(2026, 3, 11, 23))
    with_t = backtest(Engine(), days, datetime(2026, 3, 10), datetime(2026, 3, 11, 23), temps=temps)
    assert without, "a very cold day looks abnormal without temperature"
    assert with_t == []


def test_anomaly_still_found_with_temperature():
    start = date(2026, 1, 1)
    bad = date(2026, 3, 10)
    days, temps = _heating_series(start, 80, date(2027, 1, 1))
    for h in range(8, 15):
        days[bad][h] += 2.0
    found = backtest(Engine(), days, datetime(2026, 3, 10), datetime(2026, 3, 11, 23), temps=temps)
    assert [f.day for f in found if f.detector == "daily"] == [bad]
