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
    CONF_ADV_FAULT_PCT,
    CONF_ADV_RAIN_MM,
    CONF_ADV_SOILING_PCT,
    CONF_AZIMUTH,
    CONF_INVERTER_KW,
    CONF_KWP,
    CONF_OPEN_METEO,
    CONF_PANELS,
    CONF_PRICE_ENTITY,
    CONF_PRICE_FIXED,
    CONF_PRODUCTION_ENTITY,
    CONF_TILT,
    CONF_VOLTAGE_ENTITY,
    CONF_WEATHER_ENTITY,
    KIND_SOLAR,
    SOURCE_SOLAR,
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


# ------------------------------------------------------------------ solar panels


def _find(obj: Any, names: tuple[str, ...]) -> Any:
    """First value of one of the keys, anywhere in nested options (forecast integrations differ)."""
    if isinstance(obj, dict):
        for name in names:
            if name in obj and obj[name] not in (None, ""):
                return obj[name]
        for value in obj.values():
            found = _find(value, names)
            if found is not None:
                return found
    elif isinstance(obj, (list, tuple)):
        for value in obj:
            found = _find(value, names)
            if found is not None:
                return found
    return None


async def async_solar_defaults(hass: HomeAssistant) -> dict[str, Any]:
    """Production sensor, panel geometry and price from the Energy dashboard and its solar forecast."""
    prefs = await async_energy_prefs(hass) or {}
    out: dict[str, Any] = {CONF_OPEN_METEO: True}
    for src in prefs.get("energy_sources") or []:
        if src.get("type") == "solar" and src.get("stat_energy_from") and CONF_PRODUCTION_ENTITY not in out:
            out[CONF_PRODUCTION_ENTITY] = src["stat_energy_from"]
            for entry_id in src.get("config_entry_solar_forecast") or []:
                entry = hass.config_entries.async_get_entry(entry_id)
                if entry is None:
                    continue
                blob = {"data": dict(entry.data), "options": dict(entry.options)}
                tilt = _find(blob, ("tilt", "declination"))
                azimuth = _find(blob, ("azimuth",))
                kwp = _find(blob, ("kwp", "peak_power_kw"))
                watts = _find(blob, ("modules_power", "peak_power_w"))
                try:
                    if tilt is not None:
                        out.setdefault(CONF_TILT, float(tilt))
                    if azimuth is not None:
                        out.setdefault(CONF_AZIMUTH, float(azimuth))
                    if kwp is not None:
                        out.setdefault(CONF_KWP, float(kwp))
                    elif watts is not None:
                        out.setdefault(CONF_KWP, round(float(watts) / 1000, 2))
                except (TypeError, ValueError):
                    continue
        if src.get("type") == "grid" and src.get("entity_energy_price") and CONF_PRICE_ENTITY not in out:
            out[CONF_PRICE_ENTITY] = src["entity_energy_price"]
    return out


def _solar_schema(hass: HomeAssistant, current: dict[str, Any]) -> vol.Schema:
    def suggested(key: str) -> dict:
        return {"suggested_value": current.get(key)}

    def number(lo: float, hi: float, step: float | str, unit: str | None = None) -> selector.NumberSelector:
        config = selector.NumberSelectorConfig(min=lo, max=hi, step=step, mode=selector.NumberSelectorMode.BOX)
        if unit:
            config["unit_of_measurement"] = unit
        return selector.NumberSelector(config)

    fields: dict[Any, Any] = {
        vol.Required(CONF_NAME, default=current.get(CONF_NAME, "")): selector.TextSelector(),
        vol.Required(CONF_PRODUCTION_ENTITY, description=suggested(CONF_PRODUCTION_ENTITY)): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor", device_class="energy")
        ),
        vol.Required(CONF_KWP, description=suggested(CONF_KWP)): number(0.05, 100000, 0.01, "kWp"),
        vol.Required(CONF_TILT, default=current.get(CONF_TILT, 30)): number(0, 90, 1, "°"),
        vol.Required(CONF_AZIMUTH, default=current.get(CONF_AZIMUTH, 180)): number(0, 360, 1, "°"),
        vol.Optional(CONF_INVERTER_KW, description=suggested(CONF_INVERTER_KW)): number(0.1, 100000, 0.1, "kW"),
        vol.Optional(CONF_VOLTAGE_ENTITY, description=suggested(CONF_VOLTAGE_ENTITY)): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor", device_class="voltage")
        ),
        vol.Optional(CONF_PANELS, description=suggested(CONF_PANELS)): number(1, 200, 1),
        vol.Optional(CONF_OPEN_METEO, default=bool(current.get(CONF_OPEN_METEO, True))): selector.BooleanSelector(),
        vol.Optional(CONF_TEMPERATURE_ENTITY, description=suggested(CONF_TEMPERATURE_ENTITY)): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
        ),
        vol.Optional(CONF_WEATHER_ENTITY, description=suggested(CONF_WEATHER_ENTITY)): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="weather")
        ),
        vol.Optional(CONF_PRICE_ENTITY, description=suggested(CONF_PRICE_ENTITY)): selector.EntitySelector(
            selector.EntitySelectorConfig(domain=["sensor", "input_number", "number"])
        ),
        vol.Optional(CONF_PRICE_FIXED, description=suggested(CONF_PRICE_FIXED)): number(
            0, 100, "any", f"{hass.config.currency}/kWh"
        ),
        vol.Optional(CONF_NOTIFY, default=current.get(CONF_NOTIFY) or []): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=_notify_services(hass), multiple=True, custom_value=True, mode=selector.SelectSelectorMode.DROPDOWN
            )
        ),
        vol.Optional(CONF_PAUSE_ENTITY, description=suggested(CONF_PAUSE_ENTITY)): selector.EntitySelector(
            selector.EntitySelectorConfig(domain=["input_boolean", "binary_sensor", "switch"])
        ),
        vol.Required(CONF_SENSITIVITY, default=current.get(CONF_SENSITIVITY, DEFAULT_SENSITIVITY)): selector.SelectSelector(
            selector.SelectSelectorConfig(options=SENSITIVITY_OPTIONS, translation_key="sensitivity", mode=selector.SelectSelectorMode.LIST)
        ),
    }
    return vol.Schema(fields)


