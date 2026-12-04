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

KIND_OPTIONS: Final = ["total", "always_on", "cycles"]
DEFAULT_KIND: Final = "total"

SOURCE_ENERGY_HOME: Final = "energy_home"  # home consumption from the Energy dashboard
SOURCE_ENTITIES: Final = "entities"  # one or more energy sensors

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
STATUS_NO_DATA: Final = "no_data"
STATUSES: Final = [STATUS_LEARNING, STATUS_MONITORING, STATUS_ANOMALY, STATUS_PAUSED, STATUS_NO_DATA]
