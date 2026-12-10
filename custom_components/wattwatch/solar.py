"""Solar panels: are they producing what the sun allowed?

The production of a day only means something next to the sunlight that fell on
the panels. Here every hour is compared with a reference: the energy the
panels' peak power would give with that irradiance on the panel plane and that
cell temperature. Their ratio is the performance ratio (PR): it hides the
weather, so what is left are the panels themselves.

- Irradiance on the panel plane comes from Open-Meteo (measured history and
  forecast). Without it, a clear-sky model is used and only the best days of
  each fortnight count (the clear ones).
- Only clear days are compared: on cloudy days the irradiance data is too
  rough.

What is watched:
- soiling: since the last cleaning (heavy rain or "I cleaned the panels"), the
  PR slowly goes down; the loss is the drop from the level just after it;
- sudden drop: two clear days in a row well below the weeks before (a faulty
  panel, a new shade, dust brought by the wind);
- string voltage: one panel or bypass diode less shows as a step in the
  voltage of the string (optional sensor);
- stopped: no production at all for 2 hours with the sun up (the inverter
  stopped, a power cut, or the sensor stopped updating);
- new shade: some hours of the day lose much more than the rest, compared
  with the same time last year;
- degradation: the last 12 months against the 12 before (no alert).

Pure functions only; the coordinator fetches the data and keeps the state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from math import acos, atan2, cos, degrees, exp, radians, sin, tan
from statistics import median

DETECTOR_SOILING = "soiling"
DETECTOR_SOLAR_DROP = "solar_drop"
DETECTOR_STRING_VOLTAGE = "string_voltage"
DETECTOR_SOLAR_STOPPED = "solar_stopped"
DETECTOR_SHADE = "shade"
SOLAR_DETECTORS = {
    DETECTOR_SOILING,
    DETECTOR_SOLAR_DROP,
    DETECTOR_STRING_VOLTAGE,
    DETECTOR_SOLAR_STOPPED,
    DETECTOR_SHADE,
}

MODE_WEATHER = "weather"  # irradiance from the weather service
MODE_CLEARSKY = "clearsky"  # clear-sky model only

GAMMA = -0.004  # power temperature coefficient of the panels, per °C
BETA_V = -0.0029  # voltage (at maximum power) temperature coefficient, per °C
NOCT_RISE = 0.03  # cell temperature above the air, °C per W/m² (NOCT ≈ 45 °C)
MIN_POA_HOUR = 100.0  # W/m²: hours with less light are too uncertain to count
MIN_POA_PROFILE = 30.0  # W/m²: enough light to learn the shape of the day (shade at sunrise, sunset)
MIN_REF_SHARE = 0.2  # a day counts when its usable hours make >= 0.2 kWh per kWp
CLEAR_CLOUD_MAX = 30.0  # %, mean cloud cover in the daylight hours of a clear day
CLEAR_SHARE = 0.6  # a clear day gets at least 60% of the clear-sky irradiance
VOLTAGE_POA_MIN = 400.0  # W/m²: hours used for the string voltage
STOP_CLEAR_POA = 250.0  # W/m² of clear-sky light: the sun is well up
STOP_HOURS = 2
STOP_SHARE = 0.005  # kWh per kWp in an hour: nothing at all (even heavy cloud gives more)

FAULT_PCT = {"low": 20.0, "normal": 15.0, "high": 10.0}
SHADE_PCT = {"low": 35.0, "normal": 30.0, "high": 25.0}
DEFAULT_SOILING_PCT = 5.0
DEFAULT_RAIN_MM = 5.0

LEARN_CLEAR_DAYS = 10  # clear days before it trusts what it sees
START_DAYS = 5  # clear days right after a cleaning give the clean level
RECENT_DAYS = 5  # clear days that give the level now
DROP_BASE_DAYS = 21
YEAR_HALF_WINDOW = 15
KEEP_DAYS = 800


# ------------------------------------------------------------------ the sun


def sun_position(when: datetime, lat: float, lon: float) -> tuple[float, float]:
    """Elevation and azimuth of the sun, in degrees (azimuth from north, 90 = east).

    NOAA's approximation: good to a fraction of a degree, plenty here.
    """
    t = when.astimezone(timezone.utc)
    doy = t.timetuple().tm_yday
    hour = t.hour + t.minute / 60 + t.second / 3600
    g = 2 * 3.141592653589793 / 365 * (doy - 1 + (hour - 12) / 24)
    eqtime = 229.18 * (
        0.000075 + 0.001868 * cos(g) - 0.032077 * sin(g) - 0.014615 * cos(2 * g) - 0.040849 * sin(2 * g)
    )
    decl = (
        0.006918
        - 0.399912 * cos(g)
        + 0.070257 * sin(g)
        - 0.006758 * cos(2 * g)
        + 0.000907 * sin(2 * g)
        - 0.002697 * cos(3 * g)
        + 0.00148 * sin(3 * g)
    )
    true_solar_minutes = hour * 60 + eqtime + 4 * lon
    ha = radians(true_solar_minutes / 4 - 180)
    latr = radians(lat)
    cos_zen = sin(latr) * sin(decl) + cos(latr) * cos(decl) * cos(ha)
    zen = acos(max(-1.0, min(1.0, cos_zen)))
    azimuth = degrees(atan2(sin(ha), cos(ha) * sin(latr) - tan(decl) * cos(latr))) + 180
    return 90 - degrees(zen), azimuth % 360


def _clear_sky_poa_at(when: datetime, lat: float, lon: float, tilt: float, azimuth: float) -> float:
    elev, sun_az = sun_position(when, lat, lon)
    if elev <= 0.5:
        return 0.0
    zen = radians(90 - elev)
    cz = cos(zen)
    air_mass = 1 / (cz + 0.50572 * (96.07995 - degrees(zen)) ** -1.6364)
    dni = 1361 * 0.7 ** (air_mass**0.678)  # Meinel
    dhi = 0.1 * dni
    ghi = dni * cz + dhi
    t = radians(tilt)
    cos_aoi = cz * cos(t) + sin(zen) * sin(t) * cos(radians(sun_az - azimuth))
    return max(0.0, dni * max(0.0, cos_aoi) + dhi * (1 + cos(t)) / 2 + ghi * 0.2 * (1 - cos(t)) / 2)


def clear_sky_poa(hour_start: datetime, lat: float, lon: float, tilt: float, azimuth: float) -> float:
    """Mean clear-sky irradiance on the panel plane during one hour (W/m²)."""
    return sum(
        _clear_sky_poa_at(hour_start + timedelta(minutes=m), lat, lon, tilt, azimuth) for m in (7.5, 22.5, 37.5, 52.5)
    ) / 4


def cell_temperature(air: float | None, poa: float) -> float | None:
    return None if air is None else air + NOCT_RISE * poa


def reference_kwh(poa: float, air: float | None, kwp: float) -> float:
    """Energy of one hour at 100% performance: peak power x sunlight, corrected for heat."""
    if poa <= 0:
        return 0.0
    cell = cell_temperature(air, poa)
    factor = 1.0 if cell is None else max(0.5, 1 + GAMMA * (cell - 25))
    return kwp * poa / 1000 * factor


# ------------------------------------------------------------------ days


@dataclass
class HourObs:
    """One hour of one day."""

    actual: float | None  # kWh produced
    poa: float | None  # W/m² on the panel plane (weather service), mean of the hour
    temp: float | None  # air °C
    cloud: float | None  # %
    precip: float | None  # mm
    clear_poa: float = 0.0  # W/m², clear-sky model


Hours = dict[date, list[HourObs | None]]


@dataclass
class SolarDay:
    day: date
    mode: str
    actual: float = 0.0  # kWh, all hours
    reference: float = 0.0  # kWh at 100% performance, all daylight hours
    ratio: float | None = None  # performance ratio on the usable hours
    poa_kwh: float = 0.0  # kWh/m² on the panel plane
    clear_poa_kwh: float = 0.0
    cloud: float | None = None  # mean daylight cloud cover
    rain_mm: float | None = None
    clear: bool = False
    complete: bool = True
    hour_ratio: list[float | None] = field(default_factory=lambda: [None] * 24)
    hour_ref: list[float] = field(default_factory=lambda: [0.0] * 24)


def summarize_day(
    day: date, hours: list[HourObs | None], kwp: float, inverter_kw: float | None = None
) -> SolarDay:
    slots = list(hours) + [None] * (24 - len(hours))
    has_weather = any(h is not None and h.poa is not None and h.clear_poa > 0 for h in slots)
    out = SolarDay(day=day, mode=MODE_WEATHER if has_weather else MODE_CLEARSKY)
    used_act = used_ref = 0.0
    clouds: list[float] = []
    rain: list[float] = []
    for i, h in enumerate(slots[:24]):
        if h is None:
            continue
        if h.precip is not None:
            rain.append(h.precip)
        if h.actual is not None:
            out.actual += h.actual
        if h.clear_poa <= 0:
            continue
        irr = (h.poa or 0.0) if has_weather else h.clear_poa
        out.poa_kwh += irr / 1000
        out.clear_poa_kwh += h.clear_poa / 1000
        ref = reference_kwh(irr, h.temp, kwp)
        out.reference += ref
        out.hour_ref[i] = ref
        if h.actual is None:
            out.complete = False
            continue
        if irr >= 50 and h.cloud is not None:
            clouds.append(h.cloud)
        clipped = bool(inverter_kw) and h.actual >= 0.97 * float(inverter_kw)
        if clipped or ref <= 0 or irr < MIN_POA_PROFILE:
            continue
        out.hour_ratio[i] = h.actual / ref
        if irr < MIN_POA_HOUR:
            continue  # counts for the shape of the day, not for the day's efficiency
        used_act += h.actual
        used_ref += ref
    if used_ref >= MIN_REF_SHARE * kwp:
        out.ratio = used_act / used_ref
    out.cloud = sum(clouds) / len(clouds) if clouds else None
    out.rain_mm = sum(rain) if rain else None
    if out.mode == MODE_WEATHER and out.ratio is not None and out.clear_poa_kwh > 0:
        share = out.poa_kwh / out.clear_poa_kwh
        if out.cloud is not None:
            out.clear = out.cloud <= CLEAR_CLOUD_MAX and share >= CLEAR_SHARE
        else:
            out.clear = share >= 0.75
    return out


def mark_clear_by_envelope(days: dict[date, SolarDay]) -> None:
    """Without weather data, the clear days are the best days of their fortnight."""
    ratios = {d: s.ratio for d, s in days.items() if s.mode == MODE_CLEARSKY and s.ratio is not None}
    for d, r in ratios.items():
        near = sorted(v for k, v in ratios.items() if abs((k - d).days) <= 10)
        if len(near) < 5:
            continue
        p90 = near[min(len(near) - 1, int(round(0.9 * (len(near) - 1))))]
        days[d].clear = r >= 0.9 * p90


# ------------------------------------------------------------------ evaluation


@dataclass
class SolarSettings:
    kwp: float
    sensitivity: str = "low"
    soiling_pct: float = DEFAULT_SOILING_PCT
    rain_mm: float = DEFAULT_RAIN_MM
    fault_pct: float | None = None  # sudden drop; default from the sensitivity
    panels: int | None = None  # panels in the string (for the voltage check)

    @property
    def drop_pct(self) -> float:
        return self.fault_pct or FAULT_PCT.get(self.sensitivity, FAULT_PCT["low"])

    @property
    def shade_pct(self) -> float:
        return SHADE_PCT.get(self.sensitivity, SHADE_PCT["low"])

    @property
    def voltage_pct(self) -> float:
        """One bypass diode of one panel is about 1/(3 x panels) of the string voltage."""
        if self.panels:
            return max(4.0, 100 * 0.6 / (3 * self.panels))
        return 8.0


@dataclass
class SolarMemory:
    """What the coordinator keeps between runs."""

    cleanings: list[date] = field(default_factory=list)  # "I cleaned the panels"
    soiling_accepted: date | None = None  # "It's normal" on the soiling of the interval that started then
    drop_from: date | None = None  # a lower level accepted as the new normal from this day
    voltage_from: date | None = None
    shade_accepted: list[int] = field(default_factory=list)  # hours of the day accepted as shaded
    rain_next_mm: float | None = None  # forecast rain over the next 7 days
    excluded: set[date] = field(default_factory=set)  # paused days


@dataclass
class SolarFinding:
    detector: str
    key: str
    day: date
    value: float
    expected: float
    unit: str
    deviation_pct: float
    context: dict = field(default_factory=dict)


@dataclass
class SolarResult:
    status: str = "learning"  # learning | ok | soiling | fault
    mode: str = MODE_WEATHER
    clear_days: int = 0
    days_of_data: int = 0
    confidence: float = 0.0
    ratio_now: float | None = None  # PR of the last clear days
    ratio_clean: float | None = None  # PR right after the last cleaning
    soiling_pct: float | None = None
    soiling_since: date | None = None  # the last cleaning (rain or by hand)
    soiling_since_rain: bool = False
    recommend_cleaning: bool = False
    rain_next_mm: float | None = None
    drop_pct: float | None = None
    voltage_now: float | None = None
    voltage_ref: float | None = None
    voltage_drop_pct: float | None = None
    shade_hours: list[int] = field(default_factory=list)
    degradation_pct_year: float | None = None
    degradation_days: int = 0  # days of history (two years needed)
    findings: list[SolarFinding] = field(default_factory=list)

    def as_dict(self) -> dict:
        r = lambda v, n=1: None if v is None else round(v, n)  # noqa: E731
        return {
            "status": self.status,
            "mode": self.mode,
            "clear_days": self.clear_days,
            "days_of_data": self.days_of_data,
            "confidence": round(self.confidence * 100),
            "ratio_now": r(None if self.ratio_now is None else self.ratio_now * 100),
            "ratio_clean": r(None if self.ratio_clean is None else self.ratio_clean * 100),
            "soiling_pct": r(self.soiling_pct),
            "soiling_since": self.soiling_since.isoformat() if self.soiling_since else None,
            "soiling_since_rain": self.soiling_since_rain,
            "recommend_cleaning": self.recommend_cleaning,
            "rain_next_mm": r(self.rain_next_mm),
            "drop_pct": r(self.drop_pct),
            "voltage_now": r(self.voltage_now),
            "voltage_ref": r(self.voltage_ref),
            "voltage_drop_pct": r(self.voltage_drop_pct),
            "shade_hours": self.shade_hours,
            "degradation_pct_year": r(self.degradation_pct_year),
            "degradation_days": self.degradation_days,
        }


def _med(values: list[float]) -> float | None:
    return median(values) if values else None


def _clear(days: dict[date, SolarDay], mode: str, excluded: set[date]) -> list[SolarDay]:
    return sorted(
        (s for d, s in days.items() if s.mode == mode and s.clear and s.ratio is not None and d not in excluded),
        key=lambda s: s.day,
    )


def cleaning_events(days: dict[date, SolarDay], memory: SolarMemory, rain_mm: float) -> list[tuple[date, bool]]:
    """(day, by_rain) of every cleaning: heavy rain or by hand."""
    events = {d: True for d, s in days.items() if s.rain_mm is not None and s.rain_mm >= rain_mm}
    for d in memory.cleanings:
        events[d] = False
    return sorted(events.items())


def evaluate(
    days: dict[date, SolarDay],
    today: date,
    settings: SolarSettings,
    memory: SolarMemory,
    voltage: dict[date, float] | None = None,
) -> SolarResult:
    """Everything about the panels as of today (complete days before today only)."""
    days = {d: s for d, s in days.items() if d < today}
    result = SolarResult(days_of_data=len(days), rain_next_mm=memory.rain_next_mm)
    if not days:
        return result
    recent = [s for d, s in days.items() if d >= today - timedelta(days=30)] or list(days.values())
    weather_recent = sum(1 for s in recent if s.mode == MODE_WEATHER)
    result.mode = MODE_WEATHER if weather_recent * 2 >= len(recent) else MODE_CLEARSKY
    if result.mode == MODE_CLEARSKY:
        mark_clear_by_envelope(days)
    clear = _clear(days, result.mode, memory.excluded)
    result.clear_days = len(clear)
    result.confidence = min(1.0, len(clear) / (2 * LEARN_CLEAR_DAYS))
    if len(clear) < LEARN_CLEAR_DAYS:
        return result
    result.status = "ok"

    last = clear[-RECENT_DAYS:]
    result.ratio_now = _med([s.ratio for s in last])

    _soiling(days, clear, today, settings, memory, result)
    _sudden_drop(clear, today, settings, memory, result)
    if voltage:
        _string_voltage(voltage, clear, today, settings, memory, result)
    _shade(clear, today, settings, memory, result)
    _degradation(clear, today, result)
    if any(f.detector in (DETECTOR_SOLAR_DROP, DETECTOR_STRING_VOLTAGE, DETECTOR_SHADE) for f in result.findings):
        result.status = "fault"
    elif result.recommend_cleaning:
        result.status = "soiling"
    return result


def _soiling(
    days: dict[date, SolarDay],
    clear: list[SolarDay],
    today: date,
    settings: SolarSettings,
    memory: SolarMemory,
    result: SolarResult,
) -> None:
    events = [e for e in cleaning_events(days, memory, settings.rain_mm) if e[0] < today]
    since, by_rain = events[-1] if events else (clear[0].day, False)
    result.soiling_since, result.soiling_since_rain = since, by_rain
    interval = [s for s in clear if s.day > since]
    if memory.drop_from:  # a sudden drop accepted as normal: measure from the new level
        interval = [s for s in interval if s.day >= memory.drop_from]
    if len(interval) < START_DAYS + 2:
        return  # just cleaned: nothing to compare yet
    start = interval[:START_DAYS]
    now = interval[START_DAYS:][-RECENT_DAYS:]
    clean = _med([s.ratio for s in start])
    level = _med([s.ratio for s in now])
    if not clean or level is None:
        return
    result.ratio_clean = clean
    loss = max(0.0, (1 - level / clean) * 100)
    result.soiling_pct = loss
    last3 = _med([s.ratio for s in interval[-3:]])
    loss3 = max(0.0, (1 - last3 / clean) * 100) if last3 else 0.0
    rain_soon = memory.rain_next_mm is not None and memory.rain_next_mm >= settings.rain_mm
    dirty = loss >= settings.soiling_pct and loss3 >= settings.soiling_pct
    result.recommend_cleaning = dirty and not rain_soon
    if not result.recommend_cleaning or memory.soiling_accepted == since:
        return
    # one warning per step of the threshold (5%, 10%, ...): again only when clearly worse
    result.findings.append(
        SolarFinding(
            detector=DETECTOR_SOILING,
            key=f"{DETECTOR_SOILING}:{since.isoformat()}:{int(loss // settings.soiling_pct)}",
            day=today,
            value=round(loss, 1),
            expected=round(settings.soiling_pct, 1),
            unit="%",
            deviation_pct=round(loss, 0),
            context={"since": since.isoformat(), "by_rain": by_rain, "rain_next_mm": memory.rain_next_mm},
        )
    )


def _sudden_drop(
    clear: list[SolarDay], today: date, settings: SolarSettings, memory: SolarMemory, result: SolarResult
) -> None:
    if len(clear) < 6:
        return
    a, b = clear[-2], clear[-1]
    if (today - a.day).days > 7:
        return  # old news
    base_from = a.day - timedelta(days=DROP_BASE_DAYS)
    base = [s.ratio for s in clear[:-2] if s.day >= base_from and (memory.drop_from is None or s.day >= memory.drop_from)]
    if len(base) < 4:
        return
    ref = median(base)
    drop_a, drop_b = (1 - a.ratio / ref) * 100, (1 - b.ratio / ref) * 100
    result.drop_pct = max(0.0, (drop_a + drop_b) / 2)
    limit = settings.drop_pct
    if drop_a >= limit and drop_b >= limit and (memory.drop_from is None or a.day > memory.drop_from):
        # the first low day of this run keeps the alert to one per drop
        first = a.day
        for s in reversed(clear[:-2]):
            if (1 - s.ratio / ref) * 100 < limit or (memory.drop_from and s.day <= memory.drop_from):
                break
            first = s.day
        result.findings.append(
            SolarFinding(
                detector=DETECTOR_SOLAR_DROP,
                key=f"{DETECTOR_SOLAR_DROP}:{first.isoformat()}",
                day=first,
                value=round(b.ratio * 100, 0),
                expected=round(ref * 100, 0),
                unit="%",
                deviation_pct=round(-result.drop_pct, 0),
                context={"days": [a.day.isoformat(), b.day.isoformat()]},
            )
        )


def _string_voltage(
    voltage: dict[date, float],
    clear: list[SolarDay],
    today: date,
    settings: SolarSettings,
    memory: SolarMemory,
    result: SolarResult,
) -> None:
    pts = sorted((s.day, voltage[s.day]) for s in clear if s.day in voltage and voltage[s.day] > 0)
    if memory.voltage_from:
        pts = [p for p in pts if p[0] >= memory.voltage_from]
    if len(pts) < 6:
        return
    (da, va), (db, vb) = pts[-2], pts[-1]
    base = [v for d, v in pts[:-2] if d >= da - timedelta(days=30)]
    if len(base) < 4 or (today - da).days > 7:
        result.voltage_now = vb
        return
    ref = median(base)
    result.voltage_now, result.voltage_ref = vb, ref
    drop_a, drop_b = (1 - va / ref) * 100, (1 - vb / ref) * 100
    result.voltage_drop_pct = max(0.0, (drop_a + drop_b) / 2)
    limit = settings.voltage_pct
    if drop_a >= limit and drop_b >= limit:
        per_diode = 100 / (3 * settings.panels) if settings.panels else None
        first = da
        for d, v in reversed(pts[:-2]):
            if (1 - v / ref) * 100 < limit:
                break
            first = d
        result.findings.append(
            SolarFinding(
                detector=DETECTOR_STRING_VOLTAGE,
                key=f"{DETECTOR_STRING_VOLTAGE}:{first.isoformat()}",
                day=first,
                value=round(vb, 0),
                expected=round(ref, 0),
                unit="V",
                deviation_pct=round(-result.voltage_drop_pct, 0),
                context={
                    "diodes": None if not per_diode else max(1, round(result.voltage_drop_pct / per_diode)),
                    "panels": settings.panels,
                },
            )
        )


def _hour_profile(days: list[SolarDay]) -> tuple[list[float | None], list[float]]:
    """Per hour of day: its ratio relative to the whole day's, and its share of the reference."""
    act = [0.0] * 24
    ref = [0.0] * 24
    n = [0] * 24
    total_act = total_ref = 0.0
    for s in days:
        for h in range(24):
            r = s.hour_ratio[h]
            if r is None:
                continue
            act[h] += r * s.hour_ref[h]
            ref[h] += s.hour_ref[h]
            n[h] += 1
        total_act += sum((s.hour_ratio[h] or 0) * s.hour_ref[h] for h in range(24) if s.hour_ratio[h] is not None)
        total_ref += sum(s.hour_ref[h] for h in range(24) if s.hour_ratio[h] is not None)
    if total_ref <= 0:
        return [None] * 24, [0.0] * 24
    day_ratio = total_act / total_ref
    rel = [act[h] / ref[h] / day_ratio if ref[h] > 0 and n[h] >= 4 and day_ratio > 0 else None for h in range(24)]
    share = [ref[h] / total_ref for h in range(24)]
    return rel, share


