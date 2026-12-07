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
    daily = [f for f in found if f.detector in ("daily", "hour")]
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
    assert [f.day for f in found if f.detector in ("daily", "hour")] == [bad]


def test_hour_peak_at_night_detected():
    start = date(2026, 1, 1)
    bad = date(2026, 3, 10)
    overrides = {(bad, 3): (lambda v: v + 2.0), (bad, 4): (lambda v: v + 2.0)}
    days = group_by_day(make_samples(start, 80, overrides=overrides))
    found = backtest(Engine(), days, datetime(2026, 3, 10), datetime(2026, 3, 10, 23))
    assert [(f.detector, f.hour) for f in found] == [("hour", 4)]


def test_single_hour_spike_is_ignored():
    start = date(2026, 1, 1)
    bad = date(2026, 3, 10)
    overrides = {(bad, 3): (lambda v: v + 2.0)}
    days = group_by_day(make_samples(start, 80, overrides=overrides))
    found = backtest(Engine(), days, datetime(2026, 3, 10), datetime(2026, 3, 10, 23))
    assert [f for f in found if f.detector == "hour"] == []


def _fridge(start: date, days: int, stop_at: datetime | None = None, seed: int = 9):
    rnd = random.Random(seed)
    out = []
    for i in range(days):
        d = start + timedelta(days=i)
        for h in range(24):
            when = datetime(d.year, d.month, d.day, h)
            kwh = 0.035 * (1 + rnd.uniform(-0.3, 0.3))
            if stop_at and when >= stop_at:
                kwh = 0.0
            out.append((when, kwh))
    return group_by_day(out)


def test_freezer_stopped_is_critical_and_fast():
    stop = datetime(2026, 3, 10, 13)
    days = _fridge(date(2026, 1, 1), 80, stop)
    eng = Engine(kind="always_on")
    assert eng.analyse(days, datetime(2026, 3, 10, 14, 12)).findings == []  # 1 hour: wait
    res = eng.analyse(days, datetime(2026, 3, 10, 15, 12))  # 2 hours at zero
    assert [(f.detector, f.critical, f.hours) for f in res.findings] == [("stopped", True, 2)]


def test_freezer_running_normally_gives_nothing():
    days = _fridge(date(2026, 1, 1), 80)
    found = backtest(Engine(kind="always_on"), days, datetime(2026, 3, 1), datetime(2026, 3, 20))
    assert found == []


def test_stopped_detector_not_used_for_total():
    stop = datetime(2026, 3, 10, 13)
    days = _fridge(date(2026, 1, 1), 80, stop)
    res = Engine(kind="total").analyse(days, datetime(2026, 3, 10, 16, 12))
    assert all(f.detector != "stopped" for f in res.findings)


find_cycles = engine_mod.find_cycles
learn_cycles = engine_mod.learn_cycles
check_cycles = engine_mod.check_cycles
power_threshold = engine_mod.power_threshold


def _water_heater(days: int, long_at: datetime | None = None, stuck_from: datetime | None = None, until=None):
    """Heats twice a day ~45 min at 1500 W; 5-minute samples."""
    rnd = random.Random(4)
    start = datetime(2026, 1, 1)
    out = []
    t = start
    end = until or start + timedelta(days=days)
    while t < end:
        minute_of_day = t.hour * 60 + t.minute
        on = False
        for begin in (6 * 60, 19 * 60):
            length = 45 + (t.day % 3) * 5
            if long_at and t.date() == long_at.date() and begin == long_at.hour * 60:
                length = 150
            if begin <= minute_of_day < begin + length:
                on = True
        if stuck_from and t >= stuck_from:
            on = True
        out.append((t, 1500 * (1 + rnd.uniform(-0.02, 0.02)) if on else 1.0))
        t += timedelta(minutes=5)
    return out


def test_cycles_found_and_learned():
    samples = _water_heater(20)
    thr = power_threshold(samples)
    cycles = find_cycles(samples, thr)
    assert 38 <= len(cycles) <= 41
    profile = learn_cycles(cycles, thr, samples[-1][0])
    assert 44 <= profile.typical_minutes <= 56
    assert profile.confidence == 1.0


