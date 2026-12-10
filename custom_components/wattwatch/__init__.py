"""WattWatch: learns your energy consumption and warns when it is out of the ordinary."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from . import websocket_api
from .const import DOMAIN
from .coordinator import WattWatchCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
CARD_URL = "/wattwatch_static/wattwatch-card.js"
CARD_VERSION = "0.7.0"
PANEL_URL = "/wattwatch_static/wattwatch-panel.js"
PANEL_VERSION = "0.8.1"
PANEL_PATH = "wattwatch"

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON]

type WattWatchConfigEntry = ConfigEntry[WattWatchCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the dashboard card and the sidebar page."""
    websocket_api.async_register(hass)
    frontend_dir = Path(__file__).parent / "frontend"
    if hass.http is not None:
        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(CARD_URL, str(frontend_dir / "wattwatch-card.js"), False),
                StaticPathConfig(PANEL_URL, str(frontend_dir / "wattwatch-panel.js"), False),
            ]
        )
    if "frontend" in hass.config.components:
        from homeassistant.components.frontend import (  # noqa: PLC0415
            add_extra_js_url,
            async_register_built_in_panel,
        )

        add_extra_js_url(hass, f"{CARD_URL}?v={CARD_VERSION}")
        async_register_built_in_panel(
            hass,
            component_name="custom",
            sidebar_title="WattWatch",
            sidebar_icon="mdi:flash-alert-outline",
            frontend_url_path=PANEL_PATH,
            require_admin=False,
            config={
                "_panel_custom": {
                    "name": "wattwatch-panel",
                    "embed_iframe": False,
                    "trust_external": False,
                    "js_url": f"{PANEL_URL}?v={PANEL_VERSION}",
                }
            },
        )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: WattWatchConfigEntry) -> bool:
    coordinator = WattWatchCoordinator(hass, entry)
    await coordinator.async_setup()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: WattWatchConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: WattWatchConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_shutdown()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    from homeassistant.helpers.storage import Store  # noqa: PLC0415

    from .const import STORAGE_VERSION  # noqa: PLC0415

    await Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}").async_remove()
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.weather").async_remove()  # solar monitors