def _shade(
    clear: list[SolarDay], today: date, settings: SolarSettings, memory: SolarMemory, result: SolarResult
) -> None:
    now = [s for s in clear if s.day >= today - timedelta(days=21)]
    centre = today - timedelta(days=365 + 10)
    before = [s for s in clear if abs((s.day - centre).days) <= YEAR_HALF_WINDOW]
    if len(now) < 5 or len(before) < 5:
        return
    rel_now, share = _hour_profile(now)
    rel_before, _ = _hour_profile(before)
    limit = settings.shade_pct
    hours = [
        h
        for h in range(24)
        if rel_now[h] is not None
        and rel_before[h] is not None
        and rel_before[h] > 0
        and (1 - rel_now[h] / rel_before[h]) * 100 >= limit
        and share[h] >= 0.03
        and h not in memory.shade_accepted
    ]
    result.shade_hours = hours
    if not hours or sum(share[h] for h in hours) < 0.08:
        return
    loss = sum(share[h] * (1 - rel_now[h] / rel_before[h]) for h in hours) * 100
    result.findings.append(
        SolarFinding(
            detector=DETECTOR_SHADE,
            key=f"{DETECTOR_SHADE}:{'-'.join(str(h) for h in hours)}",
            day=today,
            value=round(loss, 0),
            expected=0.0,
            unit="%",
            deviation_pct=round(-loss, 0),
            context={"hours": hours},
        )
    )


