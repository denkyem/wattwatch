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
DETECTOR_HOUR = "hour"
DETECTOR_STOPPED = "stopped"
DETECTOR_AWAY = "away"

KIND_TOTAL = "total"  # a home or a flat: everything
KIND_ALWAYS_ON = "always_on"  # fridge, freezer, rack: should never stop
KIND_CYCLES = "cycles"  # water heater, machines, heaters: run in cycles

DETECTORS_BY_KIND: dict[str, set[str]] = {
    KIND_TOTAL: {DETECTOR_DAILY, DETECTOR_BASE_LOAD, DETECTOR_HOUR, DETECTOR_AWAY},
    KIND_ALWAYS_ON: {DETECTOR_DAILY, DETECTOR_BASE_LOAD, DETECTOR_STOPPED},
    # Appliances in cycles are watched through their cycles: how much they are
    # used per day is a choice (heaters, machines), not a fault.
    KIND_CYCLES: set(),
}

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
class Feedback:
    """What the user taught the monitor with "It's normal"."""

    tolerance: dict[str, float] = field(default_factory=dict)  # detector group -> factor >= 1
    base_from: date | None = None  # base load: only learn from this night on
    cycle_accept_minutes: float | None = None  # cycles up to this long are fine

    def factor(self, group: str) -> float:
        return max(1.0, self.tolerance.get(group, 1.0))


