"""Energy dashboard source parsing."""


def test_energy_home_sources() -> None:
    from custom_components.wattwatch.coordinator import energy_home_sources

    prefs = {
        "energy_sources": [
            {"type": "grid", "stat_energy_from": "sensor.a", "stat_energy_to": "sensor.b"},
            {"type": "grid", "flow_from": [{"stat_energy_from": "sensor.c"}], "flow_to": [{"stat_energy_to": "sensor.d"}]},
            {"type": "solar", "stat_energy_from": "sensor.pv"},
            {"type": "battery", "stat_energy_from": "sensor.bat_out", "stat_energy_to": "sensor.bat_in"},
        ]
    }
    assert energy_home_sources(prefs) == {
        "sensor.a": 1, "sensor.b": -1, "sensor.c": 1, "sensor.d": -1,
        "sensor.pv": 1, "sensor.bat_out": 1, "sensor.bat_in": -1,
    }


def test_occupancy_by_hour_counts_people_home():
    from datetime import datetime, timezone

    from homeassistant.core import State

    from custom_components.wattwatch.coordinator import occupancy_by_hour

    start = datetime(2026, 1, 10, 0, 0, tzinfo=timezone.utc)
    end = datetime(2026, 1, 10, 6, 0, tzinfo=timezone.utc)
    a = State("person.a", "home", last_changed=start)
    result = {
        "person.a": [a, {"state": "not_home", "last_changed": "2026-01-10T02:30:00+00:00"}],
        "person.b": [State("person.b", "home", last_changed=start)],
    }
    occ = occupancy_by_hour(result, ["person.a", "person.b"], start, end)
    day = next(iter(occ.values()))
    assert day[0] == 2.0 and day[2] == 1.5 and day[3] == 1.0


def test_holiday_days_from_events():
    from datetime import date, datetime

    from homeassistant.util import dt as dt_util

    from custom_components.wattwatch.coordinator import holiday_days

    now = datetime(2026, 9, 3, 12, tzinfo=dt_util.DEFAULT_TIME_ZONE)
    events = [
        {"summary": "Férias", "start": "2026-09-02", "end": "2026-09-05"},  # all day, 2..4
        {"summary": "ferias curtas", "start": "2026-08-10T18:00:00+00:00", "end": "2026-08-12T00:00:00+00:00"},
        {"summary": "Jantar", "start": "2026-09-03", "end": "2026-09-04"},
    ]
    days, on_now = holiday_days(events, "FÉRIAS", now)
    assert on_now
    assert {date(2026, 9, 2), date(2026, 9, 3), date(2026, 9, 4)} <= days
    assert date(2026, 9, 5) not in days
    assert date(2026, 8, 10) in days and date(2026, 8, 11) in days
    assert holiday_days(events, "", now) == (set(), False)
    assert holiday_days(events, "Férias", datetime(2026, 9, 5, 9, tzinfo=dt_util.DEFAULT_TIME_ZONE))[1] is False