def _degradation(clear: list[SolarDay], today: date, result: SolarResult) -> None:
    first = clear[0].day
    result.degradation_days = (today - first).days
    year1 = [s.ratio for s in clear if today - timedelta(days=365) <= s.day < today]
    year0 = [s.ratio for s in clear if today - timedelta(days=730) <= s.day < today - timedelta(days=365)]
    months1 = {s.day.month for s in clear if today - timedelta(days=365) <= s.day < today}
    months0 = {s.day.month for s in clear if today - timedelta(days=730) <= s.day < today - timedelta(days=365)}
    if len(year1) < 40 or len(year0) < 40 or len(months1) < 10 or len(months0) < 10:
        return
    result.degradation_pct_year = (median(year1) / median(year0) - 1) * 100


def daily_voltage(hours: Hours, volts: dict[tuple[date, int], float], kwp: float) -> dict[date, float]:
    """String voltage per day, in good light only, brought back to 25 °C (the voltage drops with heat)."""
    out: dict[date, float] = {}
    for d, slots in hours.items():
        vals = []
        for h, obs in enumerate(slots):
            v = volts.get((d, h))
            if obs is None or v is None or v <= 0 or obs.actual is None or obs.actual < 0.1 * kwp:
                continue
            irr = obs.poa if obs.poa is not None else obs.clear_poa
            if irr < VOLTAGE_POA_MIN:
                continue
            cell = cell_temperature(obs.temp, irr)
            vals.append(v if cell is None else v / (1 + BETA_V * (cell - 25)))
        if len(vals) >= 2:
            out[d] = median(vals)
    return out