SOLAR_OPTIONAL = (
    CONF_INVERTER_KW,
    CONF_VOLTAGE_ENTITY,
    CONF_PANELS,
    CONF_TEMPERATURE_ENTITY,
    CONF_WEATHER_ENTITY,
    CONF_PRICE_ENTITY,
    CONF_PRICE_FIXED,
    CONF_PAUSE_ENTITY,
)


def _solar_clean(user_input: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    data: dict[str, Any] = {
        CONF_SOURCE: SOURCE_SOLAR,
        CONF_KIND: KIND_SOLAR,
        CONF_NAME: (user_input.get(CONF_NAME) or "").strip(),
        CONF_PRODUCTION_ENTITY: user_input.get(CONF_PRODUCTION_ENTITY),
        CONF_KWP: user_input.get(CONF_KWP),
        CONF_TILT: user_input.get(CONF_TILT, 30),
        CONF_AZIMUTH: user_input.get(CONF_AZIMUTH, 180),
        CONF_OPEN_METEO: bool(user_input.get(CONF_OPEN_METEO, True)),
        CONF_NOTIFY: user_input.get(CONF_NOTIFY) or [],
        CONF_SENSITIVITY: user_input.get(CONF_SENSITIVITY, DEFAULT_SENSITIVITY),
    }
    for key in SOLAR_OPTIONAL:
        if user_input.get(key) not in (None, ""):
            data[key] = user_input[key]
    if not data[CONF_NAME]:
        return data, "no_name"
    if not data[CONF_PRODUCTION_ENTITY]:
        return data, "no_production"
    if not data[CONF_KWP] or float(data[CONF_KWP]) <= 0:
        return data, "no_kwp"
    return data, None


class WattWatchConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create a monitor."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="user", menu_options=[SOURCE_ENERGY_HOME, SOURCE_ENTITIES, SOURCE_SOLAR])

    async def async_step_energy_home(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._step(SOURCE_ENERGY_HOME, user_input)

    async def async_step_entities(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._step(SOURCE_ENTITIES, user_input)

    async def async_step_solar(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        pt = (self.hass.config.language or "").startswith("pt")
        current: dict[str, Any] = {CONF_NAME: "Painéis solares" if pt else "Solar panels"}
        current.update(await async_solar_defaults(self.hass))
        if user_input is not None:
            data, error = _solar_clean(user_input)
            if error:
                errors["base"] = error
                current = {**current, **data}
            else:
                await self.async_set_unique_id(f"solar:{data[CONF_PRODUCTION_ENTITY]}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=data[CONF_NAME], data=data)
        return self.async_show_form(step_id="solar", data_schema=_solar_schema(self.hass, current), errors=errors)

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
    CONF_ADV_SOILING_PCT: (1, 50, 0.5, "%"),
    CONF_ADV_RAIN_MM: (0.5, 100, 0.5, "mm"),
    CONF_ADV_FAULT_PCT: (3, 80, 1, "%"),
}


class WattWatchOptionsFlow(OptionsFlow):
    """Change a monitor."""

    _pending: dict[str, Any] | None = None

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        current = {**self.config_entry.data, **self.config_entry.options}
        source = current.get(CONF_SOURCE, SOURCE_ENTITIES)
        errors: dict[str, str] = {}
        if source == SOURCE_SOLAR:
            if user_input is not None:
                data, error = _solar_clean(user_input)
                if error:
                    errors["base"] = error
                    current = {**current, **data}
                else:
                    for key in ADVANCED_BY_KIND[KIND_SOLAR]:
                        if current.get(key) not in (None, ""):
                            data[key] = current[key]
                    if data[CONF_NAME] != self.config_entry.title:
                        self.hass.config_entries.async_update_entry(self.config_entry, title=data[CONF_NAME])
                    self._pending = data
                    return await self.async_step_advanced()
            return self.async_show_form(step_id="init_solar", data_schema=_solar_schema(self.hass, current), errors=errors)
        dashboard = await _dashboard_devices(self.hass)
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

    async def async_step_init_solar(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self.async_step_init(user_input)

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