def test_long_cycle_detected():
    samples = _water_heater(20, long_at=datetime(2026, 1, 19, 19))
    thr = power_threshold(samples)
    cycles = find_cycles(samples, thr)
    profile = learn_cycles([c for c in cycles if c.start.date() < datetime(2026, 1, 19).date()], thr, samples[-1][0])
    found = check_cycles(cycles, profile, datetime(2026, 1, 19, 23), engine_mod.SENSITIVITIES["low"])
    assert [f.detector for f in found] == ["cycle_long"]


def test_running_too_long_detected_while_running():
    stuck = datetime(2026, 1, 20, 6)
    samples = _water_heater(25, stuck_from=stuck, until=datetime(2026, 1, 20, 9))
    thr = power_threshold(samples)
    cycles = find_cycles(samples, thr)
    assert cycles[-1].ongoing
    profile = learn_cycles(cycles, thr, samples[-1][0])
    found = check_cycles(cycles, profile, datetime(2026, 1, 20, 9), engine_mod.SENSITIVITIES["low"])
    assert [f.detector for f in found] == ["running_long"]
    early = check_cycles(cycles, profile, datetime(2026, 1, 20, 6, 50), engine_mod.SENSITIVITIES["low"])
    assert early == []


def test_new_routine_is_not_reported_every_day():
    start = date(2026, 1, 1)
    first = date(2026, 3, 10)
    overrides = {}
    for i in range(7):
        for h in (8, 9):
            overrides[(first + timedelta(days=i), h)] = lambda v: v + 1.5
    days = group_by_day(make_samples(start, 80, overrides=overrides))
    found = backtest(Engine(), days, datetime(2026, 3, 10), datetime(2026, 3, 16, 23))
    hour_days = sorted(f.day for f in found if f.detector == "hour")
    assert len(hour_days) <= 2 and hour_days[0] == first


def test_device_normally_off_starting_to_be_used_is_not_an_anomaly():
    start = date(2026, 1, 1)
    out = []
    for i in range(80):
        d = start + timedelta(days=i)
        for h in range(24):
            kwh = 0.0003
            if d >= date(2026, 3, 18) and 7 <= h <= 10:
                kwh = 1.5  # heater season starts
            out.append((datetime(d.year, d.month, d.day, h), kwh))
    days = group_by_day(out)
    found = backtest(Engine(kind="always_on"), days, datetime(2026, 3, 18), datetime(2026, 3, 19, 23))
    assert [f for f in found if f.detector in ("daily", "daily_final", "hour")] == []


def test_machine_quiet_phases_stay_in_one_cycle():
    t = datetime(2026, 1, 1, 10)
    samples = []
    pattern = [2000] * 4 + [60] * 6 + [0.5] * 2 + [80] * 8 + [2000] * 3 + [40] * 4  # heat, wash, pause, rinse, heat, spin
    for _ in range(3):
        for _ in range(12):
            samples.append((t, 0.5))
            t += timedelta(minutes=5)
        for w in pattern:
            samples.append((t, float(w)))
            t += timedelta(minutes=5)
    thr = power_threshold(samples)
    cycles = find_cycles(samples, thr, merge_gap_minutes=15)
    assert len(cycles) == 3
    assert 130 <= cycles[0].minutes <= 140


Feedback = engine_mod.Feedback


def test_feedback_tolerance_hides_borderline_anomaly():
    start = date(2026, 1, 1)
    bad = date(2026, 3, 10)
    overrides = {(bad, h): (lambda v: v + 0.5) for h in range(8, 15)}
    days = group_by_day(make_samples(start, 80, overrides=overrides))
    plain = backtest(Engine(), days, datetime(2026, 3, 10), datetime(2026, 3, 11, 23))
    taught = backtest(
        Engine(feedback=Feedback(tolerance={"daily": 3.0, "hour": 3.0})),
        days,
        datetime(2026, 3, 10),
        datetime(2026, 3, 11, 23),
    )
    assert plain and not taught