def hour_shape(days: dict[date, SolarDay], center: date, today: date, half: int = YEAR_HALF_WINDOW) -> list[float | None]:
    """How each hour of the day does against the whole day, on the sunny days around a day.

    Shade at a given hour (a building in the afternoon) makes that hour do worse
    than the day's average and the others better; this is that pattern, learned
    from the sunny days within two weeks (a month when there are few).
    """
    for span in (half, 2 * half):
        near = [
            s
            for d, s in days.items()
            if s.clear and s.ratio is not None and d < today and d != center and abs((d - center).days) <= span
        ]
        if len(near) >= 4:
            rel, _ = _hour_profile(near)
            return rel
    return [None] * 24


def clean_level(days: dict[date, SolarDay], center: date, today: date, half: int = YEAR_HALF_WINDOW) -> float | None:
    """Efficiency of clean panels around a past day: the best quarter of the sunny days near it."""
    for span in (half, 2 * half, 4 * half):
        ratios = sorted(
            s.ratio
            for d, s in days.items()
            if s.clear and s.ratio is not None and d < today and d != center and abs((d - center).days) <= span
        )
        if len(ratios) >= 3:
            return ratios[min(len(ratios) - 1, int(round(0.75 * (len(ratios) - 1))))]
    return None


def hour_rows(
    slots: list[HourObs | None],
    kwp: float,
    level: float | None,
    shape: list[float | None],
    done_before: int = 24,
    weather: bool = True,
) -> list[dict]:
    """One day hour by hour: production and what clean panels would have made."""
    rows = []
    for h, o in enumerate(slots[:24]):
        if o is None or o.clear_poa <= 0:
            continue
        irr = o.poa if weather else o.clear_poa
        expected = None
        if level and irr is not None:
            expected = round(reference_kwh(irr, o.temp, kwp) * level * (shape[h] or 1.0), 3)
        rows.append(
            {
                "hour": h,
                "actual": round(o.actual, 3) if o.actual is not None and h < done_before else None,
                "expected": expected,
                "sun": None if irr is None else round(irr),
                "cloud": None if o.cloud is None else round(o.cloud),
                "rain": None if o.precip is None else round(o.precip, 1),
            }
        )
    return rows


