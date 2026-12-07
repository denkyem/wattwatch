"""Config flow for WattWatch."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from .const import (
    ADVANCED_BY_KIND,
    CONF_ADV_AWAY_W,
    CONF_ADV_BASE_W,
    CONF_ADV_CYCLE_MIN,
    CONF_ADV_DAILY_KWH,
    CONF_ADV_HOME_W,
    CONF_ADV_STOPPED_H,
    CONF_AWAY_IGNORE,
    CONF_ENERGY_ENTITIES,
    CONF_HOLIDAY_CALENDAR,
    CONF_HOLIDAY_KEYWORD,
    CONF_KIND,
    CONF_EXCLUDE_ENTITIES,
    CONF_NAME,
    CONF_NOTIFY,
    CONF_OCCUPANCY,
    CONF_PAUSE_ENTITY,
    CONF_POWER_ENTITY,
    CONF_SENSITIVITY,
    CONF_SOURCE,
    CONF_TEMPERATURE_ENTITY,
    CONF_TEMPERATURE_LOCATION,
    CONF_DRIFT,
    TEMPERATURE_LOCATIONS,
    DEFAULT_KIND,
    DEFAULT_SENSITIVITY,
    DOMAIN,
    KIND_OPTIONS,
    SENSITIVITY_OPTIONS,
    SOURCE_ENERGY_HOME,
    SOURCE_ENTITIES,
)
from .coordinator import async_energy_prefs, default_holiday_keyword

# Form-only fields: Energy dashboard devices are offered in their own list
# and merged with the free entity picks when saved.
F_DASH_SOURCES = "dashboard_devices"
F_DASH_EXCLUDE = "exclude_dashboard_devices"


async def _dashboard_devices(hass: HomeAssistant) -> dict[str, str]:
    """stat id -> label for the devices in the Energy dashboard."""
    prefs = await async_energy_prefs(hass) or {}
    out: dict[str, str] = {}
    for dev in prefs.get("device_consumption") or []:
        stat_id = dev.get("stat_consumption")
        if not stat_id:
            continue
        state = hass.states.get(stat_id)
        label = dev.get("name") or (state.name if state else None) or stat_id
        out[stat_id] = f"{label} ({stat_id})"
    return dict(sorted(out.items(), key=lambda kv: kv[1].lower()))


def _notify_services(hass: HomeAssistant) -> list[str]:
    services = hass.services.async_services_for_domain("notify")
    return sorted(s for s in services if s != "send_message")


def _split(values: list[str], dashboard: dict[str, str]) -> tuple[list[str], list[str]]:
    dash = [v for v in values if v in dashboard]
    other = [v for v in values if v not in dashboard]
    return dash, other


def _schema(hass: HomeAssistant, source: str, dashboard: dict[str, str], current: dict[str, Any]) -> vol.Schema:
    dash_options = [selector.SelectOptionDict(value=k, label=v) for k, v in dashboard.items()]
    energy_entity = selector.EntitySelector(
        selector.EntitySelectorConfig(domain="sensor", device_class="energy", multiple=True)
    )
    dash_select = selector.SelectSelector(
        selector.SelectSelectorConfig(options=dash_options, multiple=True, mode=selector.SelectSelectorMode.DROPDOWN)
    )
    src_dash, src_other = _split(current.get(CONF_ENERGY_ENTITIES) or [], dashboard)
    exc_dash, exc_other = _split(current.get(CONF_EXCLUDE_ENTITIES) or [], dashboard)

    fields: dict[Any, Any] = {
        vol.Required(CONF_NAME, default=current.get(CONF_NAME, "")): selector.TextSelector(),
    }
    if source == SOURCE_ENTITIES:
        fields[vol.Required(CONF_KIND, default=current.get(CONF_KIND, DEFAULT_KIND))] = selector.SelectSelector(
            selector.SelectSelectorConfig(options=KIND_OPTIONS, translation_key="kind", mode=selector.SelectSelectorMode.LIST)
        )
        if dash_options:
            fields[vol.Optional(F_DASH_SOURCES, default=src_dash)] = dash_select
        fields[vol.Optional(CONF_ENERGY_ENTITIES, default=src_other)] = energy_entity
        power_key = vol.Optional(CONF_POWER_ENTITY, description={"suggested_value": current.get(CONF_POWER_ENTITY)})
        fields[power_key] = selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor", device_class="power"))
    if dash_options:
        fields[vol.Optional(F_DASH_EXCLUDE, default=exc_dash)] = dash_select
    fields[vol.Optional(CONF_EXCLUDE_ENTITIES, default=exc_other)] = energy_entity
    fields[vol.Optional(CONF_NOTIFY, default=current.get(CONF_NOTIFY) or [])] = selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=_notify_services(hass), multiple=True, custom_value=True, mode=selector.SelectSelectorMode.DROPDOWN
        )
    )
    fields[vol.Optional(CONF_OCCUPANCY, default=current.get(CONF_OCCUPANCY) or [])] = selector.EntitySelector(
        selector.EntitySelectorConfig(domain=["person", "device_tracker", "binary_sensor"], multiple=True)
    )
    temp_key = vol.Optional(
        CONF_TEMPERATURE_ENTITY, description={"suggested_value": current.get(CONF_TEMPERATURE_ENTITY)}
    )
    fields[temp_key] = selector.EntitySelector(
        selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
    )
    fields[vol.Optional(CONF_TEMPERATURE_LOCATION, default=current.get(CONF_TEMPERATURE_LOCATION, "outdoor"))] = (
        selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=TEMPERATURE_LOCATIONS,
                translation_key="temperature_location",
                mode=selector.SelectSelectorMode.LIST,
            )
        )
    )
    fields[vol.Optional(CONF_DRIFT, default=bool(current.get(CONF_DRIFT, False)))] = selector.BooleanSelector()
    pause_key = (
        vol.Optional(CONF_PAUSE_ENTITY, description={"suggested_value": current.get(CONF_PAUSE_ENTITY)})
    )
    fields[pause_key] = selector.EntitySelector(
        selector.EntitySelectorConfig(domain=["input_boolean", "binary_sensor", "switch"])
    )
    cal_key = vol.Optional(CONF_HOLIDAY_CALENDAR, description={"suggested_value": current.get(CONF_HOLIDAY_CALENDAR)})
    fields[cal_key] = selector.EntitySelector(selector.EntitySelectorConfig(domain="calendar"))
    keyword = current.get(CONF_HOLIDAY_KEYWORD) or default_holiday_keyword(hass.config.language)
    fields[vol.Optional(CONF_HOLIDAY_KEYWORD, description={"suggested_value": keyword})] = selector.TextSelector()
    fields[vol.Required(CONF_SENSITIVITY, default=current.get(CONF_SENSITIVITY, DEFAULT_SENSITIVITY))] = (
        selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=SENSITIVITY_OPTIONS, translation_key="sensitivity", mode=selector.SelectSelectorMode.LIST
            )
        )
    )
    return vol.Schema(fields)


def _clean(source: str, user_input: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    """Merge the form lists into the stored config. Returns (data, error)."""
    data = {
        CONF_SOURCE: source,
        CONF_NAME: user_input[CONF_NAME].strip(),
        CONF_EXCLUDE_ENTITIES: sorted(
            set(user_input.get(F_DASH_EXCLUDE) or []) | set(user_input.get(CONF_EXCLUDE_ENTITIES) or [])
        ),
        CONF_NOTIFY: user_input.get(CONF_NOTIFY) or [],
        CONF_SENSITIVITY: user_input.get(CONF_SENSITIVITY, DEFAULT_SENSITIVITY),
    }
    if user_input.get(CONF_OCCUPANCY):
        data[CONF_OCCUPANCY] = user_input[CONF_OCCUPANCY]
    if user_input.get(CONF_TEMPERATURE_ENTITY):
        data[CONF_TEMPERATURE_ENTITY] = user_input[CONF_TEMPERATURE_ENTITY]
        data[CONF_TEMPERATURE_LOCATION] = user_input.get(CONF_TEMPERATURE_LOCATION) or "outdoor"
    if user_input.get(CONF_PAUSE_ENTITY):
        data[CONF_PAUSE_ENTITY] = user_input[CONF_PAUSE_ENTITY]
    if user_input.get(CONF_HOLIDAY_CALENDAR):
        data[CONF_HOLIDAY_CALENDAR] = user_input[CONF_HOLIDAY_CALENDAR]
        if (user_input.get(CONF_HOLIDAY_KEYWORD) or "").strip():
            data[CONF_HOLIDAY_KEYWORD] = user_input[CONF_HOLIDAY_KEYWORD].strip()
    if source == SOURCE_ENTITIES:
        data[CONF_KIND] = user_input.get(CONF_KIND, DEFAULT_KIND)
        if data[CONF_KIND] in ("always_on", "cycles") and user_input.get(CONF_DRIFT):
            data[CONF_DRIFT] = True
        if user_input.get(CONF_POWER_ENTITY):
            data[CONF_POWER_ENTITY] = user_input[CONF_POWER_ENTITY]
        elif data[CONF_KIND] == "cycles":
            return data, "cycles_need_power"
        data[CONF_ENERGY_ENTITIES] = sorted(
            set(user_input.get(F_DASH_SOURCES) or []) | set(user_input.get(CONF_ENERGY_ENTITIES) or [])
        )
        if not data[CONF_ENERGY_ENTITIES]:
            return data, "no_source"
        if set(data[CONF_ENERGY_ENTITIES]) & set(data[CONF_EXCLUDE_ENTITIES]):
            return data, "source_and_exclude"
    if not data[CONF_NAME]:
        return data, "no_name"
    return data, None


class WattWatchConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create a monitor."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="user", menu_options=[SOURCE_ENERGY_HOME, SOURCE_ENTITIES])

    async def async_step_energy_home(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._step(SOURCE_ENERGY_HOME, user_input)

    async def async_step_entities(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._step(SOURCE_ENTITIES, user_input)

    async def _step(self, source: str, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        dashboard = await _dashboard_devices(self.hass)
        errors: dict[str, str] = {}
        if source == SOURCE_ENERGY_HOME and not dashboard and not (await async_energy_prefs(self.hass) or {}).get(
            "energy_sources"
        ):
            return self.async_abort(reason="no_energy_dashboard")
        current: dict[str, Any] = {CONF_NAME: "Home" if source == SOURCE_ENERGY_HOME else ""}
        if self.hass.config.language and self.hass.config.language.startswith("pt") and source == SOURCE_ENERGY_HOME:
            current[CONF_NAME] = "Casa"
        if user_input is not None:
            data, error = _clean(source, user_input)
            if error:
                errors["base"] = error
                current = data
            else:
                unique = SOURCE_ENERGY_HOME if source == SOURCE_ENERGY_HOME else "+".join(data[CONF_ENERGY_ENTITIES])
                await self.async_set_unique_id(unique)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=data[CONF_NAME], data=data)
        return self.async_show_form(
            step_id=source, data_schema=_schema(self.hass, source, dashboard, current), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return WattWatchOptionsFlow()


ADV_SELECTORS = {
    CONF_ADV_AWAY_W: (50, 10000, 50, "W"),
    CONF_ADV_HOME_W: (100, 20000, 50, "W"),
    CONF_ADV_DAILY_KWH: (0.1, 200, 0.1, "kWh"),
    CONF_ADV_BASE_W: (5, 5000, 5, "W"),
    CONF_ADV_STOPPED_H: (1, 48, 1, "h"),
    CONF_ADV_CYCLE_MIN: (5, 2880, 5, "min"),
}


class WattWatchOptionsFlow(OptionsFlow):
    """Change a monitor."""

    _pending: dict[str, Any] | None = None

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        current = {**self.config_entry.data, **self.config_entry.options}
        source = current.get(CONF_SOURCE, SOURCE_ENTITIES)
        dashboard = await _dashboard_devices(self.hass)
        errors: dict[str, str] = {}
        if user_input is not None:
            data, error = _clean(source, user_input)
            if error:
                errors["base"] = error
                current = data
            else:
                if data[CONF_NAME] != self.config_entry.title:
                    self.hass.config_entries.async_update_entry(self.config_entry, title=data[CONF_NAME])
                self._pending = data
                return await self.async_step_advanced()
        return self.async_show_form(
            step_id="init", data_schema=_schema(self.hass, source, dashboard, current), errors=errors
        )

    async def async_step_advanced(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Optional limits by hand; empty fields follow the sensitivity."""
        current = {**self.config_entry.data, **self.config_entry.options}
        data = dict(self._pending or current)
        kind = data.get(CONF_KIND, current.get(CONF_KIND, "total"))
        keys = ADVANCED_BY_KIND.get(kind, [])
        if user_input is not None or not keys:
            for key in ADV_SELECTORS:
                data.pop(key, None)
            data.pop(CONF_AWAY_IGNORE, None)
            for key in keys:
                value = (user_input or {}).get(key)
                if value not in (None, ""):
                    data[key] = value
            if kind == "total" and (user_input or {}).get(CONF_AWAY_IGNORE):
                data[CONF_AWAY_IGNORE] = user_input[CONF_AWAY_IGNORE]
            elif user_input is None and kind == "total" and current.get(CONF_AWAY_IGNORE):
                data[CONF_AWAY_IGNORE] = current[CONF_AWAY_IGNORE]
            return self.async_create_entry(data=data)
        fields: dict[Any, Any] = {}
        if kind == "total":
            fields[vol.Optional(CONF_AWAY_IGNORE, default=current.get(CONF_AWAY_IGNORE) or [])] = selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor", device_class="energy", multiple=True)
            )
        for key in keys:
            lo, hi, step, unit = ADV_SELECTORS[key]
            fields[vol.Optional(key, description={"suggested_value": current.get(key)})] = selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=lo, max=hi, step=step, unit_of_measurement=unit, mode=selector.NumberSelectorMode.BOX
                )
            )
        return self.async_show_form(step_id="advanced", data_schema=vol.Schema(fields))