@dataclass
class Overrides:
    """Limits the user set by hand (Advanced options). None = from the sensitivity."""

    away_extra_w: float | None = None  # home empty: extra power over the empty home's usual peak
    home_extra_w: float | None = None  # unusual hour: extra power over normal for that hour
    daily_extra_kwh: float | None = None  # day above normal: extra energy so far
    base_extra_w: float | None = None  # base load: extra night power
    stopped_hours: float | None = None  # always on: hours at zero before the critical alert
    cycle_limit_minutes: float | None = None  # cycles: running too long after this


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
    hour: int | None = None  # daily/hour: last hour included (0-23)
    nights: int | None = None  # base_load: consecutive nights
    hours: int | None = None  # hour/stopped: consecutive hours
    critical: bool = False  # deserves a critical notification (e.g. freezer stopped)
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
    uses_occupancy: bool = False
    people_home: float | None = None
    limits: dict = field(default_factory=dict)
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

    def __init__(
        self,
        settings: Settings | None = None,
        sensitivity: str = SENSITIVITY_LOW,
        kind: str = KIND_TOTAL,
        feedback: Feedback | None = None,
        overrides: Overrides | None = None,
    ) -> None:
        self.settings = settings or Settings()
        self.thresholds = SENSITIVITIES.get(sensitivity, SENSITIVITIES[SENSITIVITY_LOW])
        self.kind = kind if kind in DETECTORS_BY_KIND else KIND_TOTAL
        self.detectors = DETECTORS_BY_KIND[self.kind]
        self.feedback = feedback or Feedback()
        self.overrides = overrides or Overrides()
        self.limits: dict[str, float] = {}  # effective limits of the last evaluation

    # --- occupancy ----------------------------------------------------------

    _occ: "Temps | None" = None  # people at home per hour (mean over the hour)
    _pool_src: "tuple[Days, set[date]] | None" = None  # (days, excluded) in occupancy mode
    _occ_max: float = 1.0

    def _occ_sum(self, day: date, first: int, last: int) -> float | None:
        """Person-hours at home in hours first..last of a day."""
        if not self._occ or day not in self._occ:
            return None
        window = self._occ[day][first : last + 1]
        present = [v for v in window if v is not None]
        if len(present) < len(window) - 1 or not present:
            return None
        return sum(present) * len(window) / len(present)

    def _occ_kernel(self, refs: list[date], target: date, first: int, last: int) -> list[float] | None:
        """Similarity weights: days with a similar occupancy count more.

        Returns None when occupancy is unknown or when too few similar days
        exist; the plain reference is used then.
        """
        x_target = self._occ_sum(target, first, last)
        if x_target is None:
            return None
        span = (last - first + 1) * self._occ_max
        ks = []
        for d in refs:
            x = self._occ_sum(d, first, last)
            ks.append(0.3 if x is None else math.exp(-(((x - x_target) / span) / 0.2) ** 2))
        total, squares = sum(ks), sum(k * k for k in ks)
        if squares <= 0 or total * total / squares < 5:
            return None
        return ks

    def _refs_and_kernel(
        self, refs: list[date], target: date, first: int, last: int
    ) -> tuple[list[date], list[float] | None]:
        """Occupancy-weighted references.

        With occupancy, who is at home says more than the day of the week: all
        recent days are used, weighted by how similar their occupancy was. When
        too few days match, the same-type days are used instead.
        """
        if self._pool_src:
            days, excluded = self._pool_src
            pool = [
                d
                for d in (target - timedelta(days=i) for i in range(1, self.settings.lookback_days + 1))
                if d in days and d not in excluded and _complete(days[d])
            ]
            kernel = self._occ_kernel(pool, target, first, last)
            if kernel:
                return pool, kernel
        return refs, self._occ_kernel(refs, target, first, last)

    _ignored: "Days | None" = None  # appliances allowed to run while nobody is home (kWh per hour)

    def _without_ignored(self, day: date, hour: int, value: float) -> float:
        """Hourly value minus what the appliances that may run alone used."""
        slots = self._ignored.get(day) if self._ignored else None
        extra = slots[hour] if slots and slots[hour] is not None else 0.0
        return max(0.0, value - extra)

    def _away_check(self, days: Days, today: date, last_hour: int, refs: list[date]) -> dict | None:
        """Nobody home for the last two hours, yet consumption is clearly up."""
        occ = self._occ
        if not occ or today not in occ or last_hour < 1:
            return None
        now_occ = [occ[today][last_hour - 1], occ[today][last_hour]]
        if any(v is None or v > 0.05 for v in now_occ):
            return None
        cur = days.get(today)
        if not cur or cur[last_hour] is None or cur[last_hour - 1] is None:
            return None
        actual = self._without_ignored(today, last_hour, cur[last_hour]) + self._without_ignored(
            today, last_hour - 1, cur[last_hour - 1]
        )
        sums = []
        for d in refs:
            o, v = occ.get(d), days.get(d)
            if not o or not v:
                continue
            for h in range(1, 24):
                if (
                    o[h] is not None
                    and o[h - 1] is not None
                    and o[h] <= 0.05
                    and o[h - 1] <= 0.05
                    and v[h] is not None
                    and v[h - 1] is not None
                ):
                    sums.append(self._without_ignored(d, h, v[h]) + self._without_ignored(d, h - 1, v[h - 1]))
        if len(sums) < 12:
            return None
        t = self.thresholds
        sums.sort()
        p95 = sums[min(len(sums) - 1, int(len(sums) * 0.95))]
        med, sig = robust_stats(sums, [1.0] * len(sums))
        sig = max(sig, 0.05 * med, 0.02)
        # Something left on means hundreds of watts for hours (an oven, a heater):
        # at least ~500 W more than the empty home's usual peak on low sensitivity.
        ov = self.overrides.away_extra_w
        margin = ov * 2 / 1000 if ov else max(0.5, t.abs_kwh)
        self.limits["away_extra_w"] = round(margin * 1000 / 2)
        triggered = actual > p95 * (1 + t.rel) and actual - p95 >= margin and (actual - med) / sig >= t.z
        return {"actual": actual, "expected": p95, "triggered": triggered, "away_samples": len(sums)}

    # --- hour of day --------------------------------------------------------

    def _hour_check(
        self, days: Days, target: date, hour: int, refs: list[date], expected_day: float, temps: Temps | None
    ) -> dict | None:
        """One clock hour against the same hour on the reference days."""
        if target not in days or days[target][hour] is None:
            return None
        s, t = self.settings, self.thresholds
        ys, ws, xs = [], [], []
        refs, kernel = self._refs_and_kernel(refs, target, hour, hour)
        for i, d in enumerate(refs):
            v = days[d][hour]
            if v is None:
                continue
            ys.append(v)
            ws.append(_weight((target - d).days, s) * (kernel[i] if kernel else 1.0))
            xs.append(_temp_feature(temps, d, hour))
        if len(ys) < 5:
            return None
        model = fit_expected(ys, ws, xs, _temp_feature(temps, target, hour))
        actual = days[target][hour]
        expected = model.expected
        sigma = max(model.sigma, 0.05 * expected, 0.01)
        f = self.feedback.factor(DETECTOR_HOUR)
        ov = self.overrides.home_extra_w
        margin = (ov / 1000 if ov else max(0.4 * t.abs_kwh, 1.5 * expected_day / 24)) * f
        self.limits["home_extra_w"] = round(margin * 1000)
        excess = actual - expected
        triggered = (
            excess >= margin and actual >= max(expected, 0.01) * (1 + 2 * t.rel * f) and excess / sigma >= t.z * f
        )
        return {"actual": actual, "expected": expected, "z": excess / sigma, "triggered": triggered}

    @staticmethod
    def _peak_level(days: Days, target: date, excluded: set[date], window: int = 14) -> float:
        """Highest two consecutive hours over the last days.

        An unusual hour must also beat anything this home reached recently, so
        ordinary usage at an odd time (e.g. a tenant with no fixed routine
        switching the heater on) is not reported.
        """
        sums: list[float] = []
        for i in range(1, window + 1):
            d = target - timedelta(days=i)
            slots = days.get(d)
            if d in excluded or not slots:
                continue
            for h in range(1, 24):
                if slots[h] is not None and slots[h - 1] is not None:
                    sums.append(slots[h] + slots[h - 1])
        if len(sums) < 48:
            return 0.0
        return max(sums)

    @staticmethod
    def _recent_routine(
        days: Days, target: date, hour: int, expected: float, actual: float, excluded: set[date], window: int = 7
    ) -> bool:
        """True when the same two hours were similarly high on 2+ of the last days.

        A new habit (e.g. heating every morning since last week) is not an
        anomaly: it is a routine the reference has not caught up with yet.
        """
        level = expected + 0.5 * (actual - expected)
        similar = 0
        for i in range(1, window + 1):
            d = target - timedelta(days=i)
            slots = days.get(d)
            if d in excluded or not slots or slots[hour] is None or slots[hour - 1] is None:
                continue
            if slots[hour] + slots[hour - 1] >= level:
                similar += 1
        return similar >= 2

    # --- always on: stopped -------------------------------------------------

    @staticmethod
    def _hours_back(days: Days, last_day: date, last_hour: int, count: int) -> list[float | None]:
        """Hourly values ending at (last_day, last_hour), newest first."""
        out: list[float | None] = []
        d, h = last_day, last_hour
        for _ in range(count):
            slots = days.get(d)
            out.append(slots[h] if slots else None)
            h -= 1
            if h < 0:
                d, h = d - timedelta(days=1), 23
        return out

    def _stopped_check(self, days: Days, today: date, last_hour: int, refs: list[date]) -> dict | None:
        """Consecutive (near) zero hours, longer than ever seen on normal days."""
        normal = [v for d in refs for v in days[d] if v is not None]
        if len(normal) < 24 * 5:
            return None
        normal.sort()
        typical = normal[len(normal) // 2]
        zero = max(0.003, 0.1 * typical)
        longest = 0
        for d in refs:
            run = 0
            for v in days[d]:
                run = run + 1 if v is not None and v <= zero else 0
                longest = max(longest, run)
        run = 0
        for v in self._hours_back(days, today, last_hour, 48):
            if v is None or v > zero:
                break
            run += 1
        ov = self.overrides.stopped_hours
        needed = max(1, int(round(ov))) if ov else max(2, longest + 1)
        self.limits["stopped_hours"] = needed
        return {"run": run, "needed": needed, "typical": typical, "triggered": run >= needed}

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
        refs, kernel = self._refs_and_kernel(refs, target, 0, hour)
        weights = [_weight((target - d).days, s) for d in refs]
        if kernel:
            weights = [w * k for w, k in zip(weights, kernel)]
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
        f = self.feedback.factor(DETECTOR_DAILY)
        ov = self.overrides.daily_extra_kwh
        margin = (ov if ov else max(t.abs_kwh, t.abs_frac * expected_day)) * f
        self.limits.setdefault("daily_extra_kwh", round(margin, 2))  # first call: today
        # A device that is normally off (e.g. a heater in autumn) has no
        # meaningful daily expectation: using it is not an anomaly.
        meaningful = expected_day >= 0.1 and expected >= s.min_expected_frac * expected_day
        triggered = (
            meaningful
            and expected > 0
            and excess >= margin
            and actual >= expected * (1 + t.rel * f)
            and excess / sigma >= t.z * f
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
            "uses_occupancy": kernel is not None,
        }

    # --- base load ----------------------------------------------------------

    def _night_temp(self, temps: Temps | None, night: date) -> float | None:
        s = self.settings
        return _temp_mean(temps, night, s.night_start, s.night_end - 1)

    def _base_reference(
        self,
        days: Days,
        first_run_night: date,
        excluded: set[date],
        temps: Temps | None,
        target_night: date | None = None,
    ) -> tuple[list[float], list[float], list[float | None]]:
        s = self.settings
        values, weights, xs, nights = [], [], [], []
        for i in range(1, s.base_reference_nights + 1):
            d = first_run_night - timedelta(days=i)
            if d in excluded or d not in days:
                continue
            if self.feedback.base_from and d < self.feedback.base_from:
                continue
            v = _night_base_w(days[d], s)
            if v is not None:
                values.append(v)
                weights.append(_weight(i, s))
                xs.append(self._night_temp(temps, d))
                nights.append(d)
        if target_night is not None and nights:
            kernel = self._occ_kernel(nights, target_night, s.night_start, s.night_end - 1)
            if kernel:
                weights = [w * k for w, k in zip(weights, kernel)]
        return values, weights, xs

    def _base_triggered(self, value: float, model: Model) -> bool:
        t = self.thresholds
        med = model.expected
        sigma = max(model.sigma, 0.05 * med, 5.0)
        extra = self.overrides.base_extra_w or t.base_abs_w
        self.limits["base_extra_w"] = round(extra)
        return value >= med * (1 + t.base_rel) and value - med >= extra and (value - med) / sigma >= t.z

    # --- main ---------------------------------------------------------------

    def _prepare(
        self,
        days: Days,
        now: datetime,
        excluded: set[date],
        temps: Temps | None,
        occupancy: Temps | None,
    ) -> tuple[Days, Temps | None, int | None]:
        """Hide the running hour (not final yet) and set up occupancy."""
        today = now.date()

        def masked(series: dict | None) -> dict | None:
            if series is None or today not in series:
                return series
            out = dict(series)
            slots = list(series[today])
            for h in range(now.hour, 24):
                slots[h] = None
            out[today] = slots
            return out

        view = masked(days) or {}
        if today not in view:
            view[today] = [None] * 24
        last_hour = max((h for h, v in enumerate(view[today]) if v is not None), default=None)
        tview = masked(temps)
        if occupancy:
            self._occ = masked(occupancy)
            self._occ_max = max(1.0, max((v for sl in occupancy.values() for v in sl if v is not None), default=1.0))
        else:
            self._occ = None
        self._pool_src = (view, excluded) if self._occ else None
        return view, tview, last_hour

    def chart_data(
        self,
        days: Days,
        now: datetime,
        excluded: set[date] | None = None,
        temps: Temps | None = None,
        occupancy: Temps | None = None,
        n_days: int = 14,
        holidays: set[date] | None = None,
    ) -> dict:
        """What the panel draws: today by hour, recent days and recent nights against normal."""
        excluded = (excluded or set()) | (holidays or set())
        s = self.settings
        today = now.date()
        view, tview, last_hour = self._prepare(days, now, excluded, temps, occupancy)

        # Today: expected per clock hour.
        refs, _ = self._reference_days(view, today, excluded)
        hours = []
        for h in range(24):
            expected = None
            if refs:
                use_refs, kernel = self._refs_and_kernel(refs, today, h, h)
                ys, ws, xs = [], [], []
                for i, d in enumerate(use_refs):
                    v = view[d][h]
                    if v is None:
                        continue
                    ys.append(v)
                    ws.append(_weight((today - d).days, s) * (kernel[i] if kernel else 1.0))
                    xs.append(_temp_feature(tview, d, h))
                if len(ys) >= 3:
                    expected = fit_expected(ys, ws, xs, _temp_feature(tview, today, h)).expected
            actual = view[today][h]
            hours.append(
                {"hour": h, "actual": None if actual is None else round(actual, 3), "expected": None if expected is None else round(expected, 3)}
            )

        # Recent days: total against the normal for that day.
        day_rows = []
        for i in range(n_days, 0, -1):
            d = today - timedelta(days=i)
            if d not in view or not _complete(view[d]):
                continue
            drefs, _ = self._reference_days(view, d, excluded)
            check = self._daily_check(view, d, 23, drefs, tview) if drefs else None
            day_rows.append(
                {
                    "day": d.isoformat(),
                    "actual": round(_cumulative(view[d], 23), 2),
                    "expected": round(check["expected"], 2) if check else None,
                    "excluded": d in excluded,
                    "holiday": d in (holidays or set()),
                }
            )

        # Recent nights: base load against the normal for that night.
        nights = []
        for i in range(n_days, -1, -1):
            d = today - timedelta(days=i)
            if i == 0 and now.hour < s.night_end:
                continue
            value = _night_base_w(view.get(d, [None] * 24), s)
            if value is None:
                continue
            nv, nw, nx = self._base_reference(view, d, excluded, tview, d)
            normal = fit_expected(nv, nw, nx, self._night_temp(tview, d)).expected if nv else None
            nights.append({"day": d.isoformat(), "base_w": round(value, 1), "normal_w": None if normal is None else round(normal, 1)})

        return {"today": hours, "last_hour": last_hour, "days": day_rows, "nights": nights}

    def analyse(
        self,
        days: Days,
        now: datetime,
        excluded: set[date] | None = None,
        temps: Temps | None = None,
        occupancy: Temps | None = None,
        holidays: set[date] | None = None,
        ignored: Days | None = None,
    ) -> Analysis:
        """Evaluate at `now`. Only completed hours of today are used.

        `excluded` days (paused) are not learned from and nothing is reported
        on them. `holidays` are not learned from either, and "more than
        normal" is not reported on them (an empty home is no reference), but
        the safety checks go on: home empty and consumption up, always-on
        device stopped. `ignored` is the hourly use of appliances that may run
        while nobody is home (a dishwasher set to start later); it does not
        count for the home-empty check.
        """
        paused = excluded or set()
        excluded = paused | (holidays or set())
        self._ignored = ignored
        s, t = self.settings, self.thresholds
        today = now.date()
        result = Analysis(now=now)
        self.limits = {}

        view, tview, last_hour = self._prepare(days, now, excluded, temps, occupancy)
        if self._occ and today in self._occ and last_hour is not None and self._occ[today][last_hour] is not None:
            result.people_home = round(self._occ[today][last_hour], 1)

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
                result.uses_occupancy = now_check["uses_occupancy"]
                if now_check["expected"] > 0:
                    result.deviation_so_far_pct = round((now_check["actual"] / now_check["expected"] - 1) * 100, 1)
                if (
                    DETECTOR_DAILY in self.detectors
                    and now_check["triggered"]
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

        # Hour of day: a clock hour well above normal for that hour, two hours in a row.
        if DETECTOR_HOUR in self.detectors and last_hour is not None and last_hour > 0 and refs:
            day_total = result.expected_today or 0.0
            now_h = self._hour_check(view, today, last_hour, refs, day_total, tview)
            prev_h = self._hour_check(view, today, last_hour - 1, refs, day_total, tview)
            already_daily = any(f.detector == DETECTOR_DAILY for f in result.findings)
            if (
                now_h
                and prev_h
                and now_h["triggered"]
                and prev_h["triggered"]
                and not already_daily
                and now_h["actual"] + prev_h["actual"]
                > self._peak_level(view, today, excluded)
                and not self._recent_routine(
                    view,
                    today,
                    last_hour,
                    now_h["expected"] + prev_h["expected"],
                    now_h["actual"] + prev_h["actual"],
                    excluded,
                )
                and result.daily_confidence >= s.min_confidence
                and today not in excluded
            ):
                result.findings.append(
                    Finding(
                        key=f"{DETECTOR_DAILY}:{today.isoformat()}",  # one consumption alert per day
                        detector=DETECTOR_HOUR,
                        day=today,
                        value=round(now_h["actual"] + prev_h["actual"], 2),
                        expected=round(now_h["expected"] + prev_h["expected"], 2),
                        unit="kWh",
                        deviation_pct=round(
                            ((now_h["actual"] + prev_h["actual"]) / max(now_h["expected"] + prev_h["expected"], 0.01) - 1)
                            * 100,
                            0,
                        ),
                        hour=last_hour,
                        hours=2,
                        context={"z": round(now_h["z"], 2)},
                    )
                )

        # Nobody home and consumption clearly up (left something on?).
        if (
            DETECTOR_AWAY in self.detectors
            and self._occ
            and last_hour is not None
            and refs
            and today not in paused
            and result.daily_confidence >= s.min_confidence
        ):
            away = self._away_check(view, today, last_hour, refs)
            if away and away["triggered"]:
                result.findings.append(
                    Finding(
                        key=f"{DETECTOR_AWAY}:{today.isoformat()}",
                        detector=DETECTOR_AWAY,
                        day=today,
                        value=round(away["actual"], 2),
                        expected=round(away["expected"], 2),
                        unit="kWh",
                        deviation_pct=round((away["actual"] / max(away["expected"], 0.01) - 1) * 100, 0),
                        hour=last_hour,
                        hours=2,
                        context={"away_samples": away["away_samples"]},
                    )
                )

        # Always on: stopped (no consumption for longer than ever seen).
        if DETECTOR_STOPPED in self.detectors and last_hour is not None and refs and today not in paused:
            stop = self._stopped_check(view, today, last_hour, refs)
            if stop and stop["triggered"] and result.daily_confidence >= s.min_confidence:
                start_dt = datetime(today.year, today.month, today.day, last_hour) - timedelta(hours=stop["run"] - 1)
                result.findings.append(
                    Finding(
                        key=f"{DETECTOR_STOPPED}:{start_dt.strftime('%Y-%m-%dT%H')}",
                        detector=DETECTOR_STOPPED,
                        day=today,
                        value=0.0,
                        expected=round(stop["typical"] * 1000, 0),
                        unit="W",
                        deviation_pct=-100.0,
                        hour=last_hour,
                        hours=stop["run"],
                        critical=True,
                        context={"needed_hours": stop["needed"]},
                    )
                )

        # Daily final: the full previous day (only reported in the morning).
        yesterday = today - timedelta(days=1)
        if (
            DETECTOR_DAILY in self.detectors
            and now.hour < 12
            and yesterday in view
            and _complete(view[yesterday])
            and yesterday not in excluded
        ):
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
        values, weights, xs = self._base_reference(view, run_start, excluded, tview, last_night)
        result.reference_nights = len(values)
        result.base_confidence = round(min(1.0, len(values) / s.base_target), 3)
        if values:
            nv, nw, nx = self._base_reference(view, last_night + timedelta(days=1), excluded, tview, last_night)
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
            if (
                DETECTOR_BASE_LOAD in self.detectors
                and run >= t.base_nights
                and result.base_confidence >= s.min_confidence
                and last_model
                and last_value is not None
            ):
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

        if DETECTOR_AWAY in self.detectors and self._occ:
            ov = self.overrides.away_extra_w
            self.limits.setdefault("away_extra_w", round(ov if ov else max(0.5, t.abs_kwh) * 1000 / 2))
        result.limits = dict(self.limits)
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
    occupancy: Temps | None = None,
    holidays: set[date] | None = None,
    ignored: Days | None = None,
) -> list[Finding]:
    """Replay the engine hour by hour; return the first occurrence of each finding key."""
    seen: dict[str, Finding] = {}
    now = start
    while now <= end:
        for finding in engine.analyse(days, now, excluded, temps, occupancy, holidays, ignored).findings:
            seen.setdefault(finding.key, finding)
        now += timedelta(hours=1)
    return list(seen.values())


# ------------------------------------------------------------------- cycles

DETECTOR_CYCLE_LONG = "cycle_long"
DETECTOR_RUNNING_LONG = "running_long"


@dataclass
class Cycle:
    """One run of an appliance, from 5-minute mean power."""

    start: datetime
    end: datetime  # end of the last sample above the threshold
    energy_kwh: float
    peak_w: float
    ongoing: bool = False

    @property
    def minutes(self) -> float:
        return (self.end - self.start).total_seconds() / 60


@dataclass
class CycleProfile:
    """What a normal cycle of this appliance looks like."""

    threshold_w: float
    count: int
    typical_minutes: float | None = None
    typical_kwh: float | None = None
    longest_minutes: float | None = None  # robust upper end of normal (p95)
    limit_minutes: float | None = None  # "running too long" beyond this
    confidence: float = 0.0


def power_threshold(samples: list[tuple[datetime, float]]) -> float:
    """On/off threshold: clearly above the standby level, at least 5 W.

    Kept low on purpose, so the quiet phases of a machine (drum turning,
    pump) stay inside the cycle instead of splitting it.
    """
    values = sorted(v for _, v in samples if v is not None)
    if len(values) < 12:
        return 5.0
    standby = values[len(values) // 5]  # 20th percentile: the device at rest
    return round(max(5.0, 3 * standby + 2), 1)


def find_cycles(
    samples: list[tuple[datetime, float]], threshold_w: float, step_minutes: int = 5, merge_gap_minutes: int = 15
) -> list[Cycle]:
    """Group samples above the threshold into cycles; short dips are merged."""
    cycles: list[Cycle] = []
    cur: Cycle | None = None
    last_above: datetime | None = None
    step = timedelta(minutes=step_minutes)
    for when, watts in samples:
        if watts is None:
            continue
        if watts > threshold_w:
            if cur is not None and last_above is not None and when - (last_above + step) <= timedelta(
                minutes=merge_gap_minutes
            ):
                cur.end = when + step
                cur.energy_kwh += watts * step_minutes / 60 / 1000
                cur.peak_w = max(cur.peak_w, watts)
            else:
                if cur is not None:
                    cycles.append(cur)
                cur = Cycle(start=when, end=when + step, energy_kwh=watts * step_minutes / 60 / 1000, peak_w=watts)
            last_above = when
        elif cur is not None and cur.end > when:
            # a dip inside the merged window still counts as energy
            cur.energy_kwh += watts * step_minutes / 60 / 1000
    if cur is not None:
        if samples and last_above is not None and samples[-1][0] - last_above <= timedelta(minutes=merge_gap_minutes):
            cur.ongoing = True
        cycles.append(cur)
    return cycles


def learn_cycles(cycles: list[Cycle], threshold_w: float, now: datetime, settings: Settings | None = None) -> CycleProfile:
    """Robust profile of finished cycles (recent ones weigh more)."""
    s = settings or Settings()
    done = [c for c in cycles if not c.ongoing and c.minutes >= 5]
    profile = CycleProfile(threshold_w=round(threshold_w, 1), count=len(done))
    if len(done) < 3:
        return profile
    ws = [_weight(max(0, (now - c.end).days), s) for c in done]
    minutes = [c.minutes for c in done]
    med_min, sig_min = robust_stats(minutes, ws)
    profile.typical_minutes = round(med_min, 1)
    profile.typical_kwh = round(weighted_median([c.energy_kwh for c in done], ws), 3)
    ordered = sorted(minutes)
    p95 = ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]
    profile.longest_minutes = round(p95, 1)
    sig_min = max(sig_min, 0.1 * med_min, 5.0)
    # Generous on purpose: a heater on a cold morning runs long; what we want
    # to catch is something stuck on (relay, thermostat, element).
    profile.limit_minutes = round(max(2 * p95, med_min + 6 * sig_min, p95 + 60), 1)
    profile.confidence = round(min(1.0, len(done) / 15), 3)
    return profile


def check_cycles(
    cycles: list[Cycle],
    profile: CycleProfile,
    now: datetime,
    thresholds: Thresholds,
    min_confidence: float = 0.75,
    accept_minutes: float | None = None,
) -> list[Finding]:
    """A recently finished cycle much longer than normal, or one running too long."""
    findings: list[Finding] = []
    if profile.confidence < min_confidence or not profile.typical_minutes or not profile.longest_minutes:
        return findings
    for c in cycles:
        if c.ongoing:
            minutes = (now - c.start).total_seconds() / 60
            if profile.limit_minutes and minutes >= profile.limit_minutes:
                findings.append(
                    Finding(
                        key=f"{DETECTOR_RUNNING_LONG}:{c.start.strftime('%Y-%m-%dT%H:%M')}",
                        detector=DETECTOR_RUNNING_LONG,
                        day=c.start.date(),
                        value=round(minutes, 0),
                        expected=round(profile.typical_minutes, 0),
                        unit="min",
                        deviation_pct=round((minutes / profile.typical_minutes - 1) * 100, 0),
                        context={"limit_minutes": profile.limit_minutes, "start": c.start.isoformat()},
                    )
                )
            continue
        if now - c.end > timedelta(hours=24):
            continue
        long_enough = (
            c.minutes >= 1.5 * profile.longest_minutes
            and c.minutes - profile.typical_minutes >= 15
            and (accept_minutes is None or c.minutes > accept_minutes * 1.2)
        )
        if long_enough and c.minutes >= profile.typical_minutes * (1 + thresholds.rel):
            findings.append(
                Finding(
                    key=f"{DETECTOR_CYCLE_LONG}:{c.start.strftime('%Y-%m-%dT%H:%M')}",
                    detector=DETECTOR_CYCLE_LONG,
                    day=c.start.date(),
                    value=round(c.minutes, 0),
                    expected=round(profile.typical_minutes, 0),
                    unit="min",
                    deviation_pct=round((c.minutes / profile.typical_minutes - 1) * 100, 0),
                    context={"energy_kwh": round(c.energy_kwh, 3), "typical_kwh": profile.typical_kwh},
                )
            )
    return findings
