"""Data coordinator for a WattWatch monitor."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import logging
from typing import Any

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ENERGY_ENTITIES,
    CONF_EXCLUDE_ENTITIES,
    CONF_NAME,
    CONF_NOTIFY,
    CONF_PAUSE_ENTITY,
    CONF_SENSITIVITY,
    CONF_SOURCE,
    CONF_TEMPERATURE_ENTITY,
    DEFAULT_SENSITIVITY,
    DOMAIN,
    EVAL_MINUTE,
    EVENT_ANOMALY,
    HISTORY_DAYS,
    NOTIFY_ACTION_SNOOZE,
    SNOOZE_HOURS,
    SOURCE_ENERGY_HOME,
    STATUS_ANOMALY,
    STATUS_LEARNING,
    STATUS_MONITORING,
    STATUS_NO_DATA,
    STATUS_PAUSED,
    STORAGE_VERSION,
)
from .engine import (
    DETECTOR_BASE_LOAD,
    Analysis,
    Days,
    Engine,
    Finding,
    Temps,
    backtest,
    group_by_day,
    group_temps,
)
from .messages import format_message, format_title

_LOGGER = logging.getLogger(__name__)

BASE_LOAD_COOLDOWN = timedelta(days=14)


def energy_home_sources(prefs: dict | None) -> dict[str, int]:
    """Signed statistic ids that make up home consumption in the Energy dashboard.

    consumption = grid import - grid export + solar + battery discharge - battery charge
    Handles both the flat grid format and the legacy flow_from/flow_to lists.
    """
    signed: dict[str, int] = {}

    def add(stat_id: str | None, sign: int) -> None:
        if stat_id:
            signed[stat_id] = sign

    for src in (prefs or {}).get("energy_sources") or []:
        kind = src.get("type")
        if kind == "grid":
            add(src.get("stat_energy_from"), +1)
            add(src.get("stat_energy_to"), -1)
            for flow in src.get("flow_from") or []:
                add(flow.get("stat_energy_from"), +1)
            for flow in src.get("flow_to") or []:
                add(flow.get("stat_energy_to"), -1)
        elif kind == "solar":
            add(src.get("stat_energy_from"), +1)
        elif kind == "battery":
            add(src.get("stat_energy_from"), +1)
            add(src.get("stat_energy_to"), -1)
    return signed


async def async_energy_prefs(hass: HomeAssistant) -> dict | None:
    """Energy dashboard preferences, or None when unavailable."""
    try:
        from homeassistant.components.energy.data import async_get_manager  # noqa: PLC0415

        manager = await async_get_manager(hass)
        return manager.data
    except Exception as err:  # noqa: BLE001 - optional integration
        _LOGGER.debug("Energy dashboard preferences unavailable: %s", err)
        return None


@dataclass
class WattWatchData:
    """What the entities show."""

    status: str
    analysis: Analysis | None
    sources: dict[str, int] = field(default_factory=dict)
    hours_of_data: int = 0
    snoozed_until: datetime | None = None
    active: list[Finding] = field(default_factory=list)
    last_alert: dict[str, Any] | None = None


class WattWatchCoordinator(DataUpdateCoordinator[WattWatchData]):
    """Fetches hourly statistics, runs the engine and sends alerts."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, name=f"{DOMAIN} {entry.title}", config_entry=entry, update_interval=None)
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self._state: dict[str, Any] = {}
        self._unsubs: list[CALLBACK_TYPE] = []
        self.days: Days = {}
        self.temps: Temps | None = None

    # ------------------------------------------------------------- config

    @property
    def options(self) -> dict[str, Any]:
        return {**self.entry.data, **self.entry.options}

    @property
    def monitor_name(self) -> str:
        return self.options.get(CONF_NAME) or self.entry.title

    def engine(self) -> Engine:
        return Engine(sensitivity=self.options.get(CONF_SENSITIVITY, DEFAULT_SENSITIVITY))

    # -------------------------------------------------------------- setup

    async def async_setup(self) -> None:
        self._state = await self._store.async_load() or {}
        self._state.setdefault("alerted", {})
        self._state.setdefault("paused_days", [])
        self._unsubs.append(
            async_track_time_change(self.hass, self._scheduled_refresh, minute=EVAL_MINUTE, second=0)
        )
        self._unsubs.append(self.hass.bus.async_listen("mobile_app_notification_action", self._notification_action))

    async def async_shutdown(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        await super().async_shutdown()

    @callback
    def _scheduled_refresh(self, _now: datetime) -> None:
        self.hass.async_create_task(self.async_refresh())

    @callback
    def _notification_action(self, event: Event) -> None:
        if event.data.get("action") == f"{NOTIFY_ACTION_SNOOZE}{self.entry.entry_id}":
            self.hass.async_create_task(self.async_snooze())

    async def async_snooze(self, hours: int = SNOOZE_HOURS) -> None:
        self._state["snooze_until"] = (dt_util.utcnow() + timedelta(hours=hours)).isoformat()
        await self._store.async_save(self._state)
        if self.data:
            self.data.snoozed_until = self._snoozed_until()
            self.async_update_listeners()

    def _snoozed_until(self) -> datetime | None:
        raw = self._state.get("snooze_until")
        until = dt_util.parse_datetime(raw) if raw else None
        return until if until and until > dt_util.utcnow() else None

    # ------------------------------------------------------------ sources

    async def async_sources(self) -> dict[str, int]:
        opts = self.options
        signed: dict[str, int] = {}
        if opts.get(CONF_SOURCE) == SOURCE_ENERGY_HOME:
            signed.update(energy_home_sources(await async_energy_prefs(self.hass)))
        else:
            for entity_id in opts.get(CONF_ENERGY_ENTITIES) or []:
                signed[entity_id] = +1
        for entity_id in opts.get(CONF_EXCLUDE_ENTITIES) or []:
            signed[entity_id] = -1
        return signed

    async def async_fetch_days(self, sources: dict[str, int], days_back: int) -> tuple[Days, int]:
        """Hourly kWh per local day: sum of the signed sources."""
        end = dt_util.utcnow()
        start = (end - timedelta(days=days_back)).replace(minute=0, second=0, microsecond=0)
        recorder = get_instance(self.hass)

        async def fetch(stat_id: str) -> list[dict]:
            result = await recorder.async_add_executor_job(
                statistics_during_period,
                self.hass,
                start,
                end,
                {stat_id},
                "hour",
                {"energy": "kWh"},
                {"change"},
            )
            return result.get(stat_id, [])

        ids = list(sources)
        fetched = await asyncio.gather(*(fetch(i) for i in ids), return_exceptions=True)
        hours: dict[float, float] = {}
        positive_hours: set[float] = set()
        for stat_id, rows in zip(ids, fetched):
            if isinstance(rows, BaseException):
                _LOGGER.warning("%s: statistics for %s unavailable: %s", self.monitor_name, stat_id, rows)
                continue
            sign = sources[stat_id]
            for row in rows:
                change = row.get("change")
                if change is None:
                    continue
                ts = float(row["start"])
                hours[ts] = hours.get(ts, 0.0) + sign * float(change)
                if sign > 0:
                    positive_hours.add(ts)
        samples = [
            (dt_util.as_local(dt_util.utc_from_timestamp(ts)), max(0.0, kwh))
            for ts, kwh in sorted(hours.items())
            if ts in positive_hours
        ]
        return group_by_day(samples), len(samples)

    async def async_fetch_temps(self, days_back: int) -> Temps | None:
        """Hourly mean outdoor temperature per local day (optional)."""
        entity_id = self.options.get(CONF_TEMPERATURE_ENTITY)
        if not entity_id:
            return None
        end = dt_util.utcnow()
        start = (end - timedelta(days=days_back)).replace(minute=0, second=0, microsecond=0)
        try:
            result = await get_instance(self.hass).async_add_executor_job(
                statistics_during_period,
                self.hass,
                start,
                end,
                {entity_id},
                "hour",
                {"temperature": "°C"},
                {"mean"},
            )
        except Exception as err:  # noqa: BLE001 - temperature is optional
            _LOGGER.warning("%s: temperature statistics unavailable: %s", self.monitor_name, err)
            return None
        rows = result.get(entity_id, [])
        samples = [
            (dt_util.as_local(dt_util.utc_from_timestamp(float(r["start"]))), float(r["mean"]))
            for r in rows
            if r.get("mean") is not None
        ]
        return group_temps(samples) if samples else None

    # ------------------------------------------------------------- update

    def _paused_now(self) -> bool:
        entity_id = self.options.get(CONF_PAUSE_ENTITY)
        if not entity_id:
            return False
        state = self.hass.states.get(entity_id)
        return state is not None and state.state == STATE_ON

    def _excluded_days(self) -> set[date]:
        out = set()
        for raw in self._state.get("paused_days", []):
            try:
                out.add(date.fromisoformat(raw))
            except ValueError:
                continue
        return out

    async def _async_update_data(self) -> WattWatchData:
        now = dt_util.now()
        paused = self._paused_now()
        if paused:
            today = now.date().isoformat()
            if today not in self._state["paused_days"]:
                self._state["paused_days"].append(today)
            cutoff = (now.date() - timedelta(days=HISTORY_DAYS + 40)).isoformat()
            self._state["paused_days"] = [d for d in self._state["paused_days"] if d >= cutoff]

        sources = await self.async_sources()
        if not sources:
            return WattWatchData(status=STATUS_NO_DATA, analysis=None, sources=sources)
        self.days, count = await self.async_fetch_days(sources, HISTORY_DAYS)
        self.temps = await self.async_fetch_temps(HISTORY_DAYS)
        if count == 0:
            return WattWatchData(status=STATUS_NO_DATA, analysis=None, sources=sources, hours_of_data=0)

        analysis = await self.hass.async_add_executor_job(
            self.engine().analyse, self.days, now, self._excluded_days(), self.temps
        )
        last_alert = self._state.get("last_alert")
        if not paused:
            await self._handle_findings(analysis.findings)
            last_alert = self._state.get("last_alert")
        await self._store.async_save(self._state)

        if paused:
            status = STATUS_PAUSED
        elif analysis.findings:
            status = STATUS_ANOMALY
        elif analysis.learning:
            status = STATUS_LEARNING
        else:
            status = STATUS_MONITORING
        return WattWatchData(
            status=status,
            analysis=analysis,
            sources=sources,
            hours_of_data=count,
            snoozed_until=self._snoozed_until(),
            active=list(analysis.findings),
            last_alert=last_alert,
        )

    async def _handle_findings(self, findings: list[Finding]) -> None:
        alerted: dict[str, str] = self._state["alerted"]
        now = dt_util.utcnow()
        for finding in findings:
            if finding.key in alerted:
                continue
            alerted[finding.key] = now.isoformat()
            if finding.detector == DETECTOR_BASE_LOAD:
                last = self._state.get("last_base_alert")
                last_dt = dt_util.parse_datetime(last) if last else None
                if last_dt and now - last_dt < BASE_LOAD_COOLDOWN:
                    continue  # same rise still going on, already told
                self._state["last_base_alert"] = now.isoformat()
            await self._alert(finding)
        cutoff = (now - timedelta(days=90)).isoformat()
        self._state["alerted"] = {k: v for k, v in alerted.items() if v >= cutoff}

    async def _alert(self, finding: Finding) -> None:
        language = self.hass.config.language or "en"
        title = format_title(self.monitor_name, language)
        message = format_message(self.monitor_name, finding, language)
        snoozed = self._snoozed_until() is not None
        self._state["last_alert"] = {"at": dt_util.utcnow().isoformat(), "message": message, **finding.as_dict()}
        self.hass.bus.async_fire(
            EVENT_ANOMALY,
            {
                "entry_id": self.entry.entry_id,
                "monitor": self.monitor_name,
                "title": title,
                "message": message,
                "snoozed": snoozed,
                **finding.as_dict(),
            },
        )
        if snoozed:
            return
        await self._send(title, message, language)

    async def async_test_notification(self) -> None:
        """Send a sample alert to the configured targets (no event is fired)."""
        language = self.hass.config.language or "en"
        pt = language.startswith("pt")
        message = (
            "Notificação de teste do WattWatch. Se a estás a ver, os alertas deste monitor chegam aqui."
            if pt
            else "WattWatch test notification. If you can see this, alerts from this monitor arrive here."
        )
        await self._send(format_title(self.monitor_name, language), message, language)

    async def _send(self, title: str, message: str, language: str) -> None:
        for service in self.options.get(CONF_NOTIFY) or []:
            data: dict[str, Any] = {"title": title, "message": message}
            if service.startswith("mobile_app_"):
                data["data"] = {
                    "tag": f"wattwatch-{self.entry.entry_id}",
                    "group": "wattwatch",
                    "actions": [
                        {
                            "action": f"{NOTIFY_ACTION_SNOOZE}{self.entry.entry_id}",
                            "title": "Silenciar 24h" if language.startswith("pt") else "Snooze 24h",
                        }
                    ],
                }
            try:
                await self.hass.services.async_call("notify", service, data, blocking=True)
            except Exception as err:  # noqa: BLE001 - one bad target must not stop the others
                _LOGGER.warning("%s: notify.%s failed: %s", self.monitor_name, service, err)

    # -------------------------------------------------------- diagnostics

    async def async_backtest(self, days_back: int = 30) -> list[dict[str, Any]]:
        """Which alerts the current settings would have given in the last days."""
        sources = await self.async_sources()
        days, _ = await self.async_fetch_days(sources, days_back + HISTORY_DAYS)
        temps = await self.async_fetch_temps(days_back + HISTORY_DAYS)
        now = dt_util.now().replace(minute=EVAL_MINUTE, second=0, microsecond=0)
        start = now - timedelta(days=days_back)
        found = await self.hass.async_add_executor_job(
            backtest, self.engine(), days, start, now, self._excluded_days(), temps
        )
        return [f.as_dict() for f in found]