def test_feedback_base_from_accepts_new_level():
    start = date(2026, 1, 1)
    first = date(2026, 3, 1)
    overrides = {}
    for i in range(30):
        for h in range(24):
            overrides[(first + timedelta(days=i), h)] = lambda v: v + 0.12
    days = group_by_day(make_samples(start, 80, overrides=overrides))
    eng = Engine(feedback=Feedback(base_from=first))
    res = eng.analyse(days, datetime(2026, 3, 25, 7))
    assert all(f.detector != "base_load" for f in res.findings)
    assert res.base_load_normal_w > 200


def _occupied_series(days_n: int, extra=None, seed: int = 7):
    """Two people. On 'home' days they stay in (+0.35 kWh/h 9h-18h); on 'away' days nobody is home 9h-18h."""
    rnd = random.Random(seed)
    start = date(2026, 1, 1)
    energy, occ = [], []
    for i in range(days_n):
        d = start + timedelta(days=i)
        home_day = (i % 5) in (0, 1)  # 2 days in 5
        for h in range(24):
            when = datetime(d.year, d.month, d.day, h)
            at_work = 9 <= h < 18 and not home_day
            people = 0.0 if at_work else 2.0
            kwh = PROFILE[h] * (1 + rnd.uniform(-0.1, 0.1))
            if at_work:
                kwh = 0.15 * (1 + rnd.uniform(-0.1, 0.1))
            elif 9 <= h < 18:
                kwh += 0.35
            if extra:
                kwh = extra(when, kwh)
            energy.append((when, kwh))
            occ.append((when, people))
    return group_by_day(energy), group_temps(occ)


def test_day_at_home_compared_with_days_at_home():
    days, occ = _occupied_series(80)
    eng = Engine()
    found = backtest(eng, days, datetime(2026, 2, 20), datetime(2026, 3, 20, 23), occupancy=occ)
    assert found == []
    res = eng.analyse(days, datetime(2026, 3, 16, 16, 12), occupancy=occ)  # i=74 -> home day
    assert res.uses_occupancy


def test_something_left_on_while_away():
    bad = datetime(2026, 3, 19)  # i=77 -> away day
    days, occ = _occupied_series(
        80, extra=lambda when, kwh: kwh + 1.2 if when.date() == bad.date() and 10 <= when.hour < 14 else kwh
    )
    found = backtest(Engine(), days, datetime(2026, 3, 19), datetime(2026, 3, 19, 23), occupancy=occ)
    away = [f for f in found if f.detector == "away"]
    assert len(away) == 1 and away[0].hour in (10, 11)


Overrides = engine_mod.Overrides


def test_manual_limits_are_used_and_reported():
    start = date(2026, 1, 1)
    bad = date(2026, 3, 10)
    overrides = {(bad, h): (lambda v: v + 0.5) for h in range(8, 15)}
    days = group_by_day(make_samples(start, 80, overrides=overrides))
    strict = Engine(overrides=Overrides(daily_extra_kwh=10.0, home_extra_w=5000))
    assert backtest(strict, days, datetime(2026, 3, 10), datetime(2026, 3, 11, 23)) == []
    res = strict.analyse(days, datetime(2026, 3, 10, 12, 12))
    assert res.limits["daily_extra_kwh"] == 10.0
    assert res.limits["home_extra_w"] == 5000


def test_chart_data_shapes():
    days = group_by_day(make_samples(date(2026, 1, 1), 80))
    data = Engine().chart_data(days, datetime(2026, 3, 10, 15, 12))
    assert len(data["today"]) == 24
    assert data["last_hour"] == 14
    assert data["today"][14]["actual"] is not None and data["today"][15]["actual"] is None
    assert all(h["expected"] is not None for h in data["today"])
    assert len(data["days"]) == 14 and all(d["expected"] for d in data["days"])
    assert len(data["nights"]) == 15 and data["nights"][-1]["day"] == "2026-03-10"
    exp = sum(h["expected"] for h in data["today"])
    assert abs(exp - sum(PROFILE)) / sum(PROFILE) < 0.1


# ----------------------------------------------------------------- holidays (0.6)


def test_holiday_hides_more_than_normal():
    start = date(2026, 1, 1)
    bad = date(2026, 3, 10)
    overrides = {(bad, h): (lambda v: v + 2.0) for h in range(8, 15)}
    days = group_by_day(make_samples(start, 80, overrides=overrides))
    found = backtest(Engine(), days, datetime(2026, 3, 9), datetime(2026, 3, 12, 23), holidays={bad})
    assert found == []


