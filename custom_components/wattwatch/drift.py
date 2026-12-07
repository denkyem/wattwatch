"""Slow wear: an appliance with a thermostat that needs more and more energy.

A water heater, fridge or freezer that slowly loses insulation, a door seal or
a thermostat works a little more each month. No single day looks odd, and the
regular "normal" (the last few weeks) follows the drift, so it is never
reported. Here a daily indicator is kept for months and compared with the same
month of the year before and with the months before the rise, corrected for
temperature.

Indicators (higher is worse):
- always on (fridge, freezer): mean power at night, 01:00-06:00, when nobody
  opens the door (W);
- cycles (water heater): maintenance reheats per day, from the time between
  two short reheats with no use in between (the water cooling down on its own).

Pure functions only; the coordinator fetches the data and keeps the history.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from statistics import median
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .engine import Cycle, Days, Temps

DETECTOR_DRIFT = "drift"
INDICATOR_NIGHT_W = "night_w"
INDICATOR_REHEATS = "reheats"

LOCATION_OUTDOOR = "outdoor"
LOCATION_APPLIANCE = "appliance"

THRESHOLDS = {"low": 0.25, "normal": 0.20, "high": 0.15}
NO_YEAR_EXTRA = 0.10  # stricter while there is no previous year to compare with
MIN_DAYS_NO_YEAR = 60
REALERT_STEP = 0.15  # warn again only after this much more
WINDOW_DAYS = 21  # the current level: median of the last 3 weeks...
LAST_WEEK_DAYS = 7  # ...and the last week must agree
MIN_WINDOW_VALUES = 10  # a water heater has no reheat pair on days of heavy use
MIN_WEEK_VALUES = 3
RECENT_BASE_DAYS = 90  # the months before the window
YEAR_HALF_WINDOW = 15  # same time last year: +/- 15 days
YEAR_WEIGHT = 0.7
OUTDOOR_MAX_CORRECTION = 0.15
NIGHT_HOURS = range(1, 6)  # 01:00-06:00
KEEP_DAYS = 800


@dataclass
class DriftResult:
    indicator: str
    status: str  # learning | ok | drift
    current: float | None = None
    last_week: float | None = None
    reference: float | None = None
    previous_year: float | None = None
    recent_base: float | None = None
    deviation_pct: float | None = None
    threshold_pct: float | None = None
    uses_year: bool = False
    days: int = 0
    temp_slope: float | None = None  # indicator units per °C
    temp_r2: float | None = None
    triggered: bool = False
    months: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "indicator": self.indicator,
            "status": self.status,
            "current": _r(self.current),
            "last_week": _r(self.last_week),
            "reference": _r(self.reference),
            "previous_year": _r(self.previous_year),
            "recent_base": _r(self.recent_base),
            "deviation_pct": None if self.deviation_pct is None else round(self.deviation_pct, 1),
            "threshold_pct": None if self.threshold_pct is None else round(self.threshold_pct, 1),
            "uses_year": self.uses_year,
            "days": self.days,
            "temp_slope": None if self.temp_slope is None else round(self.temp_slope, 4),
            "temp_r2": None if self.temp_r2 is None else round(self.temp_r2, 2),
            "months": self.months,
        }


def _r(v: float | None) -> float | None:
    return None if v is None else round(v, 2)


# ------------------------------------------------------------- indicators


def night_power(days: Days) -> dict[date, float]:
    """Mean power (W) between 01:00 and 06:00, for days with all those hours."""
    out: dict[date, float] = {}
    for day, hours in days.items():
        vals = [hours[h] for h in NIGHT_HOURS]
        if any(v is None for v in vals):
            continue
        out[day] = sum(vals) / len(vals) * 1000.0
    return out


def maintenance_reheats(cycles: list[Cycle]) -> dict[date, float]:
    """Maintenance reheats per day, from the gap between two short reheats in a row.

    A short reheat is a cycle that uses little energy (at most 1.5x the lower
    quartile): the heater topping up heat lost while nobody used water. When two
    come in a row, the time between them is how long the water takes to cool
    down; 24 h divided by it is the number of reheats a day would need with no
    use at all.
    """
    done = [c for c in cycles if not c.ongoing and c.minutes >= 5]
    if len(done) < 6:
        return {}
    energies = sorted(c.energy_kwh for c in done)
    small_max = 1.5 * energies[len(energies) // 4]
    gaps: dict[date, list[float]] = {}
    for a, b in zip(done, done[1:]):
        if a.energy_kwh > small_max or b.energy_kwh > small_max:
            continue
        hours = (b.start - a.end).total_seconds() / 3600
        if 0.5 <= hours <= 36:
            gaps.setdefault(b.start.date(), []).append(hours)
    return {d: round(24 / median(v), 3) for d, v in gaps.items()}


def daily_temperature(temps: Temps | None, location: str) -> dict[date, float]:
    """Mean temperature per day; outdoors, the day and the one before (the house lags)."""
    if not temps:
        return {}
    means: dict[date, float] = {}
    for day, hours in temps.items():
        vals = [v for v in hours if v is not None]
        if len(vals) >= 12:
            means[day] = sum(vals) / len(vals)
    if location != LOCATION_OUTDOOR:
        return means
    out: dict[date, float] = {}
    for day, value in means.items():
        prev = means.get(day - timedelta(days=1))
        out[day] = value if prev is None else (value + prev) / 2
    return out


# ------------------------------------------------------------- temperature


def temperature_effect(points: list[tuple[float, float]]) -> tuple[float, float]:
    """Robust slope (indicator per °C) and how much of the variation it explains.

    Theil-Sen slope; r² from the residuals. With a sensor next to the appliance
    the relation is strong and r² high; with the outdoor temperature it is weak
    and r² low, so its correction counts less. Too little data or too narrow a
    temperature range: no effect.
    """
    if len(points) < 20:
        return 0.0, 0.0
    temps = [t for t, _ in points]
    if max(temps) - min(temps) < 3:
        return 0.0, 0.0
    pts = sorted(points)
    step = max(1, len(pts) // 120)  # bounded work
    sample = pts[::step]
    slopes = [
        (y2 - y1) / (x2 - x1)
        for i, (x1, y1) in enumerate(sample)
        for x2, y2 in sample[i + 1 :]
        if x2 - x1 >= 0.5
    ]
    if not slopes:
        return 0.0, 0.0
    slope = median(slopes)
    intercept = median(y - slope * x for x, y in points)
    ys = [y for _, y in points]
    mean_y = sum(ys) / len(ys)
    ss_tot = sum((y - mean_y) ** 2 for y in ys)
    ss_res = sum((y - (intercept + slope * x)) ** 2 for x, y in points)
    r2 = 0.0 if ss_tot <= 0 else max(0.0, min(1.0, 1 - ss_res / ss_tot))
    return slope, r2


# ------------------------------------------------------------- evaluation


def evaluate(
    history: dict[date, tuple[float, float | None]],
    indicator: str,
    today: date,
    sensitivity: str = "low",
    location: str = LOCATION_OUTDOOR,
    accepted: float | None = None,
    alerted: float | None = None,
) -> DriftResult:
    """Compare the last 3 weeks with the same time last year and the months before.

    history: day -> (indicator value, daily temperature or None), complete days.
    accepted: level the user marked as normal ("It's normal").
    alerted: level at the last warning; warn again only REALERT_STEP above it.
    """
    days = {d: v for d, v in history.items() if d < today and v[0] is not None}
    result = DriftResult(indicator=indicator, status="learning", days=len(days))
    result.months = monthly(days, today)
    if not days:
        return result

    win_start = today - timedelta(days=WINDOW_DAYS)
    week_start = today - timedelta(days=LAST_WEEK_DAYS)
    window = {d: v for d, v in days.items() if d >= win_start}
    older = {d: v for d, v in days.items() if d < win_start}

    # temperature: learned on the days before the window, so the drift itself is not fitted
    points = [(t, v) for v, t in older.values() if t is not None]
    slope, r2 = temperature_effect(points)
    k = slope * r2
    result.temp_slope, result.temp_r2 = (slope, r2) if points else (None, None)
    win_temps = [t for _, t in window.values() if t is not None]
    t0 = median(win_temps) if win_temps else None

    def adjusted(v: float, t: float | None) -> float:
        if t is None or t0 is None or not k:
            return v
        corr = k * (t - t0)
        if location == LOCATION_OUTDOOR:
            limit = OUTDOOR_MAX_CORRECTION * abs(v)
            corr = max(-limit, min(limit, corr))
        return max(0.0, v - corr)

    win_vals = [adjusted(v, t) for d, (v, t) in window.items()]
    week_vals = [adjusted(v, t) for d, (v, t) in window.items() if d >= week_start]
    if len(win_vals) < MIN_WINDOW_VALUES or len(week_vals) < MIN_WEEK_VALUES:
        return result
    current = median(win_vals)
    last_week = median(week_vals)
    result.current, result.last_week = current, last_week

    year_c = today - timedelta(days=365)
    year_vals = [
        adjusted(v, t) for d, (v, t) in days.items() if abs((d - year_c).days) <= YEAR_HALF_WINDOW
    ]
    base_start = win_start - timedelta(days=RECENT_BASE_DAYS)
    base_vals = [adjusted(v, t) for d, (v, t) in older.items() if d >= base_start]
    py = median(year_vals) if len(year_vals) >= 10 else None
    rb = median(base_vals) if len(base_vals) >= 30 else None
    result.previous_year, result.recent_base = py, rb

    threshold = THRESHOLDS.get(sensitivity, THRESHOLDS["low"])
    if py is not None and rb is not None:
        reference = YEAR_WEIGHT * py + (1 - YEAR_WEIGHT) * rb
        result.uses_year = True
    elif py is not None:
        reference = py
        result.uses_year = True
    elif rb is not None and len(days) >= MIN_DAYS_NO_YEAR:
        reference = rb
        threshold += NO_YEAR_EXTRA
    else:
        return result
    if accepted is not None:
        reference = max(reference, accepted)
    if reference <= 0:
        return result

    result.reference = reference
    result.threshold_pct = threshold * 100
    deviation = current / reference - 1
    result.deviation_pct = deviation * 100
    week_dev = last_week / reference - 1
    drifting = deviation >= threshold and week_dev >= threshold
    result.status = "drift" if drifting else "ok"
    result.triggered = drifting and (alerted is None or current >= alerted * (1 + REALERT_STEP))
    return result


def monthly(days: dict[date, tuple[float, float | None]], today: date, months: int = 12) -> list[dict]:
    """Median per month for the last 12 months, with the same month a year before."""
    by_month: dict[tuple[int, int], list[float]] = {}
    for d, (v, _) in days.items():
        by_month.setdefault((d.year, d.month), []).append(v)

    def med(key: tuple[int, int]) -> float | None:
        vals = by_month.get(key)
        return round(median(vals), 2) if vals and len(vals) >= 5 else None

    out = []
    y, m = today.year, today.month
    keys = []
    for _ in range(months):
        keys.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    for y, m in reversed(keys):
        out.append({"month": f"{y:04d}-{m:02d}", "value": med((y, m)), "previous_year": med((y - 1, m))})
    return out
