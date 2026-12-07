"""Slow wear (drift) detection."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import importlib.util
from pathlib import Path
import random
import sys
import types

_PKG = Path(__file__).parents[1] / "custom_components" / "wattwatch"
pkg = types.ModuleType("wwdrift")
pkg.__path__ = [str(_PKG)]
sys.modules.setdefault("wwdrift", pkg)
for _name in ("engine", "drift"):
    _spec = importlib.util.spec_from_file_location(f"wwdrift.{_name}", _PKG / f"{_name}.py")
    _mod = importlib.util.module_from_spec(_spec)
    sys.modules[f"wwdrift.{_name}"] = _mod
    _spec.loader.exec_module(_mod)
eng = sys.modules["wwdrift.engine"]
dr = sys.modules["wwdrift.drift"]

TODAY = date(2026, 12, 7)


def series(days: int, value, temp=None, noise=0.04, seed=1):
    rnd = random.Random(seed)
    out = {}
    for i in range(days, 0, -1):
        d = TODAY - timedelta(days=i)
        v = value(d) if callable(value) else value
        t = temp(d) if callable(temp) else temp
        out[d] = (v * (1 + rnd.uniform(-noise, noise)), t)
    return out


def test_learning_without_enough_history():
    res = dr.evaluate(series(40, 3.0), dr.INDICATOR_REHEATS, TODAY)
    assert res.status == "learning" and not res.triggered


def test_stable_appliance_is_ok():
    res = dr.evaluate(series(400, 3.0), dr.INDICATOR_REHEATS, TODAY)
    assert res.status == "ok" and res.uses_year
    assert abs(res.deviation_pct) < 8


def test_gradual_wear_is_found():
    # 3 reheats a day a year ago, then +8% a month over the last 5 months
    start = TODAY - timedelta(days=150)

    def value(d):
        months = max(0.0, (d - start).days / 30)
        return 3.0 * (1.08**months)

    res = dr.evaluate(series(400, value), dr.INDICATOR_REHEATS, TODAY)
    assert res.uses_year
    assert res.status == "drift" and res.triggered
    assert res.deviation_pct > 25


def test_warns_again_only_when_worse():
    start = TODAY - timedelta(days=150)
    hist = series(400, lambda d: 3.0 * (1.08 ** max(0.0, (d - start).days / 30)))
    first = dr.evaluate(hist, dr.INDICATOR_REHEATS, TODAY)
    again = dr.evaluate(hist, dr.INDICATOR_REHEATS, TODAY, alerted=first.current)
    assert again.status == "drift" and not again.triggered
    later = dr.evaluate(hist, dr.INDICATOR_REHEATS, TODAY, alerted=first.current / 1.2)
    assert later.triggered


def test_its_normal_accepts_the_new_level():
    start = TODAY - timedelta(days=150)
    hist = series(400, lambda d: 3.0 * (1.08 ** max(0.0, (d - start).days / 30)))
    first = dr.evaluate(hist, dr.INDICATOR_REHEATS, TODAY)
    res = dr.evaluate(hist, dr.INDICATOR_REHEATS, TODAY, accepted=first.current)
    assert res.status == "ok"


def test_winter_explained_by_the_temperature_next_to_the_appliance():
    # colder room in winter: more reheats, the same every year; nothing is wearing
    def temp(d):
        return 18 + 6 * __import__("math").cos((d.timetuple().tm_yday - 200) / 365 * 6.283)

    def value(d):
        return 3.0 + 0.15 * (22 - temp(d))

    hist = series(400, value, temp)
    # compare to the autumn only (no previous year): the correction must hold it
    recent = {d: v for d, v in hist.items() if d >= TODAY - timedelta(days=200)}
    res = dr.evaluate(recent, dr.INDICATOR_REHEATS, TODAY, location=dr.LOCATION_APPLIANCE)
    assert res.temp_r2 and res.temp_r2 > 0.5
    assert res.status == "ok"
    uncorrected = {d: (v, None) for d, (v, _) in recent.items()}
    assert dr.evaluate(uncorrected, dr.INDICATOR_REHEATS, TODAY).deviation_pct > res.deviation_pct


def test_outdoor_correction_is_limited():
    # a big rise that the outdoor temperature cannot explain away
    def temp(d):
        return 20 - (d - (TODAY - timedelta(days=200))).days * 0.05

    start = TODAY - timedelta(days=60)
    hist = series(200, lambda d: 3.0 * (1.6 if d >= start else 1.0), temp)
    res = dr.evaluate(hist, dr.INDICATOR_REHEATS, TODAY, location=dr.LOCATION_OUTDOOR)
    assert res.status == "drift"


def test_no_previous_year_is_stricter():
    start = TODAY - timedelta(days=40)
    hist = series(200, lambda d: 3.0 * (1.3 if d >= start else 1.0))  # +30%
    res = dr.evaluate(hist, dr.INDICATOR_REHEATS, TODAY, sensitivity="low")
    assert not res.uses_year and res.threshold_pct == 35
    assert res.status == "ok"
    res_high = dr.evaluate(hist, dr.INDICATOR_REHEATS, TODAY, sensitivity="high")
    assert res_high.status == "drift"


def test_one_bad_week_is_not_enough():
    week = TODAY - timedelta(days=7)
    hist = series(400, lambda d: 3.0 * (1.6 if d >= week else 1.0))
    res = dr.evaluate(hist, dr.INDICATOR_REHEATS, TODAY)
    assert res.status == "ok"


def test_night_power_indicator():
    days = {date(2026, 12, 1): [0.02] * 24, date(2026, 12, 2): [0.02, None] + [0.03] * 22}
    out = dr.night_power(days)
    assert out == {date(2026, 12, 1): 20.0}


def test_maintenance_reheats_from_cycles():
    Cycle = eng.Cycle
    cycles = []
    t = datetime(2026, 12, 1, 0, 0)
    for i in range(12):
        # a short reheat every 8 h, and one long cycle (a shower) on the 2nd day
        cycles.append(Cycle(start=t, end=t + timedelta(minutes=15), energy_kwh=0.28, peak_w=1500))
        if i == 4:
            s = t + timedelta(hours=2)
            cycles.append(Cycle(start=s, end=s + timedelta(minutes=60), energy_kwh=1.4, peak_w=1500))
        t += timedelta(hours=8)
    out = dr.maintenance_reheats(cycles)
    assert out and all(abs(v - 24 / 7.75) < 0.01 for v in out.values())


def test_monthly_series_with_previous_year():
    hist = series(400, 3.0)
    months = dr.monthly(hist, TODAY)
    assert len(months) == 12 and months[-1]["month"] == "2026-12"
    assert months[-1]["previous_year"] is not None  # December 2025 is in the 400 days