def test_holiday_days_are_not_learned_from():
    start = date(2026, 1, 1)
    holidays = {date(2026, 3, 1) + timedelta(days=i) for i in range(10)}
    # an empty home for 10 days: almost nothing used
    overrides = {(d, h): (lambda v: 0.05) for d in holidays for h in range(24)}
    days = group_by_day(make_samples(start, 80, overrides=overrides))
    eng = Engine()
    with_holidays = eng.analyse(days, datetime(2026, 3, 12, 20, 12), holidays=holidays)
    without = eng.analyse(days, datetime(2026, 3, 12, 20, 12))
    assert with_holidays.expected_today > without.expected_today
    assert with_holidays.expected_today > 0.9 * sum(PROFILE)


def test_holiday_keeps_the_home_empty_alert():
    bad = datetime(2026, 3, 19)  # i=77 -> away day
    days, occ = _occupied_series(
        80, extra=lambda when, kwh: kwh + 1.2 if when.date() == bad.date() and 10 <= when.hour < 14 else kwh
    )
    found = backtest(
        Engine(), days, datetime(2026, 3, 19), datetime(2026, 3, 19, 23), occupancy=occ, holidays={bad.date()}
    )
    assert [f.detector for f in found] == ["away"]


def test_holiday_keeps_the_stopped_alert():
    stop = datetime(2026, 3, 10, 13)
    days = _fridge(date(2026, 1, 1), 80, stop)
    res = Engine(kind="always_on").analyse(days, datetime(2026, 3, 10, 15, 12), holidays={date(2026, 3, 10)})
    assert [f.detector for f in res.findings] == ["stopped"]


def test_appliance_allowed_to_run_alone_does_not_count_when_away():
    bad = datetime(2026, 3, 19)  # i=77 -> away day
    machine = lambda when: 1.2 if when.date() == bad.date() and 10 <= when.hour < 12 else 0.0  # noqa: E731
    days, occ = _occupied_series(80, extra=lambda when, kwh: kwh + machine(when))
    found = backtest(Engine(), days, datetime(2026, 3, 19), datetime(2026, 3, 19, 23), occupancy=occ)
    assert "away" in [f.detector for f in found]  # the dishwasher looks like something left on

    start = date(2026, 1, 1)
    ignored = group_by_day(
        [
            (datetime(d.year, d.month, d.day, h), machine(datetime(d.year, d.month, d.day, h)))
            for d in (start + timedelta(days=i) for i in range(80))
            for h in range(24)
        ]
    )
    found = backtest(
        Engine(), days, datetime(2026, 3, 19), datetime(2026, 3, 19, 23), occupancy=occ, ignored=ignored
    )
    assert "away" not in [f.detector for f in found]


def test_message_without_percentage_when_normal_is_nothing():
    import importlib.util as iu
    from pathlib import Path as P
    import types

    pkg = types.ModuleType("wwpkg")
    pkg.__path__ = [str(P(__file__).parents[1] / "custom_components" / "wattwatch")]
    sys.modules["wwpkg"] = pkg
    sys.modules["wwpkg.engine"] = engine_mod
    spec = iu.spec_from_file_location("wwpkg.messages", P(pkg.__path__[0]) / "messages.py")
    msgs = iu.module_from_spec(spec)
    spec.loader.exec_module(msgs)
    Finding = engine_mod.Finding
    odd = Finding(key="k", detector="daily_final", day=date(2026, 12, 3), value=5.47, expected=0.01,
                  unit="kWh", deviation_pct=75878.0)
    text = msgs.format_message("Aquecedor", odd, "pt")
    assert "%" not in text and "quase não gasta nada" in text and "5,5 kWh" in text
    assert "%" not in msgs.format_message("Heater", odd, "en")
    usual = Finding(key="k", detector="daily_final", day=date(2026, 12, 3), value=30.0, expected=20.0,
                    unit="kWh", deviation_pct=50.0)
    assert "(+50%)" in msgs.format_message("Casa", usual, "pt")
