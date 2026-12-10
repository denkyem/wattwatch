"""Integration tests with a real recorder."""

from __future__ import annotations

from datetime import timedelta
import random

import pytest

from homeassistant.components.recorder.models import StatisticMeanType, StatisticData, StatisticMetaData
from homeassistant.components.recorder.statistics import async_import_statistics
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import EnergyConverter

from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import async_wait_recording_done

from custom_components.wattwatch.const import DOMAIN

@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock, enable_custom_integrations):
    yield


PROFILE = [0.15, 0.12, 0.12, 0.12, 0.12, 0.13, 0.2, 0.5, 0.6, 0.4, 0.3, 0.3,
           0.5, 0.4, 0.3, 0.3, 0.4, 0.6, 0.9, 1.0, 0.8, 0.6, 0.4, 0.2]


async def _import(hass: HomeAssistant, stat_id: str, days: int, extra=None) -> None:
    rnd = random.Random(3)
    end = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(days=days)
    rows, total, t = [], 0.0, start
    while t < end:
        local = dt_util.as_local(t)
        kwh = PROFILE[local.hour] * (1 + rnd.uniform(-0.1, 0.1))
        if extra:
            kwh = extra(t, kwh)
        total += kwh
        rows.append(StatisticData(start=t, state=total, sum=total))
        t += timedelta(hours=1)
    meta = StatisticMetaData(
        has_sum=True,
        mean_type=StatisticMeanType.NONE,
        name=None,
        source="recorder",
        statistic_id=stat_id,
        unit_of_measurement="kWh",
        unit_class=EnergyConverter.UNIT_CLASS,
    )
    async_import_statistics(hass, meta, rows)
    await async_wait_recording_done(hass)


async def test_config_flow_entities(recorder_mock, hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "entities"})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Flat", "energy_entities": [], "exclude_entities": [], "sensitivity": "low"},
    )
    assert result["errors"] == {"base": "no_source"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Flat", "energy_entities": ["sensor.flat_energy"], "sensitivity": "low"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["energy_entities"] == ["sensor.flat_energy"]


async def test_monitor_learns_and_reports(recorder_mock, hass: HomeAssistant) -> None:
    await _import(hass, "sensor.house_energy", 50)
    events = []
    hass.bus.async_listen("wattwatch_anomaly", lambda e: events.append(e))
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Casa",
        data={"source": "entities", "name": "Casa", "energy_entities": ["sensor.house_energy"], "sensitivity": "low"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    states = {s.entity_id: s for s in hass.states.async_all() if "casa" in s.entity_id}
    status = next(s for e, s in states.items() if e.startswith("sensor.") and e.endswith("estado") or e.endswith("status"))
    assert status.state in ("monitoring", "learning")
    assert status.attributes["hours_of_data"] > 1000
    conf = next(s for e, s in states.items() if "confidence" in e or "confianca" in e)
    assert float(conf.state) == 100
    base = next(s for e, s in states.items() if "base" in e)
    assert 100 < float(base.state) < 160
    anomaly = next(s for e, s in states.items() if e.startswith("binary_sensor."))
    assert anomaly.state == "off"
    assert events == []


async def test_config_flow_cycles_needs_power(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "entities"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Termo", "kind": "cycles", "energy_entities": ["sensor.termo_energy"], "sensitivity": "low"},
    )
    assert result["errors"] == {"base": "cycles_need_power"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Termo",
            "kind": "cycles",
            "energy_entities": ["sensor.termo_energy"],
            "power_entity": "sensor.termo_power",
            "sensitivity": "low",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["kind"] == "cycles"
    assert result["data"]["power_entity"] == "sensor.termo_power"


async def test_cycles_monitor_sets_up_without_power_history(hass: HomeAssistant) -> None:
    await _import(hass, "sensor.termo_energy", 50)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Termo",
        data={
            "source": "entities",
            "name": "Termo",
            "kind": "cycles",
            "energy_entities": ["sensor.termo_energy"],
            "power_entity": "sensor.termo_power",
            "sensitivity": "low",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    hass.states.async_set("sensor.termo_power", "1500")
    await hass.async_block_till_done()
    assert entry.runtime_data.cycle_profile is None


async def test_options_flow_advanced_limits(hass: HomeAssistant) -> None:
    await _import(hass, "sensor.house_energy", 50)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Casa",
        data={"source": "entities", "name": "Casa", "kind": "total", "energy_entities": ["sensor.house_energy"], "sensitivity": "low"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "init"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"name": "Casa", "kind": "total", "energy_entities": ["sensor.house_energy"], "sensitivity": "low"}
    )
    assert result["step_id"] == "advanced"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"away_extra_w": 800})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["away_extra_w"] == 800
    assert "home_extra_w" not in result["data"]
    await hass.async_block_till_done()
    assert entry.runtime_data.overrides().away_extra_w == 800


async def test_websocket_panel_commands(recorder_mock, hass: HomeAssistant, hass_ws_client) -> None:
    await _import(hass, "sensor.house_energy", 50)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Casa",
        data={"source": "entities", "name": "Casa", "energy_entities": ["sensor.house_energy"]},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "wattwatch/monitors"})
    msg = await client.receive_json()
    assert msg["success"]
    monitors = msg["result"]["monitors"]
    assert [m["name"] for m in monitors] == ["Casa"]
    assert monitors[0]["kind"] == "total"

    await client.send_json_auto_id({"type": "wattwatch/detail", "entry_id": entry.entry_id})
    msg = await client.receive_json()
    assert msg["success"]
    detail = msg["result"]
    assert len(detail["charts"]["today"]) == 24
    assert len(detail["charts"]["days"]) == 14
    assert detail["charts"]["nights"]
    assert detail["sources"][0]["id"] == "sensor.house_energy"
    assert detail["reference_days"] > 10

    await client.send_json_auto_id({"type": "wattwatch/detail", "entry_id": "nope"})
    msg = await client.receive_json()
    assert not msg["success"]

    await client.send_json_auto_id({"type": "wattwatch/action", "entry_id": entry.entry_id, "action": "snooze"})
    msg = await client.receive_json()
    assert msg["success"] and msg["result"]["snoozed_until"]

    await client.send_json_auto_id({"type": "wattwatch/alerts"})
    msg = await client.receive_json()
    assert msg["success"] and msg["result"]["alerts"] == []


