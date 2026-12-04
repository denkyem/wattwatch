"""Sensors for a WattWatch monitor."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WattWatchConfigEntry
from .const import STATUSES
from .entity import WattWatchEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: WattWatchConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        [
            StatusSensor(coordinator, "status"),
            ExpectedTodaySensor(coordinator, "expected_today"),
            DeviationSensor(coordinator, "deviation_today"),
            BaseLoadSensor(coordinator, "base_load"),
            ConfidenceSensor(coordinator, "confidence"),
        ]
    )


class StatusSensor(WattWatchEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATUSES

    @property
    def native_value(self) -> str | None:
        return self.coordinator.data.status if self.coordinator.data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        if not data:
            return {}
        return {
            "findings": [f.as_dict() for f in data.active],
            "last_alert": data.last_alert,
            "snoozed_until": data.snoozed_until.isoformat() if data.snoozed_until else None,
            "sources": data.sources,
            "hours_of_data": data.hours_of_data,
            **self._cycles(),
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
            "temperature": a.temperature,
            "uses_temperature": a.uses_temperature,
            "kwh_per_degree": a.temperature_slope,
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
