"""Base entity for WattWatch."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import WattWatchCoordinator


class WattWatchEntity(CoordinatorEntity[WattWatchCoordinator]):
    """One device per monitor."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: WattWatchCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"WattWatch {entry.title}",
            manufacturer="WattWatch",
            model="Energy monitor",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def analysis(self):
        return self.coordinator.data.analysis if self.coordinator.data else None
