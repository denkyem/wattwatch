"""Sensors for a WattWatch monitor."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_platform
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import WattWatchConfigEntry
from .const import ADVANCED_BY_KIND, CONF_KIND, DEFAULT_KIND, STATUSES
from .entity import WattWatchEntity
from .messages import format_message


async def async_setup_entry(
    hass: HomeAssistant, entry: WattWatchConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service("mark_normal", {}, "async_mark_normal")
    platform.async_register_entity_service("snooze", {}, "async_snooze")
    platform.async_register_entity_service("cleaned", {}, "async_cleaned")
    if coordinator.is_solar:
        async_add_entities(
            [
                StatusSensor(coordinator, "status"),
                SolarExpectedTodaySensor(coordinator, "solar_expected_today"),
                SolarEfficiencySensor(coordinator, "solar_efficiency"),
                SoilingSensor(coordinator, "soiling"),
                DegradationSensor(coordinator, "degradation"),
            ]
        )
        return
    async_add_entities(
        [
            StatusSensor(coordinator, "status"),
            ExpectedTodaySensor(coordinator, "expected_today"),
            DeviationSensor(coordinator, "deviation_today"),
            BaseLoadSensor(coordinator, "base_load"),
            ConfidenceSensor(coordinator, "confidence"),
            *([DriftSensor(coordinator, "drift")] if coordinator.uses_drift else []),
        ]
    )


class StatusSensor(WattWatchEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATUSES

    async def async_mark_normal(self) -> None:
        await self.coordinator.async_mark_normal()

    async def async_snooze(self) -> None:
        await self.coordinator.async_snooze()

    async def async_cleaned(self) -> None:
        await self.coordinator.async_cleaned()

    @property
    def native_value(self) -> str | None:
        return self.coordinator.data.status if self.coordinator.data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        if not data:
            return {}
        a = data.analysis
        coordinator = self.coordinator
        fb = coordinator.feedback()
        return {
            "wattwatch": True,
            "monitor": coordinator.monitor_name,
            "kind": coordinator.options.get(CONF_KIND, DEFAULT_KIND),
            "confidence": round(a.confidence * 100) if a else None,
            "expected_today": a.expected_today if a else None,
            "actual_so_far": a.actual_so_far if a else None,
            "expected_so_far": a.expected_so_far if a else None,
            "deviation_pct": a.deviation_so_far_pct if a else None,
            "until_hour": a.hour + 1 if a and a.hour is not None else None,
            "base_load_w": a.base_load_w if a else None,
            "base_load_normal_w": a.base_load_normal_w if a else None,
            "current_cycle_minutes": coordinator.current_cycle_minutes,
            "people_home": a.people_home if a else None,
            "on_holiday": coordinator.on_holiday and coordinator.uses_holidays,
            "limits": {
                **{
                    k: v
                    for k, v in (a.limits if a else {}).items()
                    if k in ADVANCED_BY_KIND.get(coordinator.options.get(CONF_KIND, DEFAULT_KIND), [])
                },
                **(
                    {"cycle_limit_minutes": coordinator.cycle_profile.limit_minutes}
                    if coordinator.cycle_profile and coordinator.cycle_profile.limit_minutes
                    else {}
                ),
            },
            "uses_occupancy": a.uses_occupancy if a else None,
            "tolerance": {k: round(v, 2) for k, v in fb.tolerance.items() if v > 1.01},
            "base_learned_from": fb.base_from.isoformat() if fb.base_from else None,
            "cycle_accept_minutes": fb.cycle_accept_minutes,
            "findings": [f.as_dict() for f in data.active],
            "messages": [
                format_message(coordinator.monitor_name, f, self.hass.config.language or "en") for f in data.active
            ],
            "last_alert": data.last_alert,
            "snoozed_until": data.snoozed_until.isoformat() if data.snoozed_until else None,
            "sources": data.sources,
            "hours_of_data": data.hours_of_data,
            **self._cycles(),
            **({"solar": coordinator.solar.result.as_dict()} if coordinator.solar and coordinator.solar.result else {}),
        }

    def _cycles(self) -> dict[str, Any]:
        profile = self.coordinator.cycle_profile
        if profile is None:
            return {}
        return {
            "cycles_learned": profile.count,
            "cycle_typical_minutes": profile.typical_minutes,
            "cycle_typical_kwh": profile.typical_kwh,
            "cycle_longest_minutes": profile.longest_minutes,
            "cycle_limit_minutes": profile.limit_minutes,
            "cycle_threshold_w": profile.threshold_w,
        }


class ExpectedTodaySensor(WattWatchEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 1

    @property
    def native_value(self) -> float | None:
        return self.analysis.expected_today if self.analysis else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        a = self.analysis
        if not a:
            return {}
        return {
            "actual_so_far": a.actual_so_far,
            "expected_so_far": a.expected_so_far,
            "until_hour": a.hour + 1 if a.hour is not None else None,
            "reference_days": a.reference_days,
            **self.coordinator.display_temperature(),
            "uses_temperature": a.uses_temperature,
        }


class DeviationSensor(WattWatchEntity, SensorEntity):
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    @property
    def native_value(self) -> float | None:
        return self.analysis.deviation_so_far_pct if self.analysis else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        a = self.analysis
        if not a:
            return {}
        return {
            "actual_so_far": a.actual_so_far,
            "expected_so_far": a.expected_so_far,
            "until_hour": a.hour + 1 if a.hour is not None else None,
        }


class BaseLoadSensor(WattWatchEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    @property
    def native_value(self) -> float | None:
        return self.analysis.base_load_w if self.analysis else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        a = self.analysis
        if not a:
            return {}
        return {"normal": a.base_load_normal_w, "reference_nights": a.reference_nights}


class ConfidenceSensor(WattWatchEntity, SensorEntity):
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_suggested_display_precision = 0

    @property
    def native_value(self) -> float | None:
        return round(self.analysis.confidence * 100, 0) if self.analysis else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        a = self.analysis
        if not a:
            return {}
        return {
            "learning": a.learning,
            "daily": round(a.daily_confidence * 100),
            "base_load": round(a.base_confidence * 100),
            "reference_days": a.reference_days,
            "reference_nights": a.reference_nights,
        }


class DriftSensor(WattWatchEntity, SensorEntity):
    """Slow wear: how much more the appliance works than last year / the months before."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    @property
    def native_value(self) -> float | None:
        d = self.coordinator.drift
        return None if d is None or d.deviation_pct is None else round(d.deviation_pct, 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self.coordinator.drift
        if d is None:
            return {}
        return {
            "state": d.status,
            "indicator": d.indicator,
            "current": None if d.current is None else round(d.current, 2),
            "reference": None if d.reference is None else round(d.reference, 2),
            "previous_year": None if d.previous_year is None else round(d.previous_year, 2),
            "recent_months": None if d.recent_base is None else round(d.recent_base, 2),
            "threshold_pct": d.threshold_pct,
            "compares_with_last_year": d.uses_year,
            "days_of_history": d.days,
        }


class _SolarSensor(WattWatchEntity, SensorEntity):
    @property
    def result(self):
        return self.coordinator.solar.result if self.coordinator.solar else None


class SolarExpectedTodaySensor(_SolarSensor):
    """What clean panels should produce today with today's forecast sunlight."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 1

    @property
    def native_value(self) -> float | None:
        solar = self.coordinator.solar
        return solar.summary(dt_util.now()).get("expected_today") if solar else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        solar = self.coordinator.solar
        if not solar:
            return {}
        s = solar.summary(dt_util.now())
        return {"produced_so_far": s.get("produced_today")}


class SolarEfficiencySensor(_SolarSensor):
    """Performance ratio of the last clear days: production / what the sunlight allowed."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    @property
    def native_value(self) -> float | None:
        r = self.result
        return None if not r or r.ratio_now is None else round(r.ratio_now * 100, 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        r = self.result
        if not r:
            return {}
        d = r.as_dict()
        return {
            "clean_level": d["ratio_clean"],
            "clear_days": d["clear_days"],
            "source": d["mode"],
            "sudden_drop_pct": d["drop_pct"],
            "string_voltage": d["voltage_now"],
            "string_voltage_normal": d["voltage_ref"],
            "shaded_hours": d["shade_hours"],
        }


class SoilingSensor(_SolarSensor):
    """Loss since the last cleaning (heavy rain or by hand)."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1

    @property
    def native_value(self) -> float | None:
        r = self.result
        return None if not r or r.soiling_pct is None else round(r.soiling_pct, 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        r = self.result
        solar = self.coordinator.solar
        if not r or not solar:
            return {}
        return {
            "since": r.soiling_since.isoformat() if r.soiling_since else None,
            "since_rain": r.soiling_since_rain,
            "cleaning_recommended": r.recommend_cleaning,
            "rain_next_7_days_mm": None if r.rain_next_mm is None else round(r.rain_next_mm, 1),
            "lost_last_30_days_kwh": None if solar.loss_kwh is None else round(solar.loss_kwh, 1),
            "lost_last_30_days_money": None if solar.loss_money is None else round(solar.loss_money, 2),
            "currency": self.hass.config.currency,
        }


class DegradationSensor(_SolarSensor):
    """The last 12 months against the 12 before (needs two years of history)."""

    _attr_native_unit_of_measurement = "%/yr"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_suggested_display_precision = 1

    @property
    def native_value(self) -> float | None:
        r = self.result
        return None if not r or r.degradation_pct_year is None else round(r.degradation_pct_year, 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        r = self.result
        return {"days_of_history": r.degradation_days} if r else {}
