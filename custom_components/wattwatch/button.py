"""Buttons for a WattWatch monitor."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WattWatchConfigEntry
from .entity import WattWatchEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: WattWatchConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        [
            MarkNormalButton(coordinator, "mark_normal"),
            SnoozeButton(coordinator, "snooze"),
            RefreshButton(coordinator, "refresh"),
            TestNotificationButton(coordinator, "test_notification"),
            *([CleanedButton(coordinator, "cleaned")] if coordinator.is_solar else []),
        ]
    )


class MarkNormalButton(WattWatchEntity, ButtonEntity):
    """Teach the monitor that the last alert was normal."""

    async def async_press(self) -> None:
        await self.coordinator.async_mark_normal()


class SnoozeButton(WattWatchEntity, ButtonEntity):
    """Silence notifications for 24 hours (events keep firing)."""

    async def async_press(self) -> None:
        await self.coordinator.async_snooze()


class RefreshButton(WattWatchEntity, ButtonEntity):
    """Re-evaluate now."""

    async def async_press(self) -> None:
        await self.coordinator.async_refresh()


class TestNotificationButton(WattWatchEntity, ButtonEntity):
    """Send a sample notification to the configured targets."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    async def async_press(self) -> None:
        await self.coordinator.async_test_notification()


class CleanedButton(WattWatchEntity, ButtonEntity):
    """Solar panels: they were cleaned today."""

    async def async_press(self) -> None:
        await self.coordinator.async_cleaned()
