"""Constants for WattWatch."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "wattwatch"

CONF_NAME: Final = "name"
CONF_SOURCE: Final = "source"
CONF_ENERGY_ENTITIES: Final = "energy_entities"
CONF_EXCLUDE_ENTITIES: Final = "exclude_entities"
CONF_NOTIFY: Final = "notify_services"
CONF_PAUSE_ENTITY: Final = "pause_entity"
CONF_SENSITIVITY: Final = "sensitivity"
CONF_TEMPERATURE_ENTITY: Final = "temperature_entity"
CONF_KIND: Final = "kind"
CONF_POWER_ENTITY: Final = "power_entity"
CONF_OCCUPANCY: Final = "occupancy_entities"
CONF_HOLIDAY_CALENDAR: Final = "holiday_calendar"
CONF_HOLIDAY_KEYWORD: Final = "holiday_keyword"
CONF_AWAY_IGNORE: Final = "away_ignore_entities"  # appliances that may run while nobody is home
CONF_TEMPERATURE_LOCATION: Final = "temperature_location"  # outdoor | appliance
CONF_DRIFT: Final = "drift_enabled"  # watch for slow wear (appliances with a thermostat)
TEMPERATURE_LOCATIONS: Final = ["outdoor", "appliance"]

# Solar panels
CONF_PRODUCTION_ENTITY: Final = "production_entity"  # energy produced (kWh, long-term statistics)
CONF_VOLTAGE_ENTITY: Final = "voltage_entity"  # string voltage (optional)
CONF_PANELS: Final = "panels_in_string"
CONF_KWP: Final = "kwp"
CONF_TILT: Final = "tilt"
CONF_AZIMUTH: Final = "azimuth"  # degrees from north, 180 = south
CONF_INVERTER_KW: Final = "inverter_kw"
CONF_OPEN_METEO: Final = "open_meteo"
CONF_WEATHER_ENTITY: Final = "weather_entity"
CONF_PRICE_ENTITY: Final = "price_entity"
CONF_PRICE_FIXED: Final = "price_fixed"

# Advanced limits (options flow). Empty = from the sensitivity.
CONF_ADV_AWAY_W: Final = "away_extra_w"
CONF_ADV_HOME_W: Final = "home_extra_w"
CONF_ADV_DAILY_KWH: Final = "daily_extra_kwh"
CONF_ADV_BASE_W: Final = "base_extra_w"
CONF_ADV_STOPPED_H: Final = "stopped_hours"
CONF_ADV_CYCLE_MIN: Final = "cycle_limit_minutes"
CONF_ADV_SOILING_PCT: Final = "soiling_pct"
CONF_ADV_RAIN_MM: Final = "rain_cleans_mm"
CONF_ADV_FAULT_PCT: Final = "drop_pct"
ADVANCED_BY_KIND: Final = {
    "total": [CONF_ADV_AWAY_W, CONF_ADV_HOME_W, CONF_ADV_DAILY_KWH, CONF_ADV_BASE_W],
    "always_on": [CONF_ADV_DAILY_KWH, CONF_ADV_BASE_W, CONF_ADV_STOPPED_H],
    "cycles": [CONF_ADV_CYCLE_MIN],
    "solar": [CONF_ADV_SOILING_PCT, CONF_ADV_RAIN_MM, CONF_ADV_FAULT_PCT],
}

KIND_OPTIONS: Final = ["total", "always_on", "cycles"]
KIND_SOLAR: Final = "solar"  # solar panels (own menu entry)
DEFAULT_KIND: Final = "total"

SOURCE_ENERGY_HOME: Final = "energy_home"  # home consumption from the Energy dashboard
SOURCE_ENTITIES: Final = "entities"  # one or more energy sensors
SOURCE_SOLAR: Final = "solar"  # solar panels

SENSITIVITY_OPTIONS: Final = ["low", "normal", "high"]
DEFAULT_SENSITIVITY: Final = "low"

# Hourly long-term statistics are compiled a few seconds after the hour;
# evaluate a bit later to be sure the last hour is in.
EVAL_MINUTE: Final = 12
HISTORY_DAYS: Final = 50  # lookback (42) + margin
CYCLE_HISTORY_DAYS: Final = 30  # 5-minute statistics (kept as long as the recorder keeps history)
CYCLE_MERGE_MINUTES: Final = 15

EVENT_ANOMALY: Final = f"{DOMAIN}_anomaly"
NOTIFY_ACTION_SNOOZE: Final = "WATTWATCH_SNOOZE_"
NOTIFY_ACTION_NORMAL: Final = "WATTWATCH_NORMAL_"
TOLERANCE_STEP: Final = 1.25  # each "It's normal" widens the margins by 25%
TOLERANCE_MAX: Final = 3.0
TOLERANCE_HALF_LIFE_DAYS: Final = 30
SNOOZE_HOURS: Final = 24

STORAGE_VERSION: Final = 1

STATUS_LEARNING: Final = "learning"
STATUS_MONITORING: Final = "monitoring"
STATUS_ANOMALY: Final = "anomaly"
STATUS_PAUSED: Final = "paused"
STATUS_HOLIDAY: Final = "holiday"
STATUS_NO_DATA: Final = "no_data"
STATUSES: Final = [STATUS_LEARNING, STATUS_MONITORING, STATUS_ANOMALY, STATUS_HOLIDAY, STATUS_PAUSED, STATUS_NO_DATA]
