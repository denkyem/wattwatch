"""Anomaly binary sensor for a WattWatch monitor."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WattWatchConfigEntry
from .entity import WattWatchEntity
from .messages import format_message


async def async_setup_entry(
    hass: HomeAssistant, entry: WattWatchConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([AnomalySensor(entry.runtime_data, "anomaly")])


class AnomalySensor(WattWatchEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def is_on(self) -> bool | None:
        data = self.coordinator.data
        return bool(data and data.active)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        if not data:
            return {}
        language = self.hass.config.language or "en"
        return {
            "findings": [f.as_dict() for f in data.active],
            "messages": [format_message(self.coordinator.monitor_name, f, language) for f in data.active],
        }
