"""WattWatch analysis engine.

Pure Python (no Home Assistant imports) so it can be unit tested and
back-tested on its own.

Input is a series of hourly energy values (kWh per local clock hour).
The engine learns what is "normal" from recent history and reports
findings when the current consumption is clearly outside that pattern.

Design goals: few, trustworthy alerts.
  * robust statistics (weighted median / MAD) so odd days do not distort
    the reference;
  * recent days weigh more (exponential decay) so seasons are followed;
  * an alert needs a relative AND an absolute AND a statistical margin,
    must persist, and needs enough learned data (confidence).

Detectors (v0.1):
  * daily      - today's consumption so far is well above what is normal
                 up to this hour for this type of day (weekday/weekend);
  * daily_final- the same check on the full previous day (catches late
                 evening anomalies);
  * base_load  - the night-time base load (minimum hourly average power
                 in the night window) is well above normal for several
                 nights in a row.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
import math
from typing import Iterable

DETECTOR_DAILY = "daily"
DETECTOR_DAILY_FINAL = "daily_final"
DETECTOR_BASE_LOAD = "base_load"

SENSITIVITY_LOW = "low"
SENSITIVITY_NORMAL = "normal"
SENSITIVITY_HIGH = "high"


@dataclass(frozen=True)
class Thresholds:
    """Margins an observation must exceed to become a finding."""

    z: float  # robust z-score
    rel: float  # relative excess over the expected value (0.5 = +50%)
    abs_kwh: float  # minimum absolute excess for the daily detectors
    abs_frac: float  # ... or this fraction of a normal full day, if larger
    base_rel: float
    base_abs_w: float
    base_nights: int  # consecutive nights required


SENSITIVITIES: dict[str, Thresholds] = {
    SENSITIVITY_LOW: Thresholds(5.0, 0.60, 1.0, 0.10, 0.40, 50.0, 3),
    SENSITIVITY_NORMAL: Thresholds(3.0, 0.35, 0.7, 0.07, 0.30, 40.0, 3),
    SENSITIVITY_HIGH: Thresholds(2.5, 0.25, 0.5, 0.05, 0.20, 30.0, 2),
}


@dataclass(frozen=True)
class Settings:
    """Learning settings."""

    lookback_days: int = 42
    half_life_days: float = 14.0
    night_start: int = 1  # first hour of the night window (inclusive)
    night_end: int = 6  # last hour of the night window (exclusive)
    min_confidence: float = 0.75
    weekday_target: int = 12  # reference days needed for full confidence
    weekend_target: int = 6
    base_target: int = 14
    min_expected_frac: float = 0.3  # daily check starts when this share of a day is expected
    base_reference_nights: int = 28


@dataclass
class Finding:
    """Something outside the normal pattern."""

    key: str  # stable id, used to alert only once
    detector: str
    day: date
    value: float
    expected: float
    unit: str
    deviation_pct: float
    hour: int | None = None  # daily: last hour included (0-23)
    nights: int | None = None  # base_load: consecutive nights
    context: dict = field(default_factory=dict)  # model details, for diagnostics

    def as_dict(self) -> dict:
        data = asdict(self)
        data["day"] = self.day.isoformat()
        return data


@dataclass
class Analysis:
    """Result of one evaluation."""

    now: datetime
    confidence: float = 0.0
    daily_confidence: float = 0.0
    base_confidence: float = 0.0
    reference_days: int = 0
    reference_nights: int = 0
    learning: bool = True
    expected_today: float | None = None
    actual_so_far: float | None = None
    expected_so_far: float | None = None
    deviation_so_far_pct: float | None = None
    hour: int | None = None
    base_load_w: float | None = None
    base_load_normal_w: float | None = None
    temperature: float | None = None  # mean outdoor temperature today so far
    uses_temperature: bool = False
    temperature_slope: float | None = None  # kWh per °C (cumulative so far)
    findings: list[Finding] = field(default_factory=list)


# ---------------------------------------------------------------- helpers


def weighted_median(values: list[float], weights: list[float]) -> float:
    """Weighted median (lower median on ties)."""
    pairs = sorted(zip(values, weights))
    total = sum(w for _, w in pairs)
    if total <= 0:
        raise ValueError("weights must be positive")
    acc = 0.0
    for value, weight in pairs:
        acc += weight
        if acc >= total / 2:
            return value
    return pairs[-1][0]


def robust_stats(values: list[float], weights: list[float]) -> tuple[float, float]:
    """Return (median, robust sigma) using the weighted MAD."""
    med = weighted_median(values, weights)
    mad = weighted_median([abs(v - med) for v in values], weights)
    return med, 1.4826 * mad


def is_weekend(day: date) -> bool:
    return day.weekday() >= 5


Days = dict[date, list[float | None]]


def group_by_day(samples: Iterable[tuple[datetime, float]]) -> Days:
    """Group (local hour start, kWh) samples into 24 hourly slots per day.

    Two samples in the same clock hour (DST fall-back) are added up.
    """
    days: Days = {}
    for start, kwh in samples:
        if kwh is None or math.isnan(kwh):
            continue
        slots = days.setdefault(start.date(), [None] * 24)
        slots[start.hour] = (slots[start.hour] or 0.0) + max(0.0, kwh)
    return days


def _complete(slots: list[float | None]) -> bool:
    # 22 allows for the DST spring-forward hour and one missing hour.
    return sum(1 for v in slots if v is not None) >= 22


def _cumulative(slots: list[float | None], hour: int) -> float:
    return sum(v for v in slots[: hour + 1] if v is not None)


def _night_base_w(slots: list[float | None], settings: Settings) -> float | None:
    window = slots[settings.night_start : settings.night_end]
    present = [v for v in window if v is not None]
    if len(present) < len(window) - 1 or not present:
        return None
    return min(present) * 1000.0


def _weight(age_days: int, settings: Settings) -> float:
    return 0.5 ** (age_days / settings.half_life_days)


# ----------------------------------------------------------- temperature

Temps = dict[date, list[float | None]]


def group_temps(samples: Iterable[tuple[datetime, float]]) -> Temps:
    """Group (local hour start, mean °C) samples into 24 hourly slots per day."""
    temps: Temps = {}
    for start, value in samples:
        if value is None or math.isnan(value):
            continue
        slots = temps.setdefault(start.date(), [None] * 24)
        slots[start.hour] = value if slots[start.hour] is None else (slots[start.hour] + value) / 2
    return temps


def _temp_mean(temps: Temps | None, day: date, first: int, last: int) -> float | None:
    """Mean temperature of hours first..last (inclusive) of a day."""
    if not temps or day not in temps:
        return None
    window = [v for v in temps[day][first : last + 1] if v is not None]
    if len(window) < max(1, 0.6 * (last - first + 1)):
        return None
    return sum(window) / len(window)


def _temp_feature(temps: Temps | None, day: date, hour: int) -> float | None:
    """Outdoor temperature felt by the home in the 24 hours up to `hour`.

    Mean of the coldest half of the last 24 hourly values. This follows cold
    spells well and is robust to a sensor that gets direct sun during the day.
    """
    if not temps:
        return None
    values: list[float] = []
    prev = temps.get(day - timedelta(days=1))
    if prev:
        values += [v for v in prev[hour + 1 :] if v is not None]
    cur = temps.get(day)
    if cur:
        values += [v for v in cur[: hour + 1] if v is not None]
    if len(values) < 12:
        return None
    values.sort()
    coldest = values[: len(values) // 2]
    return sum(coldest) / len(coldest)


@dataclass
class Model:
    """Expected value for a target, with its spread."""

    expected: float
    sigma: float
    slope: float | None = None  # change per °C when the temperature is used
    uses_temp: bool = False


def fit_expected(
    ys: list[float],
    ws: list[float],
    xs: list[float | None] | None = None,
    x_target: float | None = None,
    min_pairs: int = 8,
    improvement: float = 0.85,
) -> Model:
    """Robust expectation, optionally explained by temperature.

    Without temperature: weighted median and MAD.
    With temperature: Theil-Sen line y = a + b*x (robust to odd days), used
    only when it explains the history clearly better than the plain median.
    The line is fitted on recent history only, so it follows the season:
    heating in winter (b < 0), cooling in summer (b > 0).
    """
    med, sig = robust_stats(ys, ws)
    plain = Model(med, sig)
    if xs is None or x_target is None:
        return plain
    pts = [(x, y, w) for x, y, w in zip(xs, ys, ws) if x is not None]
    if len(pts) < min_pairs:
        return plain
    slopes = [
        (y2 - y1) / (x2 - x1)
        for i, (x1, y1, _) in enumerate(pts)
        for (x2, y2, _) in pts[i + 1 :]
        if abs(x2 - x1) >= 0.3
    ]
    if len(slopes) < min_pairs:
        return plain
    slopes.sort()
    b = slopes[len(slopes) // 2]
    pw = [w for _, _, w in pts]
    a = weighted_median([y - b * x for x, y, _ in pts], pw)
    residuals = [y - (a + b * x) for x, y, _ in pts]
    _, res_sig = robust_stats(residuals, pw)
    _, raw_sig = robust_stats([y for _, y, _ in pts], pw)
    if raw_sig <= 0 or res_sig >= improvement * raw_sig:
        return plain
    lo, hi = min(x for x, _, _ in pts), max(x for x, _, _ in pts)
    xt = min(max(x_target, lo - 3.0), hi + 3.0)  # do not extrapolate far
    return Model(max(0.0, a + b * xt), res_sig, round(b, 4), True)


def _ctx(check: dict) -> dict:
    return {
        "z": round(check["z"], 2),
        "uses_temp": check["uses_temp"],
        "slope": check["slope"],
        "temperature": None if check["temperature"] is None else round(check["temperature"], 1),
    }


# ------------------------------------------------------------------ engine


class Engine:
    """Stateless evaluator. Everything is recomputed from the series."""

    def __init__(self, settings: Settings | None = None, sensitivity: str = SENSITIVITY_LOW) -> None:
        self.settings = settings or Settings()
        self.thresholds = SENSITIVITIES.get(sensitivity, SENSITIVITIES[SENSITIVITY_LOW])

    # --- reference sets ---------------------------------------------------

    def _reference_days(self, days: Days, target: date, excluded: set[date]) -> tuple[list[date], bool]:
        """Complete, non-excluded days before target; same day type if enough."""
        s = self.settings
        pool = [
            d
            for d in (target - timedelta(days=i) for i in range(1, s.lookback_days + 1))
            if d in days and d not in excluded and _complete(days[d])
        ]
        same = [d for d in pool if is_weekend(d) == is_weekend(target)]
        minimum = max(3, (s.weekend_target if is_weekend(target) else s.weekday_target) // 2)
        if len(same) >= minimum:
            return same, True
        return pool, False

    def _daily_confidence(self, target: date, refs: list[date], same_type: bool) -> float:
        s = self.settings
        goal = s.weekend_target if is_weekend(target) else s.weekday_target
        conf = min(1.0, len(refs) / goal) if same_type else min(1.0, len(refs) / (s.weekday_target + s.weekend_target)) * 0.7
        return round(conf, 3)

    # --- daily ------------------------------------------------------------

    def _daily_check(
        self, days: Days, target: date, hour: int, refs: list[date], temps: Temps | None = None
    ) -> dict | None:
        """Compare cumulative consumption up to `hour` with the references."""
        if not refs or target not in days:
            return None
        s, t = self.settings, self.thresholds
        weights = [_weight((target - d).days, s) for d in refs]
        x_target = _temp_feature(temps, target, hour)
        model = fit_expected(
            [_cumulative(days[d], hour) for d in refs],
            weights,
            [_temp_feature(temps, d, hour) for d in refs],
            x_target,
        )
        day_model = fit_expected(
            [_cumulative(days[d], 23) for d in refs],
            weights,
            [_temp_feature(temps, d, 23) for d in refs],
            x_target,
        )
        expected, expected_day = model.expected, day_model.expected
        actual = _cumulative(days[target], hour)
        sigma = max(model.sigma, 0.05 * expected, 0.02)
        excess = actual - expected
        margin = max(t.abs_kwh, t.abs_frac * expected_day)
        meaningful = expected_day > 0 and expected >= s.min_expected_frac * expected_day
        triggered = (
            meaningful
            and expected > 0
            and excess >= margin
            and actual >= expected * (1 + t.rel)
            and excess / sigma >= t.z
        )
        return {
            "actual": actual,
            "expected": expected,
            "expected_day": expected_day,
            "z": excess / sigma,
            "triggered": triggered,
            "uses_temp": model.uses_temp,
            "slope": model.slope,
            "temperature": x_target,
        }

    # --- base load ----------------------------------------------------------

    def _night_temp(self, temps: Temps | None, night: date) -> float | None:
        s = self.settings
        return _temp_mean(temps, night, s.night_start, s.night_end - 1)

    def _base_reference(
        self, days: Days, first_run_night: date, excluded: set[date], temps: Temps | None
    ) -> tuple[list[float], list[float], list[float | None]]:
        s = self.settings
        values, weights, xs = [], [], []
        for i in range(1, s.base_reference_nights + 1):
            d = first_run_night - timedelta(days=i)
            if d in excluded or d not in days:
                continue
            v = _night_base_w(days[d], s)
            if v is not None:
                values.append(v)
                weights.append(_weight(i, s))
                xs.append(self._night_temp(temps, d))
        return values, weights, xs

    def _base_triggered(self, value: float, model: Model) -> bool:
        t = self.thresholds
        med = model.expected
        sigma = max(model.sigma, 0.05 * med, 5.0)
        return value >= med * (1 + t.base_rel) and value - med >= t.base_abs_w and (value - med) / sigma >= t.z

    # --- main ---------------------------------------------------------------

    def analyse(
        self, days: Days, now: datetime, excluded: set[date] | None = None, temps: Temps | None = None
    ) -> Analysis:
        """Evaluate at `now`. Only completed hours of today are used."""
        excluded = excluded or set()
        s, t = self.settings, self.thresholds
        today = now.date()
        result = Analysis(now=now)

        # Completed hours of today (data of the current hour is not final yet).
        today_slots = list(days.get(today, [None] * 24))
        for h in range(now.hour, 24):
            today_slots[h] = None
        view = dict(days)
        view[today] = today_slots
        last_hour = max((h for h, v in enumerate(today_slots) if v is not None), default=None)
        if temps is not None and today in temps:
            tview = dict(temps)
            tslots = list(temps[today])
            for h in range(now.hour, 24):
                tslots[h] = None
            tview[today] = tslots
        else:
            tview = temps

        refs, same_type = self._reference_days(view, today, excluded)
        result.reference_days = len(refs)
        result.daily_confidence = self._daily_confidence(today, refs, same_type)

        # Daily: today so far (needs the same result at this hour and the previous one).
        if last_hour is not None and refs:
            now_check = self._daily_check(view, today, last_hour, refs, tview)
            prev_check = self._daily_check(view, today, last_hour - 1, refs, tview) if last_hour > 0 else None
            if now_check:
                result.hour = last_hour
                result.expected_today = round(now_check["expected_day"], 3)
                result.actual_so_far = round(now_check["actual"], 3)
                result.expected_so_far = round(now_check["expected"], 3)
                result.temperature = round(now_check["temperature"], 1) if now_check["temperature"] is not None else None
                result.uses_temperature = now_check["uses_temp"]
                result.temperature_slope = now_check["slope"]
                if now_check["expected"] > 0:
                    result.deviation_so_far_pct = round((now_check["actual"] / now_check["expected"] - 1) * 100, 1)
                if (
                    now_check["triggered"]
                    and prev_check
                    and prev_check["triggered"]
                    and result.daily_confidence >= s.min_confidence
                    and today not in excluded
                ):
                    result.findings.append(
                        Finding(
                            key=f"{DETECTOR_DAILY}:{today.isoformat()}",
                            detector=DETECTOR_DAILY,
                            day=today,
                            value=round(now_check["actual"], 2),
                            expected=round(now_check["expected"], 2),
                            unit="kWh",
                            deviation_pct=round((now_check["actual"] / now_check["expected"] - 1) * 100, 0),
                            hour=last_hour,
                            context=_ctx(now_check),
                        )
                    )
        elif refs:
            weights = [_weight((today - d).days, s) for d in refs]
            result.expected_today = round(weighted_median([_cumulative(view[d], 23) for d in refs], weights), 3)

        # Daily final: the full previous day (only reported in the morning).
        yesterday = today - timedelta(days=1)
        if now.hour < 12 and yesterday in view and _complete(view[yesterday]) and yesterday not in excluded:
            yrefs, ysame = self._reference_days(view, yesterday, excluded)
            yconf = self._daily_confidence(yesterday, yrefs, ysame)
            full = self._daily_check(view, yesterday, 23, yrefs, tview)
            if full and full["triggered"] and yconf >= s.min_confidence:
                result.findings.append(
                    Finding(
                        key=f"{DETECTOR_DAILY}:{yesterday.isoformat()}",  # same key as intraday: alert once per day
                        detector=DETECTOR_DAILY_FINAL,
                        day=yesterday,
                        value=round(full["actual"], 2),
                        expected=round(full["expected"], 2),
                        unit="kWh",
                        deviation_pct=round((full["actual"] / full["expected"] - 1) * 100, 0),
                        hour=23,
                        context=_ctx(full),
                    )
                )

        # Base load: last night against the nights before the candidate run, so a
        # run of elevated nights does not pollute its own reference.
        night_done = now.hour >= s.night_end
        last_night = today if night_done else yesterday
        last_value = _night_base_w(view.get(last_night, [None] * 24), s)
        if last_value is not None:
            result.base_load_w = round(last_value, 1)
        run_start = last_night - timedelta(days=t.base_nights - 1)
        values, weights, xs = self._base_reference(view, run_start, excluded, tview)
        result.reference_nights = len(values)
        result.base_confidence = round(min(1.0, len(values) / s.base_target), 3)
        if values:
            nv, nw, nx = self._base_reference(view, last_night + timedelta(days=1), excluded, tview)
            normal = fit_expected(nv, nw, nx, self._night_temp(tview, last_night)) if nv else None
            result.base_load_normal_w = round(normal.expected, 1) if normal else None
            run = 0
            last_model: Model | None = None
            for i in range(0, 14):
                d = last_night - timedelta(days=i)
                v = _night_base_w(view.get(d, [None] * 24), s)
                if d in excluded or v is None:
                    break
                model = fit_expected(values, weights, xs, self._night_temp(tview, d))
                if not self._base_triggered(v, model):
                    break
                if i == 0:
                    last_model = model
                run += 1
            if run >= t.base_nights and result.base_confidence >= s.min_confidence and last_model and last_value is not None:
                first = last_night - timedelta(days=run - 1)
                ref = last_model.expected
                result.findings.append(
                    Finding(
                        key=f"{DETECTOR_BASE_LOAD}:{first.isoformat()}",
                        detector=DETECTOR_BASE_LOAD,
                        day=last_night,
                        value=round(last_value, 0),
                        expected=round(ref, 0),
                        unit="W",
                        deviation_pct=round((last_value / ref - 1) * 100, 0) if ref > 0 else 0.0,
                        nights=run,
                        context={
                            "uses_temp": last_model.uses_temp,
                            "slope": last_model.slope,
                            "temperature": self._night_temp(tview, last_night),
                            "sigma": round(last_model.sigma, 1),
                        },
                    )
                )

        result.confidence = round(min(result.daily_confidence, result.base_confidence), 3)
        result.learning = result.confidence < s.min_confidence
        return result


def backtest(
    engine: Engine,
    days: Days,
    start: datetime,
    end: datetime,
    excluded: set[date] | None = None,
    temps: Temps | None = None,
) -> list[Finding]:
    """Replay the engine hour by hour; return the first occurrence of each finding key."""
    seen: dict[str, Finding] = {}
    now = start
    while now <= end:
        for finding in engine.analyse(days, now, excluded, temps).findings:
            seen.setdefault(finding.key, finding)
        now += timedelta(hours=1)
    return list(seen.values())
