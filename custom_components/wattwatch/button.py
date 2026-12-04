"""Buttons for a WattWatch monitor."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WattWatchConfigEntry
from .entity import WattWatchEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: WattWatchConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities([SnoozeButton(coordinator, "snooze"), RefreshButton(coordinator, "refresh")])


class SnoozeButton(WattWatchEntity, ButtonEntity):
    """Silence notifications for 24 hours (events keep firing)."""

    async def async_press(self) -> None:
        await self.coordinator.async_snooze()


class RefreshButton(WattWatchEntity, ButtonEntity):
    """Re-evaluate now."""

    async def async_press(self) -> None:
        await self.coordinator.async_refresh()