def _fake_calendar(hass: HomeAssistant, events: list[dict]) -> list[dict]:
    from homeassistant.core import ServiceCall, SupportsResponse

    calls: list[dict] = []

    async def get_events(call: ServiceCall):
        ids = call.data["entity_id"]
        ids = [ids] if isinstance(ids, str) else list(ids)
        calls.append({**call.data, "entity_id": ids})
        return {eid: {"events": events} for eid in ids}

    hass.services.async_register("calendar", "get_events", get_events, supports_response=SupportsResponse.ONLY)
    return calls


async def test_holiday_calendar(recorder_mock, hass: HomeAssistant) -> None:
    await _import(hass, "sensor.house_energy", 50)
    today = dt_util.now().date()
    calls = _fake_calendar(
        hass,
        [
            {"summary": "FERIAS at the beach", "start": (today - timedelta(days=2)).isoformat(), "end": (today + timedelta(days=3)).isoformat()},
            {"summary": "Dentist", "start": (today - timedelta(days=10)).isoformat(), "end": (today - timedelta(days=9)).isoformat()},
        ],
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Casa",
        data={
            "source": "entities",
            "name": "Casa",
            "kind": "total",
            "energy_entities": ["sensor.house_energy"],
            "sensitivity": "low",
            "holiday_calendar": "calendar.family",
            "holiday_keyword": "Férias",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert calls and calls[0]["entity_id"] == ["calendar.family"]
    assert coordinator.on_holiday
    assert coordinator.holidays == {today - timedelta(days=i) for i in range(3)} | {today + timedelta(days=i) for i in range(1, 3)}
    assert coordinator.data.status == "holiday"
    assert coordinator.summary()["on_holiday"] is True
    detail = await coordinator.async_detail()
    assert detail["holiday_days"] == 5
    assert any(row["holiday"] for row in detail["charts"]["days"])


async def test_holiday_calendar_does_not_affect_cycles(recorder_mock, hass: HomeAssistant) -> None:
    await _import(hass, "sensor.loica_energy", 50)
    today = dt_util.now().date()
    calls = _fake_calendar(hass, [{"summary": "Férias", "start": today.isoformat(), "end": (today + timedelta(days=1)).isoformat()}])
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Loiça",
        data={
            "source": "entities",
            "name": "Loiça",
            "kind": "cycles",
            "energy_entities": ["sensor.loica_energy"],
            "power_entity": "sensor.loica_power",
            "sensitivity": "low",
            "holiday_calendar": "calendar.family",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert calls == []
    assert entry.runtime_data.data.status != "holiday"


async def test_options_flow_holiday_and_ignore_list(hass: HomeAssistant) -> None:
    await _import(hass, "sensor.house_energy", 50)
    await _import(hass, "sensor.loica_energy", 50, extra=lambda t, kwh: 0.0)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Casa",
        data={"source": "entities", "name": "Casa", "kind": "total", "energy_entities": ["sensor.house_energy"], "sensitivity": "low"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "name": "Casa",
            "kind": "total",
            "energy_entities": ["sensor.house_energy"],
            "sensitivity": "low",
            "holiday_calendar": "calendar.family",
            "holiday_keyword": "  Férias ",
        },
    )
    assert result["step_id"] == "advanced"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"away_ignore_entities": ["sensor.loica_energy"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["holiday_calendar"] == "calendar.family"
    assert result["data"]["holiday_keyword"] == "Férias"
    assert result["data"]["away_ignore_entities"] == ["sensor.loica_energy"]
    await hass.async_block_till_done()
    assert entry.runtime_data.ignored is not None  # fetched on reload


async def test_temperature_shown_in_fahrenheit(recorder_mock, hass: HomeAssistant) -> None:
    from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

    from custom_components.wattwatch.engine import Analysis

    await _import(hass, "sensor.house_energy", 50)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={"source": "entities", "name": "Home", "kind": "total", "energy_entities": ["sensor.house_energy"], "sensitivity": "low"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    coordinator.data.analysis = Analysis(now=dt_util.now(), temperature=10.0, temperature_slope=-0.45)
    assert coordinator.display_temperature() == {"temperature": 10.0, "kwh_per_degree": -0.45, "temperature_unit": "°C"}
    hass.config.units = US_CUSTOMARY_SYSTEM
    assert coordinator.display_temperature() == {"temperature": 50.0, "kwh_per_degree": -0.25, "temperature_unit": "°F"}


async def test_slow_wear_fridge(recorder_mock, hass: HomeAssistant) -> None:
    """A fridge that slowly needs more energy at night: found against the same month last year."""
    now = dt_util.utcnow()
    rise_from = now - timedelta(days=150)

    def fridge(t, _kwh):
        months = max(0.0, (t - rise_from).total_seconds() / 86400 / 30)
        return 0.03 * (1.08**months)  # 30 W, +8% a month for the last 5 months

    await _import(hass, "sensor.fridge_energy", 400, extra=fridge)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Fridge",
        data={
            "source": "entities",
            "name": "Fridge",
            "kind": "always_on",
            "energy_entities": ["sensor.fridge_energy"],
            "sensitivity": "low",
            "drift_enabled": True,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    drift = coordinator.drift
    assert drift is not None and drift.uses_year
    assert drift.status == "drift" and drift.deviation_pct > 25
    assert len(coordinator._state["drift"]["days"]) > 350  # filled from the long-term statistics
    keys = [h["key"] for h in coordinator.history]
    assert any(k.startswith("drift:") for k in keys)
    assert "de noite" in coordinator.history[-1]["message"] or "at night" in coordinator.history[-1]["message"]
    state = hass.states.get("sensor.fridge_drift") or next(
        (s for s in hass.states.async_all("sensor") if s.entity_id.endswith("_slow_wear")), None
    )
    assert state is not None and float(state.state) > 25

    # "It's normal": the new level becomes the reference
    assert await coordinator.async_mark_normal()
    assert coordinator.drift.status == "ok"
    detail = await coordinator.async_detail()
    assert detail["drift"]["accepted"] is not None and len(detail["drift"]["months"]) == 12


async def test_slow_wear_off_by_default(recorder_mock, hass: HomeAssistant) -> None:
    await _import(hass, "sensor.fridge_energy", 50)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Fridge",
        data={"source": "entities", "name": "Fridge", "kind": "always_on", "energy_entities": ["sensor.fridge_energy"], "sensitivity": "low"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.drift is None
    assert not [s for s in hass.states.async_all("sensor") if "slow_wear" in s.entity_id or s.entity_id.endswith("_drift")]


async def _import_temperature(hass: HomeAssistant, stat_id: str, days: int) -> None:
    import math

    from homeassistant.util.unit_conversion import TemperatureConverter

    end = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    t = end - timedelta(days=days)
    rows = []
    while t < end:
        v = 18 + 4 * math.cos(t.timetuple().tm_yday / 365 * 6.283)
        rows.append(StatisticData(start=t, mean=v, min=v, max=v))
        t += timedelta(hours=1)
    meta = StatisticMetaData(
        has_sum=False,
        mean_type=StatisticMeanType.ARITHMETIC,
        name=None,
        source="recorder",
        statistic_id=stat_id,
        unit_of_measurement="°C",
        unit_class=TemperatureConverter.UNIT_CLASS,
    )
    async_import_statistics(hass, meta, rows)
    await async_wait_recording_done(hass)


async def test_slow_wear_temperature_added_later(recorder_mock, hass: HomeAssistant) -> None:
    await _import(hass, "sensor.fridge_energy", 200, extra=lambda t, kwh: 0.03)
    await _import_temperature(hass, "sensor.kitchen_temperature", 200)
    data = {
        "source": "entities",
        "name": "Fridge",
        "kind": "always_on",
        "energy_entities": ["sensor.fridge_energy"],
        "sensitivity": "low",
        "drift_enabled": True,
    }
    entry = MockConfigEntry(domain=DOMAIN, title="Fridge", data=data)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    days = entry.runtime_data._state["drift"]["days"]
    assert len(days) > 150 and all(v[1] is None for v in days.values())

    hass.config_entries.async_update_entry(
        entry,
        options={**data, "temperature_entity": "sensor.kitchen_temperature", "temperature_location": "appliance"},
    )
    await hass.async_block_till_done()
    days = entry.runtime_data._state["drift"]["days"]
    with_temp = [v for v in days.values() if v[1] is not None]
    assert len(with_temp) > 150  # the old days got their temperature too


# ------------------------------------------------------------------ solar panels


def _solar_payload(hass: HomeAssistant, days: int) -> dict:
    from custom_components.wattwatch.solar import clear_sky_poa

    end = dt_util.utcnow().replace(minute=0, second=0, microsecond=0) + timedelta(days=8)
    start = end - timedelta(days=days + 8)
    times, gti, temp, cloud, rain = [], [], [], [], []
    t = start
    while t < end:
        times.append(int((t + timedelta(hours=1)).timestamp()))
        gti.append(round(clear_sky_poa(t, hass.config.latitude, hass.config.longitude, 30, 160), 1))
        temp.append(15.0)
        cloud.append(5)
        rain.append(0.0)
        t += timedelta(hours=1)
    return {
        "hourly": {
            "time": times,
            "global_tilted_irradiance": gti,
            "temperature_2m": temp,
            "cloud_cover": cloud,
            "precipitation": rain,
        }
    }


async def _import_solar(hass: HomeAssistant, stat_id: str, days: int, pr: float = 0.85) -> None:
    from custom_components.wattwatch.solar import clear_sky_poa, reference_kwh

    end = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(days=days)
    rows, total, t = [], 0.0, start
    while t < end:
        poa = clear_sky_poa(t, hass.config.latitude, hass.config.longitude, 30, 160)
        total += reference_kwh(poa, 15.0, 2.4) * pr
        rows.append(StatisticData(start=t, state=total, sum=total))
        t += timedelta(hours=1)
    meta = StatisticMetaData(
        has_sum=True,
        mean_type=StatisticMeanType.NONE,
        name=None,
        source="recorder",
        statistic_id=stat_id,
        unit_of_measurement="kWh",
        unit_class=EnergyConverter.UNIT_CLASS,
    )
    async_import_statistics(hass, meta, rows)
    await async_wait_recording_done(hass)


async def test_config_flow_solar(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert "solar" in result["menu_options"]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "solar"})
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "solar"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "  ", "production_entity": "sensor.pv_energy", "kwp": 2.4, "tilt": 30, "azimuth": 160}
    )
    assert result["errors"] == {"base": "no_name"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Painéis",
            "production_entity": "sensor.pv_energy",
            "kwp": 2.4,
            "tilt": 30,
            "azimuth": 160,
            "panels_in_string": 6,
            "voltage_entity": "sensor.pv_voltage",
            "price_entity": "sensor.price",
            "sensitivity": "low",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    data = result["data"]
    assert data["kind"] == "solar" and data["source"] == "solar" and data["open_meteo"] is True
    assert data["panels_in_string"] == 6 and data["price_entity"] == "sensor.price"


async def test_solar_monitor(recorder_mock, hass: HomeAssistant, hass_ws_client, aioclient_mock) -> None:
    hass.config.latitude, hass.config.longitude = 38.72, -9.14
    await _import_solar(hass, "sensor.pv_energy", 40)
    payload = _solar_payload(hass, 45)
    aioclient_mock.get("https://archive-api.open-meteo.com/v1/archive", json=payload)
    aioclient_mock.get("https://api.open-meteo.com/v1/forecast", json=payload)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Painéis",
        data={
            "source": "solar",
            "kind": "solar",
            "name": "Painéis",
            "production_entity": "sensor.pv_energy",
            "kwp": 2.4,
            "tilt": 30,
            "azimuth": 160,
            "open_meteo": True,
            "price_fixed": 0.19,
            "sensitivity": "low",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    calls = [str(c[1]) for c in aioclient_mock.mock_calls]
    assert any("archive-api" in c for c in calls) and any("api.open-meteo.com/v1/forecast" in c for c in calls)
    assert any("azimuth=-20" in c and "tilt=30" in c for c in calls)

    coordinator = entry.runtime_data
    result = coordinator.solar.result
    assert result is not None and result.status == "ok", result
    assert abs(result.ratio_now - 0.85) < 0.03
    assert not result.findings
    states = {s.entity_id: s for s in hass.states.async_all() if "paineis" in s.entity_id}
    status = next(s for e, s in states.items() if e.startswith("sensor.") and ("status" in e or "estado" in e))
    assert status.state == "monitoring"
    efficiency = next(s for e, s in states.items() if "efficiency" in e or "eficiencia" in e)
    assert 80 < float(efficiency.state) < 90
    assert any(e.startswith("button.") and ("cleaned" in e or "limpei" in e) for e in states)
    assert not any("base_load" in e for e in states)

    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "wattwatch/detail", "entry_id": entry.entry_id})
    msg = await client.receive_json()
    assert msg["success"], msg
    detail = msg["result"]
    assert detail["kind"] == "solar" and detail["solar"]["clear_days"] >= 30
    assert len(detail["solar_days"]) == 30 and detail["solar_months"]
    assert detail["solar_config"]["kwp"] == 2.4
    today = dt_util.now().date()
    assert detail["solar_day"]["day"] == today.isoformat() and detail["solar_day"]["today"]
    assert detail["solar_day"]["hours"] and detail["solar_day"]["expected"] is not None

    past = (today - timedelta(days=5)).isoformat()
    await client.send_json_auto_id({"type": "wattwatch/solar_day", "entry_id": entry.entry_id, "day": past})
    msg = await client.receive_json()
    assert msg["success"], msg
    day = msg["result"]
    assert day["day"] == past and not day["today"] and day["first_day"] <= past
    assert day["actual"] > 0 and day["expected"] is not None
    assert 0.7 < day["actual"] / day["expected"] < 1.3
    assert not any(h["actual"] is None and (h["expected"] or 0) > 0 for h in day["hours"] if h["hour"] < 23)
    await client.send_json_auto_id({"type": "wattwatch/solar_day", "entry_id": entry.entry_id, "day": "ontem"})
    msg = await client.receive_json()
    assert not msg["success"]

    await client.send_json_auto_id({"type": "wattwatch/action", "entry_id": entry.entry_id, "action": "cleaned"})
    msg = await client.receive_json()
    assert msg["success"]
    assert coordinator._state["solar"]["cleanings"] == [dt_util.now().date().isoformat()]

    # the weather is kept: a second run does not fetch the history again
    before = len(aioclient_mock.mock_calls)
    await coordinator.async_refresh()
    after = [str(c[1]) for c in aioclient_mock.mock_calls[before:]]
    assert not any("archive-api" in c for c in after)


async def test_solar_options_flow(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Painéis",
        data={
            "source": "solar",
            "kind": "solar",
            "name": "Painéis",
            "production_entity": "sensor.pv_energy",
            "kwp": 2.4,
            "tilt": 30,
            "azimuth": 160,
            "open_meteo": False,
            "sensitivity": "low",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "init_solar"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"name": "Painéis", "production_entity": "sensor.pv_energy", "kwp": 2.4, "tilt": 30, "azimuth": 160, "sensitivity": "low"},
    )
    assert result["step_id"] == "advanced"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"soiling_pct": 8})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["soiling_pct"] == 8 and result["data"]["kwp"] == 2.4
    await hass.async_block_till_done()
    assert entry.runtime_data.solar.settings().soiling_pct == 8
