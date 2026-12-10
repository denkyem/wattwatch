"""WebSocket commands used by the WattWatch panel."""

from __future__ import annotations

from datetime import date
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import WattWatchCoordinator


def _coordinators(hass: HomeAssistant) -> list[WattWatchCoordinator]:
    return [
        entry.runtime_data
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED and getattr(entry, "runtime_data", None) is not None
    ]


def _find(hass: HomeAssistant, entry_id: str) -> WattWatchCoordinator | None:
    return next((c for c in _coordinators(hass) if c.entry.entry_id == entry_id), None)


@callback
def async_register(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_monitors)
    websocket_api.async_register_command(hass, ws_detail)
    websocket_api.async_register_command(hass, ws_alerts)
    websocket_api.async_register_command(hass, ws_action)
    websocket_api.async_register_command(hass, ws_solar_day)


@websocket_api.websocket_command({vol.Required("type"): "wattwatch/monitors"})
@callback
def ws_monitors(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    order = {"total": 0, "solar": 1, "always_on": 2, "cycles": 3}
    items = sorted(
        (c.summary() for c in _coordinators(hass)),
        key=lambda m: (order.get(m["kind"], 4), m["name"].lower()),
    )
    connection.send_result(msg["id"], {"monitors": items})


@websocket_api.websocket_command({vol.Required("type"): "wattwatch/detail", vol.Required("entry_id"): str})
@websocket_api.async_response
async def ws_detail(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    coordinator = _find(hass, msg["entry_id"])
    if coordinator is None:
        connection.send_error(msg["id"], "not_found", "Monitor not found")
        return
    connection.send_result(msg["id"], await coordinator.async_detail())


@websocket_api.websocket_command(
    {vol.Required("type"): "wattwatch/solar_day", vol.Required("entry_id"): str, vol.Required("day"): str}
)
@callback
def ws_solar_day(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """A solar monitor's day, hour by hour."""
    coordinator = _find(hass, msg["entry_id"])
    if coordinator is None or coordinator.solar is None:
        connection.send_error(msg["id"], "not_found", "Solar monitor not found")
        return
    try:
        day = date.fromisoformat(msg["day"])
    except ValueError:
        connection.send_error(msg["id"], "invalid_format", "Day must be YYYY-MM-DD")
        return
    connection.send_result(msg["id"], coordinator.solar.day_detail(day, dt_util.now()))


@websocket_api.websocket_command({vol.Required("type"): "wattwatch/alerts"})
@callback
def ws_alerts(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    alerts = []
    for c in _coordinators(hass):
        for item in c.history:
            alerts.append({**item, "entry_id": c.entry.entry_id, "monitor": c.monitor_name, "kind": c.options.get("kind")})
    alerts.sort(key=lambda a: a.get("at", ""), reverse=True)
    connection.send_result(msg["id"], {"alerts": alerts[:200]})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "wattwatch/action",
        vol.Required("entry_id"): str,
        vol.Required("action"): vol.In(["refresh", "mark_normal", "snooze", "cleaned"]),
        vol.Optional("key"): str,
    }
)
@websocket_api.async_response
async def ws_action(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    coordinator = _find(hass, msg["entry_id"])
    if coordinator is None:
        connection.send_error(msg["id"], "not_found", "Monitor not found")
        return
    if msg["action"] == "refresh":
        await coordinator.async_refresh()
    elif msg["action"] == "mark_normal":
        await coordinator.async_mark_normal(msg.get("key"))
    elif msg["action"] == "snooze":
        await coordinator.async_snooze()
    elif msg["action"] == "cleaned":
        await coordinator.async_cleaned()
    connection.send_result(msg["id"], coordinator.summary())