# ------------------------------------------------------------------ stopped (hourly)


def stopped_hours(last_hours: list[HourObs | None], kwp: float) -> int:
    """Consecutive last complete hours with the sun well up and nothing produced."""
    count = 0
    for h in reversed(last_hours):
        if h is None or h.actual is None or h.clear_poa < STOP_CLEAR_POA:
            break
        if h.poa is not None and h.poa < 30:
            break  # really dark (storm, snow): no light to produce with
        if h.actual > STOP_SHARE * kwp:
            break
        count += 1
    return count


# ------------------------------------------------------------------ history for the page


def daily_series(days: dict[date, SolarDay], today: date, ratio_clean: float | None, n: int = 30) -> list[dict]:
    """Last n days: production, what clean panels would have given, and the day's PR."""
    out = []
    for i in range(n, 0, -1):
        d = today - timedelta(days=i)
        s = days.get(d)
        if s is None:
            out.append({"day": d.isoformat(), "actual": None, "expected": None, "ratio": None, "clear": False})
            continue
        out.append(
            {
                "day": d.isoformat(),
                "actual": round(s.actual, 2),
                "expected": round(s.reference * ratio_clean, 2) if ratio_clean else None,
                "ratio": None if s.ratio is None else round(s.ratio * 100, 1),
                "clear": s.clear,
                "rain": None if s.rain_mm is None else round(s.rain_mm, 1),
            }
        )
    return out


