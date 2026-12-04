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
