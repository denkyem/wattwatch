"""Tests for the solar panels analysis (pure functions)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import random

from custom_components.wattwatch.engine import Finding
from custom_components.wattwatch.messages import format_message
from custom_components.wattwatch.solar import (
    DETECTOR_SHADE,
    DETECTOR_SOILING,
    DETECTOR_SOLAR_DROP,
    DETECTOR_SOLAR_STOPPED,
    DETECTOR_STRING_VOLTAGE,
    HourObs,
    SolarMemory,
    SolarSettings,
    clean_level,
    clear_sky_poa,
    daily_series,
    evaluate,
    hour_rows,
    hour_shape,
    hourly_loss,
    monthly_series,
    reference_kwh,
    stopped_hours,
    summarize_day,
    sun_position,
)
from custom_components.wattwatch.solar_monitor import _ranges, om_azimuth, parse_open_meteo

LAT, LON, TILT, AZ, KWP = 38.72, -9.14, 30.0, 160.0, 2.4
TODAY = date(2026, 12, 9)


def make_day(
    d: date,
    pr: float = 0.85,
    cloudy: bool = False,
    rain: float = 0.0,
    hour_factor: dict[int, float] | None = None,
    rnd: random.Random | None = None,
) -> list[HourObs]:
    """One day of hours (UTC = local here): weather irradiance and what the panels made."""
    rnd = rnd or random.Random(d.toordinal())
    slots = []
    for h in range(24):
        start = datetime(d.year, d.month, d.day, h, tzinfo=timezone.utc)
        cs = clear_sky_poa(start, LAT, LON, TILT, AZ)
        poa = cs * (0.35 if cloudy else 1.0) * (1 + rnd.uniform(-0.03, 0.03))
        temp = 15.0
        actual = reference_kwh(poa, temp, KWP) * pr * (hour_factor or {}).get(h, 1.0)
        slots.append(
            HourObs(
                actual=actual,
                poa=poa if cs > 0 else 0.0,
                temp=temp,
                cloud=80.0 if cloudy else 5.0,
                precip=rain / 24,
                clear_poa=cs,
            )
        )
    return slots


def make_days(n: int, end: date = TODAY, pr=lambda d: 0.85, rain=lambda d: 0.0, cloudy=lambda d: False, **kw):
    days = {}
    hours = {}
    for i in range(n, 0, -1):
        d = end - timedelta(days=i)
        slots = make_day(d, pr=pr(d), cloudy=cloudy(d), rain=rain(d), **kw)
        hours[d] = slots
        days[d] = summarize_day(d, slots, KWP)
    return days, hours


def settings(**kw) -> SolarSettings:
    return SolarSettings(kwp=KWP, **kw)


def test_sun_position_and_clear_sky():
    elev, az = sun_position(datetime(2026, 6, 21, 12, 37, tzinfo=timezone.utc), LAT, LON)
    assert 73 < elev < 76 and 170 < az < 190
    elev, _ = sun_position(datetime(2026, 6, 21, 0, 0, tzinfo=timezone.utc), LAT, LON)
    assert elev < 0
    noon = clear_sky_poa(datetime(2026, 6, 21, 12, tzinfo=timezone.utc), LAT, LON, TILT, AZ)
    night = clear_sky_poa(datetime(2026, 6, 21, 1, tzinfo=timezone.utc), LAT, LON, TILT, AZ)
    assert 850 < noon < 1150 and night == 0


def test_hot_panels_produce_less():
    assert reference_kwh(800, 35, 1) < reference_kwh(800, 5, 1)
    assert reference_kwh(0, 20, 1) == 0


def test_day_ratio_and_clear_flag():
    d = date(2026, 7, 1)
    sunny = summarize_day(d, make_day(d, pr=0.8), KWP)
    assert sunny.clear and abs(sunny.ratio - 0.8) < 0.01
    cloudy = summarize_day(d, make_day(d, pr=0.8, cloudy=True), KWP)
    assert not cloudy.clear
    assert sunny.actual > cloudy.actual


def test_clipped_hours_are_left_out():
    d = date(2026, 7, 1)
    slots = make_day(d, pr=0.85)
    for s in slots:
        if s.actual and s.actual > 1.5:
            s.actual = 1.5  # a 1.5 kW inverter at its limit
    day = summarize_day(d, slots, KWP, inverter_kw=1.5)
    assert abs(day.ratio - 0.85) < 0.01


def test_learning_without_enough_clear_days():
    days, _ = make_days(6)
    result = evaluate(days, TODAY, settings(), SolarMemory())
    assert result.status == "learning" and not result.findings


def test_steady_panels_are_fine():
    days, _ = make_days(60, rain=lambda d: 10.0 if d == TODAY - timedelta(days=50) else 0.0)
    result = evaluate(days, TODAY, settings(), SolarMemory())
    assert result.status == "ok"
    assert result.soiling_pct is not None and result.soiling_pct < 1
    assert not result.findings
    assert abs(result.ratio_now - 0.85) < 0.01


def soiled(since: date, per_day: float = 0.0025):
    return lambda d: 0.85 * (1 - per_day * max(0, (d - since).days))


def test_soiling_builds_up_after_rain_and_is_reported():
    rain_day = TODAY - timedelta(days=45)
    days, _ = make_days(70, pr=soiled(rain_day), rain=lambda d: 12.0 if d == rain_day else 0.0)
    result = evaluate(days, TODAY, settings(), SolarMemory(rain_next_mm=0.0))
    assert result.soiling_since == rain_day and result.soiling_since_rain
    assert 7 < result.soiling_pct < 12
    assert result.recommend_cleaning and result.status == "soiling"
    found = [f for f in result.findings if f.detector == DETECTOR_SOILING]
    assert len(found) == 1 and found[0].context["by_rain"]


def test_no_cleaning_advice_when_rain_is_coming():
    rain_day = TODAY - timedelta(days=45)
    days, _ = make_days(70, pr=soiled(rain_day), rain=lambda d: 12.0 if d == rain_day else 0.0)
    result = evaluate(days, TODAY, settings(), SolarMemory(rain_next_mm=20.0))
    assert result.soiling_pct > 5
    assert not result.recommend_cleaning and not result.findings


def test_cleaning_by_hand_starts_from_zero():
    rain_day = TODAY - timedelta(days=45)
    cleaned = TODAY - timedelta(days=12)

    def pr(d):
        start = cleaned if d > cleaned else rain_day
        return soiled(start)(d)

    days, _ = make_days(70, pr=pr, rain=lambda d: 12.0 if d == rain_day else 0.0)
    result = evaluate(days, TODAY, settings(), SolarMemory(cleanings=[cleaned], rain_next_mm=0.0))
    assert result.soiling_since == cleaned and not result.soiling_since_rain
    assert result.soiling_pct < 4
    assert not result.findings


def test_its_normal_on_soiling_keeps_quiet_for_that_interval():
    rain_day = TODAY - timedelta(days=45)
    days, _ = make_days(70, pr=soiled(rain_day), rain=lambda d: 12.0 if d == rain_day else 0.0)
    result = evaluate(days, TODAY, settings(), SolarMemory(soiling_accepted=rain_day, rain_next_mm=0.0))
    assert result.soiling_pct > 5 and not result.findings


def test_sudden_drop_needs_two_sunny_days():
    one = TODAY - timedelta(days=1)
    days, _ = make_days(40, pr=lambda d: 0.6 if d >= one else 0.85)
    assert not [f for f in evaluate(days, TODAY, settings(), SolarMemory()).findings if f.detector == DETECTOR_SOLAR_DROP]
    two = TODAY - timedelta(days=2)
    days, _ = make_days(40, pr=lambda d: 0.6 if d >= two else 0.85)
    result = evaluate(days, TODAY, settings(), SolarMemory())
    drops = [f for f in result.findings if f.detector == DETECTOR_SOLAR_DROP]
    assert len(drops) == 1 and drops[0].day == two and result.status == "fault"
    assert 25 < result.drop_pct < 35
    # accepted as the new normal
    result = evaluate(days, TODAY, settings(), SolarMemory(drop_from=two))
    assert not [f for f in result.findings if f.detector == DETECTOR_SOLAR_DROP]


def test_drop_alert_keeps_its_key_while_it_lasts():
    start = TODAY - timedelta(days=4)
    days, _ = make_days(40, pr=lambda d: 0.6 if d >= start else 0.85)
    keys = set()
    for later in (TODAY - timedelta(days=1), TODAY):
        result = evaluate(days, later, settings(), SolarMemory())
        keys |= {f.key for f in result.findings if f.detector == DETECTOR_SOLAR_DROP}
    assert keys == {f"{DETECTOR_SOLAR_DROP}:{start.isoformat()}"}


def test_string_voltage_step():
    days, _ = make_days(40)
    volts = {d: 170.0 for d in days}
    for d in (TODAY - timedelta(days=2), TODAY - timedelta(days=1)):
        volts[d] = 156.0  # one bypass diode of 4 panels: -1/12
    result = evaluate(days, TODAY, settings(panels=4), SolarMemory(), voltage=volts)
    found = [f for f in result.findings if f.detector == DETECTOR_STRING_VOLTAGE]
    assert len(found) == 1 and found[0].context["diodes"] == 1
    assert abs(result.voltage_ref - 170) < 0.1
    steady = evaluate(days, TODAY, settings(panels=4), SolarMemory(), voltage={d: 170.0 for d in days})
    assert not [f for f in steady.findings if f.detector == DETECTOR_STRING_VOLTAGE]


def test_new_shade_in_the_morning_against_last_year():
    shade_from = TODAY - timedelta(days=60)
    days, _ = make_days(420)
    shaded, _ = make_days(60, hour_factor={8: 0.4, 9: 0.5})
    days.update(shaded)
    result = evaluate(days, TODAY, settings(), SolarMemory())
    found = [f for f in result.findings if f.detector == DETECTOR_SHADE]
    assert found and set(found[0].context["hours"]) <= {7, 8, 9, 10} and 8 in found[0].context["hours"]
    accepted = evaluate(days, TODAY, settings(), SolarMemory(shade_accepted=found[0].context["hours"]))
    assert not [f for f in accepted.findings if f.detector == DETECTOR_SHADE]
    assert shade_from < TODAY


def test_degradation_needs_two_years():
    days, _ = make_days(300)
    assert evaluate(days, TODAY, settings(), SolarMemory()).degradation_pct_year is None
    days, _ = make_days(740, pr=lambda d: 0.85 if d < TODAY - timedelta(days=365) else 0.833)
    result = evaluate(days, TODAY, settings(), SolarMemory())
    assert -3 < result.degradation_pct_year < -1


def test_stopped_with_the_sun_up():
    d = date(2026, 7, 1)
    slots = make_day(d)
    noon = slots[9:14]
    for s in noon[-3:]:
        s.actual = 0.0
    assert stopped_hours(noon, KWP) == 3
    night = make_day(d)[0:4]
    for s in night:
        s.actual = 0.0
    assert stopped_hours(night, KWP) == 0
    storm = make_day(d, cloudy=True)[10:13]
    for s in storm:
        s.actual = 0.05  # heavy cloud still gives a little
    assert stopped_hours(storm, KWP) == 0


def test_lost_energy_and_money():
    since = TODAY - timedelta(days=20)
    _, hours = make_days(25)
    prices = {}
    for d in hours:
        for h in range(24):
            prices[datetime(d.year, d.month, d.day, h)] = 0.2 if 8 <= h < 22 else 0.1
    kwh, money = hourly_loss(hours, since, TODAY, 10.0, prices, KWP)
    assert kwh > 0 and money is not None and 0.1 * kwh < money < 0.2 * kwh
    kwh2, money2 = hourly_loss(hours, since, TODAY, 10.0, None, KWP)
    assert abs(kwh - kwh2) < 1e-9 and money2 is None


def test_series_for_the_page():
    days, _ = make_days(400)
    series = daily_series(days, TODAY, 0.85)
    assert len(series) == 30 and series[-1]["expected"] and abs(series[-1]["actual"] - series[-1]["expected"]) < 0.5
    months = monthly_series(days, TODAY)
    assert len(months) == 12 and months[-2]["previous_year"] is not None and months[-2]["ratio"] is not None


def test_clean_line_follows_the_afternoon_shade_hour_by_hour():
    shade = {14: 0.3, 15: 0.4}
    days, hours = make_days(40, hour_factor=shade)
    day = TODAY - timedelta(days=3)
    level = clean_level(days, day, TODAY)
    assert level is not None and 0.6 < level < 0.95
    shape = hour_shape(days, day, TODAY)
    assert shape[14] is not None and shape[14] < 0.5 and shape[10] > 1.0
    rows = hour_rows(hours[day], KWP, level, shape)
    by = {r["hour"]: r for r in rows}
    for h in (10, 12, 14, 15):
        assert abs(by[h]["expected"] - by[h]["actual"]) <= 0.1 * by[h]["actual"] + 0.02, (h, by[h])
    assert abs(sum(r["expected"] or 0 for r in rows) - sum(r["actual"] or 0 for r in rows)) < 0.05 * sum(
        r["actual"] or 0 for r in rows
    )
    # without the hour profile the line would overshoot the shaded hours
    flat = hour_rows(hours[day], KWP, level, [None] * 24)
    assert {r["hour"]: r for r in flat}[14]["expected"] > 2 * by[14]["actual"]
    # today: only the hours already gone have a production bar
    partial = hour_rows(hours[day], KWP, level, shape, done_before=12)
    assert all(r["actual"] is None for r in partial if r["hour"] >= 12)
    assert any(r["actual"] for r in partial if r["hour"] < 12)


def test_open_meteo_parsing_and_azimuth():
    assert om_azimuth(180) == 0 and om_azimuth(135) == -45 and om_azimuth(90) == -90 and om_azimuth(270) == 90
    base = int(datetime(2026, 7, 1, 10, tzinfo=timezone.utc).timestamp())
    payload = {
        "hourly": {
            "time": [base, base + 3600],
            "global_tilted_irradiance": [500, 600],
            "temperature_2m": [20, 22],
            "cloud_cover": [10, 30],
            "precipitation": [0, 1.5],
        }
    }
    parsed = parse_open_meteo(payload)
    slots = parsed["2026-07-01"]
    assert slots[10] == [600.0, 21.0, 20, 1.5]  # the hour 10-11 ends at 11:00
    assert slots[9][0] == 500.0
    assert _ranges([date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 5)], 370) == [
        (date(2026, 1, 1), date(2026, 1, 2)),
        (date(2026, 1, 5), date(2026, 1, 5)),
    ]


def test_messages():
    cases = [
        Finding("k", DETECTOR_SOILING, TODAY, 8.0, 5.0, "%", 8.0, context={"since": "2026-10-20", "by_rain": True, "lost_kwh": 12.3, "lost_money": 2.1, "currency": "EUR"}),
        Finding("k", DETECTOR_SOLAR_DROP, TODAY, 62.0, 85.0, "%", -27.0),
        Finding("k", DETECTOR_STRING_VOLTAGE, TODAY, 156.0, 170.0, "V", -8.0, context={"diodes": 1, "panels": 4}),
        Finding("k", DETECTOR_SOLAR_STOPPED, TODAY, 0.0, 1.8, "kWh", -100.0, hours=2),
        Finding("k", DETECTOR_SHADE, TODAY, 6.0, 0.0, "%", -6.0, context={"hours": [8, 9]}),
    ]
    for f in cases:
        pt = format_message("Painéis", f, "pt")
        en = format_message("Panels", f, "en")
        assert pt and en and pt != en
    assert "20 out" in format_message("x", cases[0], "pt") and "2,10 €" in format_message("x", cases[0], "pt")
    assert "1 de 12" in format_message("x", cases[2], "pt")
    assert "8h–10h" in format_message("x", cases[4], "pt")