def monthly_series(days: dict[date, SolarDay], today: date, months: int = 12) -> list[dict]:
    """Production per month with the same month a year before, and the sunlight of each."""
    prod: dict[tuple[int, int], float] = {}
    sun: dict[tuple[int, int], float] = {}
    ratios: dict[tuple[int, int], list[float]] = {}
    count: dict[tuple[int, int], int] = {}
    for d, s in days.items():
        k = (d.year, d.month)
        prod[k] = prod.get(k, 0.0) + s.actual
        sun[k] = sun.get(k, 0.0) + s.poa_kwh
        count[k] = count.get(k, 0) + 1
        if s.clear and s.ratio is not None:
            ratios.setdefault(k, []).append(s.ratio)
    keys = []
    y, m = today.year, today.month
    for _ in range(months):
        keys.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12

    def val(k: tuple[int, int], src: dict, digits: int = 1) -> float | None:
        return round(src[k], digits) if k in src and count.get(k, 0) >= 3 else None

    out = []
    for y, m in reversed(keys):
        k, p = (y, m), (y - 1, m)
        rk = ratios.get(k)
        rp = ratios.get(p)
        out.append(
            {
                "month": f"{y:04d}-{m:02d}",
                "actual": val(k, prod),
                "previous_year": val(p, prod),
                "sun": val(k, sun),
                "sun_previous_year": val(p, sun),
                "ratio": round(median(rk) * 100, 1) if rk and len(rk) >= 3 else None,
                "ratio_previous_year": round(median(rp) * 100, 1) if rp and len(rp) >= 3 else None,
                "days": count.get(k, 0),
            }
        )
    return out


def yearly_series(days: dict[date, SolarDay]) -> list[dict]:
    by_year: dict[int, list[float]] = {}
    for d, s in days.items():
        by_year.setdefault(d.year, [0.0, 0.0, 0])  # type: ignore[list-item]
        by_year[d.year][0] += s.actual
        by_year[d.year][1] += s.poa_kwh
        by_year[d.year][2] += 1
    return [
        {"year": y, "actual": round(v[0], 0), "sun": round(v[1], 0), "days": int(v[2])} for y, v in sorted(by_year.items())
    ]


def hourly_loss(
    hours: Hours, since: date, today: date, soiling_pct: float, prices: dict[datetime, float] | None, kwp: float
) -> tuple[float, float | None]:
    """kWh (and money) lost to soiling in the last 30 days.

    The dirt builds up from the cleaning to today, so the loss grows linearly
    from 0 to its present value; each hour is valued at that hour's price.
    """
    if soiling_pct <= 0:
        return 0.0, 0.0 if prices else None
    start = max(since, today - timedelta(days=30))
    span = max(1, (today - since).days)
    kwh = 0.0
    money = 0.0
    priced = False
    for d, slots in hours.items():
        if not start <= d < today:
            continue
        s = soiling_pct / 100 * (d - since).days / span
        if s <= 0 or s >= 0.9:
            continue
        for h, obs in enumerate(slots):
            if obs is None or obs.actual is None or obs.actual <= 0:
                continue
            lost = obs.actual * s / (1 - s)
            kwh += lost
            if prices:
                price = prices.get(datetime(d.year, d.month, d.day, h))
                if price is not None:
                    money += lost * price
                    priced = True
    return kwh, (money if priced else None)
