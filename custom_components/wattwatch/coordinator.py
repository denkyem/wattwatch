"""Data coordinator for a WattWatch monitor."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import logging
from typing import Any
import unicodedata

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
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
    CONF_PRODUCTION_ENTITY,
    CONF_SENSITIVITY,
    CONF_SOURCE,
    CONF_TEMPERATURE_ENTITY,
    CONF_TEMPERATURE_LOCATION,
    CONF_DRIFT,
    CYCLE_HISTORY_DAYS,
    CYCLE_MERGE_MINUTES,
    DEFAULT_KIND,
    DEFAULT_SENSITIVITY,
    DOMAIN,
    EVAL_MINUTE,
    EVENT_ANOMALY,
    HISTORY_DAYS,
    KIND_SOLAR,
    NOTIFY_ACTION_NORMAL,
    NOTIFY_ACTION_SNOOZE,
    SNOOZE_HOURS,
    SOURCE_ENERGY_HOME,
    STATUS_ANOMALY,
    STATUS_HOLIDAY,
    STATUS_LEARNING,
    STATUS_MONITORING,
    STATUS_NO_DATA,
    STATUS_PAUSED,
    STORAGE_VERSION,
    TOLERANCE_HALF_LIFE_DAYS,
    TOLERANCE_MAX,
    TOLERANCE_STEP,
)
from .engine import (
    DETECTOR_CYCLE_LONG,
    DETECTOR_DAILY,
    DETECTOR_DAILY_FINAL,
    DETECTOR_HOUR,
    DETECTOR_STOPPED,
    Feedback,
    Overrides,
    DETECTOR_RUNNING_LONG,
    KIND_ALWAYS_ON,
    KIND_CYCLES,
    CycleProfile,
    check_cycles,
    find_cycles,
    learn_cycles,
    power_threshold,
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
from .drift import (
    DETECTOR_DRIFT,
    INDICATOR_NIGHT_W,
    INDICATOR_REHEATS,
    KEEP_DAYS as DRIFT_KEEP_DAYS,
    THRESHOLDS as DRIFT_THRESHOLDS,
    DriftResult,
    daily_temperature,
    evaluate as drift_evaluate,
    maintenance_reheats,
    night_power,
)
from .messages import format_message, format_title
from .solar import SOLAR_DETECTORS
from .solar_monitor import SolarMonitor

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


HOME_STATES = {"home", "on"}


def occupancy_by_hour(history_result: dict, entity_ids: list[str], start: datetime, end: datetime) -> Temps:
    """Mean number of the chosen people at home in each local clock hour."""
    totals: dict[datetime, float] = {}
    for entity_id in entity_ids:
        rows = history_result.get(entity_id) or []
        changes: list[tuple[datetime, bool]] = []
        for row in rows:
            if isinstance(row, dict):
                state, when = row.get("state"), row.get("last_changed")
                when = dt_util.parse_datetime(when) if isinstance(when, str) else when
            else:
                state, when = row.state, row.last_changed
            if when is None or state in ("unavailable", "unknown"):
                continue
            changes.append((max(when, start), state in HOME_STATES))
        if not changes:
            continue
        changes.sort()
        changes.append((end, changes[-1][1]))
        for (t0, home), (t1, _) in zip(changes, changes[1:]):
            if not home or t1 <= t0:
                continue
            t = t0
            while t < t1:
                hour = t.replace(minute=0, second=0, microsecond=0)
                nxt = min(hour + timedelta(hours=1), t1)
                totals[hour] = totals.get(hour, 0.0) + (nxt - t).total_seconds() / 3600
                t = nxt
    occ: Temps = {}
    hour = start.replace(minute=0, second=0, microsecond=0)
    while hour < end:
        local = dt_util.as_local(hour)
        slots = occ.setdefault(local.date(), [None] * 24)
        slots[local.hour] = round(totals.get(hour, 0.0), 3)
        hour += timedelta(hours=1)
    return occ


def _fold(text: str) -> str:
    """Lower case without accents, so "ferias" matches "Férias"."""
    return "".join(c for c in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(c)).casefold()


def default_holiday_keyword(language: str | None) -> str:
    return "Férias" if (language or "").lower().startswith("pt") else "Vacation"


def holiday_days(events: list[dict], keyword: str, now: datetime) -> tuple[set[date], bool]:
    """Days covered by calendar events whose title contains the keyword, and whether one is on now.

    All-day events end on the day after their last day (calendar convention);
    a timed event covers every day it touches.
    """
    word = _fold(keyword).strip()
    days: set[date] = set()
    on_now = False
    if not word:
        return days, on_now
    for event in events:
        if word not in _fold(str(event.get("summary") or "")):
            continue
        raw_start, raw_end = str(event.get("start") or ""), str(event.get("end") or "")
        if "T" not in raw_start and len(raw_start) == 10:
            try:
                first = date.fromisoformat(raw_start)
                last = date.fromisoformat(raw_end) - timedelta(days=1) if raw_end else first
            except ValueError:
                continue
            last = max(last, first)
            on_now = on_now or first <= now.date() <= last
        else:
            start_dt, end_dt = dt_util.parse_datetime(raw_start), dt_util.parse_datetime(raw_end)
            if start_dt is None:
                continue
            end_dt = end_dt or start_dt
            on_now = on_now or start_dt <= now <= end_dt
            first = dt_util.as_local(start_dt).date()
            local_end = dt_util.as_local(end_dt)
            last = local_end.date()
            if local_end.time() == datetime.min.time() and last > first:
                last -= timedelta(days=1)  # ends at midnight: that day is not touched
        d = first
        while d <= last:
            days.add(d)
            d += timedelta(days=1)
    return days, on_now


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
        self.occupancy: Temps | None = None
        self.cycle_profile: CycleProfile | None = None
        self.recent_cycles: list[dict[str, Any]] = []
        self._run_start: datetime | None = None  # live cycle tracking (cycles monitors)
        self._last_above: datetime | None = None
        self._live_findings: list[Finding] = []
        self.holidays: set[date] = set()  # days marked as holidays in the calendar
        self.on_holiday = False
        self.ignored: Days | None = None  # appliances allowed to run while nobody is home
        self.drift: DriftResult | None = None  # slow wear (appliances with a thermostat)
        self._cycles: list = []  # last cycles found (cycles monitors), for the slow-wear indicator
        self._drift_finding: Finding | None = None
        self.solar: SolarMonitor | None = None
        if {**entry.data, **entry.options}.get(CONF_KIND) == KIND_SOLAR:
            self.solar = SolarMonitor(self)

    # ------------------------------------------------------------- config

    @property
    def options(self) -> dict[str, Any]:
        return {**self.entry.data, **self.entry.options}

    @property
    def is_solar(self) -> bool:
        return self.solar is not None

    @property
    def monitor_name(self) -> str:
        return self.options.get(CONF_NAME) or self.entry.title

    def engine(self) -> Engine:
        return Engine(
            sensitivity=self.options.get(CONF_SENSITIVITY, DEFAULT_SENSITIVITY),
            kind=self.options.get(CONF_KIND, DEFAULT_KIND),
            feedback=self.feedback(),
            overrides=self.overrides(),
        )

    def overrides(self) -> Overrides:
        o = self.options

        def num(key: str) -> float | None:
            value = o.get(key)
            try:
                return float(value) if value not in (None, "") and float(value) > 0 else None
            except (TypeError, ValueError):
                return None

        return Overrides(
            away_extra_w=num(CONF_ADV_AWAY_W),
            home_extra_w=num(CONF_ADV_HOME_W),
            daily_extra_kwh=num(CONF_ADV_DAILY_KWH),
            base_extra_w=num(CONF_ADV_BASE_W),
            stopped_hours=num(CONF_ADV_STOPPED_H),
            cycle_limit_minutes=num(CONF_ADV_CYCLE_MIN),
        )

    # ----------------------------------------------------------- feedback

    def _tolerance_now(self, group: str) -> float:
        raw = (self._state.get("feedback", {}).get("tolerance") or {}).get(group)
        if not raw:
            return 1.0
        at = dt_util.parse_datetime(raw.get("at", "")) or dt_util.utcnow()
        age = max(0.0, (dt_util.utcnow() - at).total_seconds() / 86400)
        return 1.0 + (float(raw.get("factor", 1.0)) - 1.0) * 0.5 ** (age / TOLERANCE_HALF_LIFE_DAYS)

    def feedback(self) -> Feedback:
        fb = self._state.get("feedback", {})
        base_from = None
        if fb.get("base_from"):
            try:
                base_from = date.fromisoformat(fb["base_from"])
            except ValueError:
                base_from = None
        return Feedback(
            tolerance={g: self._tolerance_now(g) for g in (DETECTOR_DAILY, DETECTOR_HOUR)},
            base_from=base_from,
            cycle_accept_minutes=fb.get("cycle_accept_minutes"),
        )

    async def async_mark_normal(self, key: str | None = None) -> bool:
        """Teach the monitor that the last (or given) alert was normal."""
        last = self._state.get("last_alert") or {}
        if key is None:
            key = last.get("key")
        if not key:
            return False
        detector = last.get("detector") if last.get("key") == key else key.split(":", 1)[0]
        fb = self._state.setdefault("feedback", {})
        now = dt_util.utcnow()
        if detector in (DETECTOR_DAILY, DETECTOR_DAILY_FINAL, DETECTOR_HOUR):
            group = DETECTOR_HOUR if detector == DETECTOR_HOUR else DETECTOR_DAILY
            factor = min(TOLERANCE_MAX, self._tolerance_now(group) * TOLERANCE_STEP)
            fb.setdefault("tolerance", {})[group] = {"factor": round(factor, 3), "at": now.isoformat()}
        elif detector == DETECTOR_BASE_LOAD:
            fb["base_from"] = key.split(":", 1)[1][:10]
        elif detector in (DETECTOR_RUNNING_LONG, DETECTOR_CYCLE_LONG):
            minutes = float(last.get("value") or 0) if last.get("key") == key else 0.0
            if self._live_findings and self._live_findings[0].key == key:
                minutes = max(minutes, float(self._live_findings[0].value))
            fb["cycle_accept_minutes"] = max(float(fb.get("cycle_accept_minutes") or 0), minutes)
        elif detector in SOLAR_DETECTORS and self.solar is not None:
            self.solar.accept(key, last if last.get("key") == key else None)
        elif detector == DETECTOR_DRIFT:
            state = self._state.setdefault("drift", {})
            if self.drift and self.drift.current is not None:
                state["accepted"] = round(self.drift.current, 3)
            state["alerted"] = None
            self._drift_finding = None
        # DETECTOR_STOPPED: nothing to learn, the stop was intended
        for item in self._state.get("history", []):
            if item.get("key") == key:
                item["normal"] = True
        acknowledged: list[str] = self._state.setdefault("acknowledged", [])
        if key not in acknowledged:
            acknowledged.append(key)
            self._state["acknowledged"] = acknowledged[-100:]
        await self._store.async_save(self._state)
        self._live_findings = [f for f in self._live_findings if f.key != key]
        await self.async_refresh()
        return True

    async def async_cleaned(self) -> None:
        """Solar panels: they were cleaned today (the soiling starts again from zero)."""
        if self.solar is None:
            return
        await self.solar.async_cleaned()
        await self._store.async_save(self._state)
        await self.async_refresh()

    def _not_acknowledged(self, findings: list[Finding]) -> list[Finding]:
        ack = set(self._state.get("acknowledged", []))
        return [f for f in findings if f.key not in ack]

    @property
    def current_cycle_minutes(self) -> float | None:
        if self._run_start is None:
            return None
        return round((dt_util.now() - self._run_start).total_seconds() / 60, 0)

    # -------------------------------------------------------------- setup

    async def async_setup(self) -> None:
        self._state = await self._store.async_load() or {}
        self._state.setdefault("alerted", {})
        self._state.setdefault("paused_days", [])
        last = self._state.get("last_alert")
        if "history" not in self._state and isinstance(last, dict) and last.get("key"):
            # monitors created before 0.5 only kept the last alert
            self._state["history"] = [
                {
                    "at": last.get("at"),
                    "key": last.get("key"),
                    "detector": last.get("detector"),
                    "message": last.get("message"),
                    "value": last.get("value"),
                    "expected": last.get("expected"),
                    "unit": last.get("unit"),
                    "critical": last.get("critical", False),
                    "normal": last.get("key") in self._state.get("acknowledged", []),
                }
            ]
        self._unsubs.append(
            async_track_time_change(self.hass, self._scheduled_refresh, minute=EVAL_MINUTE, second=0)
        )
        self._unsubs.append(self.hass.bus.async_listen("mobile_app_notification_action", self._notification_action))
        power = self.options.get(CONF_POWER_ENTITY)
        if self.options.get(CONF_KIND) == KIND_CYCLES and power:
            self._unsubs.append(async_track_state_change_event(self.hass, [power], self._power_changed))
            self._unsubs.append(async_track_time_interval(self.hass, self._check_running, timedelta(minutes=1)))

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
        action = event.data.get("action")
        if action == f"{NOTIFY_ACTION_SNOOZE}{self.entry.entry_id}":
            self.hass.async_create_task(self.async_snooze())
        elif action == f"{NOTIFY_ACTION_NORMAL}{self.entry.entry_id}":
            self.hass.async_create_task(self.async_mark_normal())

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

    # ------------------------------------------------------- live cycles

    @callback
    def _power_changed(self, event: Event) -> None:
        state = event.data.get("new_state")
        if state is None or self.cycle_profile is None:
            return
        try:
            watts = float(state.state)
        except (TypeError, ValueError):
            return
        now = dt_util.now()
        if watts > self.cycle_profile.threshold_w:
            if self._run_start is None or (
                self._last_above and now - self._last_above > timedelta(minutes=CYCLE_MERGE_MINUTES)
            ):
                self._run_start = now
            self._last_above = now

    @callback
    def _check_running(self, _now: datetime) -> None:
        profile = self.cycle_profile
        if profile is None or self._run_start is None or self._last_above is None:
            return
        now = dt_util.now()
        if now - self._last_above > timedelta(minutes=CYCLE_MERGE_MINUTES):
            self._run_start = None  # the cycle ended
            if self._live_findings:
                self._live_findings = []
                self._publish_active()
            return
        minutes = (now - self._run_start).total_seconds() / 60
        if not profile.limit_minutes or profile.confidence < 0.75 or minutes < profile.limit_minutes:
            return
        if self._paused_now():
            return
        key = f"{DETECTOR_RUNNING_LONG}:{self._run_start.strftime('%Y-%m-%dT%H:%M')}"
        if any(f.key == key for f in self._live_findings):
            return
        finding = Finding(
            key=key,
            detector=DETECTOR_RUNNING_LONG,
            day=self._run_start.date(),
            value=round(minutes, 0),
            expected=round(profile.typical_minutes or 0, 0),
            unit="min",
            deviation_pct=round((minutes / profile.typical_minutes - 1) * 100, 0) if profile.typical_minutes else 0.0,
            context={"limit_minutes": profile.limit_minutes, "start": self._run_start.isoformat()},
        )
        self._live_findings = [finding]
        self.hass.async_create_task(self._live_alert(finding))

    async def _live_alert(self, finding: Finding) -> None:
        await self._handle_findings([finding])
        await self._store.async_save(self._state)
        self._publish_active()

    @callback
    def _publish_active(self) -> None:
        if not self.data:
            return
        base = [f for f in (self.data.analysis.findings if self.data.analysis else [])]
        self.data.active = self._not_acknowledged(
            base + [f for f in self._live_findings if f.key not in {b.key for b in base}]
        )
        self.data.last_alert = self._state.get("last_alert")
        if self.data.status != STATUS_PAUSED:
            self.data.status = self._status(self.data.active, self.data.analysis)
        self.async_update_listeners()

    async def async_fetch_power(self, days_back: int) -> list[tuple[datetime, float]]:
        """5-minute mean power of the appliance (W)."""
        entity_id = self.options.get(CONF_POWER_ENTITY)
        if not entity_id:
            return []
        end = dt_util.utcnow()
        start = end - timedelta(days=days_back)
        try:
            result = await get_instance(self.hass).async_add_executor_job(
                statistics_during_period,
                self.hass,
                start,
                end,
                {entity_id},
                "5minute",
                {"power": "W"},
                {"mean"},
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("%s: power statistics unavailable: %s", self.monitor_name, err)
            return []
        return [
            (dt_util.as_local(dt_util.utc_from_timestamp(float(r["start"]))), float(r["mean"]))
            for r in result.get(entity_id, [])
            if r.get("mean") is not None
        ]

    async def _async_cycles(self, now: datetime) -> list[Finding]:
        samples = await self.async_fetch_power(CYCLE_HISTORY_DAYS)
        if not samples:
            self.cycle_profile = None
            return []
        threshold = power_threshold(samples)
        cycles = find_cycles(samples, threshold, merge_gap_minutes=CYCLE_MERGE_MINUTES)
        self._cycles = cycles
        profile = learn_cycles(cycles, threshold, now)
        accept = self.feedback().cycle_accept_minutes
        if accept and profile.limit_minutes:
            profile.limit_minutes = round(max(profile.limit_minutes, accept * 1.2), 1)
        manual = self.overrides().cycle_limit_minutes
        if manual:
            profile.limit_minutes = manual
        self.cycle_profile = profile
        self.recent_cycles = [
            {
                "start": c.start.isoformat(),
                "minutes": round(c.minutes, 0),
                "kwh": round(c.energy_kwh, 3),
                "ongoing": c.ongoing,
            }
            for c in cycles[-30:]
        ]
        if cycles and cycles[-1].ongoing and self._run_start is None:
            self._run_start = cycles[-1].start
            self._last_above = max(self._last_above or cycles[-1].end, cycles[-1].end)
        # running_long is handled live; here only finished cycles
        return [
            f
            for f in check_cycles(cycles, profile, now, self.engine().thresholds, accept_minutes=accept)
            if f.detector != DETECTOR_RUNNING_LONG
        ]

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

    async def async_fetch_occupancy(self, days_back: int) -> Temps | None:
        """People at home per local hour (sum over the chosen people), from history."""
        entity_ids = self.options.get(CONF_OCCUPANCY) or []
        if not entity_ids:
            return None
        from homeassistant.components.recorder import history  # noqa: PLC0415

        end = dt_util.utcnow()
        start = (end - timedelta(days=days_back)).replace(minute=0, second=0, microsecond=0)
        try:
            result = await get_instance(self.hass).async_add_executor_job(
                lambda: history.get_significant_states(
                    self.hass,
                    start,
                    end,
                    entity_ids,
                    significant_changes_only=False,
                    minimal_response=True,
                    no_attributes=True,
                    include_start_time_state=True,
                )
            )
        except Exception as err:  # noqa: BLE001 - occupancy is optional
            _LOGGER.warning("%s: occupancy history unavailable: %s", self.monitor_name, err)
            return None
        return occupancy_by_hour(result, entity_ids, start, end)

    # ------------------------------------------------------------- update

    def _paused_now(self) -> bool:
        entity_id = self.options.get(CONF_PAUSE_ENTITY)
        if not entity_id:
            return False
        state = self.hass.states.get(entity_id)
        return state is not None and state.state == STATE_ON

    @property
    def uses_holidays(self) -> bool:
        """Cycles monitors keep watching during holidays: an appliance set to start later is normal."""
        return bool(self.options.get(CONF_HOLIDAY_CALENDAR)) and self.options.get(CONF_KIND, DEFAULT_KIND) != KIND_CYCLES

    async def async_fetch_holidays(self, now: datetime) -> None:
        """Holiday days of the learning window (and whether today is one) from the calendar."""
        if not self.uses_holidays:
            self.holidays, self.on_holiday = set(), False
            return
        entity_id = self.options[CONF_HOLIDAY_CALENDAR]
        keyword = self.options.get(CONF_HOLIDAY_KEYWORD) or default_holiday_keyword(self.hass.config.language)
        try:
            response = await self.hass.services.async_call(
                "calendar",
                "get_events",
                {
                    "entity_id": entity_id,
                    "start_date_time": (now - timedelta(days=HISTORY_DAYS + 1)).isoformat(),
                    "end_date_time": (now + timedelta(days=1)).isoformat(),
                },
                blocking=True,
                return_response=True,
            )
            events = ((response or {}).get(entity_id) or {}).get("events") or []
        except Exception as err:  # noqa: BLE001 - keep the last known holidays
            _LOGGER.warning("%s: holiday calendar %s unavailable: %s", self.monitor_name, entity_id, err)
            known = set()
            for raw in self._state.get("holiday_days", []):
                try:
                    known.add(date.fromisoformat(raw))
                except ValueError:
                    continue
            self.holidays, self.on_holiday = known, now.date() in known
            return
        self.holidays, self.on_holiday = holiday_days(events, keyword, now)
        self._state["holiday_days"] = sorted(d.isoformat() for d in self.holidays)

    async def async_fetch_ignored(self) -> None:
        """Hourly use of the appliances that may run while nobody is home."""
        ids = self.options.get(CONF_AWAY_IGNORE) or []
        if not ids or self.options.get(CONF_KIND, DEFAULT_KIND) != "total":
            self.ignored = None
            return
        self.ignored, _ = await self.async_fetch_days({i: +1 for i in ids}, HISTORY_DAYS)

    def _status(self, active: list[Finding], analysis: Analysis | None) -> str:
        if self._paused_now():
            return STATUS_PAUSED
        if active:
            return STATUS_ANOMALY
        if self.on_holiday and self.uses_holidays:
            return STATUS_HOLIDAY
        if analysis and analysis.learning:
            return STATUS_LEARNING
        return STATUS_MONITORING

    # ------------------------------------------------------------ slow wear

    @property
    def uses_drift(self) -> bool:
        kind = self.options.get(CONF_KIND, DEFAULT_KIND)
        if not self.options.get(CONF_DRIFT) or kind not in (KIND_ALWAYS_ON, KIND_CYCLES):
            return False
        return kind != KIND_CYCLES or bool(self.options.get(CONF_POWER_ENTITY))

    @property
    def drift_indicator(self) -> str:
        return INDICATOR_REHEATS if self.options.get(CONF_KIND) == KIND_CYCLES else INDICATOR_NIGHT_W

    async def _async_drift(self, now: datetime, sources: dict[str, int], paused: bool) -> list[Finding]:
        """Keep the daily slow-wear indicator and compare it with last year and the months before."""
        if not self.uses_drift:
            self.drift = None
            return []
        indicator = self.drift_indicator
        state = self._state.get("drift") or {}
        if state.get("indicator") != indicator:
            state = {"indicator": indicator, "days": {}}
        stored: dict[str, list] = state.setdefault("days", {})
        first = not stored
        location = self.options.get(CONF_TEMPERATURE_LOCATION, "outdoor")

        if indicator == INDICATOR_NIGHT_W:
            days = self.days
            if first:  # the hourly long-term statistics go back a long way: fill the past
                days, _ = await self.async_fetch_days(sources, DRIFT_KEEP_DAYS // 2)
            values = night_power(days)
        else:
            values = maintenance_reheats(self._cycles)
        temps = self.temps
        temp_entity = self.options.get(CONF_TEMPERATURE_ENTITY)
        if (temp_entity, location) != (state.get("temp_entity"), state.get("temp_location")):
            # temperature added or changed: redo the temperature of every stored day
            for item in stored.values():
                item[1] = None
            state["temp_entity"], state["temp_location"] = temp_entity, location
            first = True
        if first and temp_entity:
            oldest = min((k for k in stored), default=None)
            span = 40
            if indicator == INDICATOR_NIGHT_W:
                span = DRIFT_KEEP_DAYS // 2
            if oldest:
                try:
                    span = max(span, (now.date() - date.fromisoformat(oldest)).days + 2)
                except ValueError:
                    pass
            temps = await self.async_fetch_temps(min(span, DRIFT_KEEP_DAYS))
        day_temps = daily_temperature(temps, location)

        today = now.date()
        excluded = self._excluded_days()
        for day, value in values.items():
            if day >= today or day in excluded:
                continue
            temp = day_temps.get(day)
            stored[day.isoformat()] = [round(value, 3), None if temp is None else round(temp, 2)]
        for key, item in stored.items():  # a temperature that arrived later
            if item[1] is None:
                try:
                    temp = day_temps.get(date.fromisoformat(key))
                except ValueError:
                    continue
                if temp is not None:
                    item[1] = round(temp, 2)
        cutoff = (today - timedelta(days=DRIFT_KEEP_DAYS)).isoformat()
        state["days"] = {k: v for k, v in sorted(stored.items()) if k >= cutoff}
        self._state["drift"] = state

        history: dict[date, tuple[float, float | None]] = {}
        for key, (value, temp) in state["days"].items():
            try:
                history[date.fromisoformat(key)] = (value, temp)
            except ValueError:
                continue
        sensitivity = self.options.get(CONF_SENSITIVITY, DEFAULT_SENSITIVITY)
        result = await self.hass.async_add_executor_job(
            drift_evaluate,
            history,
            indicator,
            today,
            sensitivity,
            location,
            state.get("accepted"),
            state.get("alerted"),
        )
        self.drift = result
        threshold = DRIFT_THRESHOLDS.get(sensitivity, DRIFT_THRESHOLDS["low"]) * 100
        if state.get("alerted") and result.deviation_pct is not None and result.deviation_pct < threshold / 2:
            state["alerted"] = None  # back to normal: a new rise will be told again
        if self._drift_finding and self._drift_finding.day != today:
            self._drift_finding = None
        if result.triggered and not paused:
            state["alerted"] = round(result.current, 3)
            self._drift_finding = Finding(
                key=f"{DETECTOR_DRIFT}:{today.isoformat()}",
                detector=DETECTOR_DRIFT,
                day=today,
                value=round(result.current, 2),
                expected=round(result.reference, 2),
                unit="W" if indicator == INDICATOR_NIGHT_W else "/d",
                deviation_pct=round(result.deviation_pct, 0),
                context={
                    "indicator": indicator,
                    "uses_year": result.uses_year,
                    "previous_year": result.previous_year,
                    "recent_base": result.recent_base,
                },
            )
        return [self._drift_finding] if self._drift_finding else []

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

        if self.solar is not None:
            return await self._async_update_solar(now, paused)
        sources = await self.async_sources()
        if not sources:
            return WattWatchData(status=STATUS_NO_DATA, analysis=None, sources=sources)
        self.days, count = await self.async_fetch_days(sources, HISTORY_DAYS)
        self.temps = await self.async_fetch_temps(HISTORY_DAYS)
        self.occupancy = await self.async_fetch_occupancy(HISTORY_DAYS)
        await self.async_fetch_holidays(now)
        await self.async_fetch_ignored()
        if count == 0:
            return WattWatchData(status=STATUS_NO_DATA, analysis=None, sources=sources, hours_of_data=0)

        analysis = await self.hass.async_add_executor_job(
            self.engine().analyse,
            self.days,
            now,
            self._excluded_days(),
            self.temps,
            self.occupancy,
            self.holidays,
            self.ignored,
        )
        if self.options.get(CONF_KIND) == KIND_CYCLES and self.options.get(CONF_POWER_ENTITY):
            cycle_findings = await self._async_cycles(now)
            if now.date() not in self._excluded_days():
                analysis.findings.extend(cycle_findings)
        analysis.findings.extend(await self._async_drift(now, sources, paused))
        last_alert = self._state.get("last_alert")
        if not paused:
            await self._handle_findings(analysis.findings)
            last_alert = self._state.get("last_alert")
        await self._store.async_save(self._state)

        active = self._not_acknowledged(
            list(analysis.findings)
            + [f for f in self._live_findings if f.key not in {a.key for a in analysis.findings}]
        )
        status = STATUS_PAUSED if paused else self._status(active, analysis)
        return WattWatchData(
            status=status,
            analysis=analysis,
            sources=sources,
            hours_of_data=count,
            snoozed_until=self._snoozed_until(),
            active=active,
            last_alert=last_alert,
        )

    async def _async_update_solar(self, now: datetime, paused: bool) -> WattWatchData:
        assert self.solar is not None
        production = self.options.get(CONF_PRODUCTION_ENTITY)
        sources = {production: +1} if production else {}
        if not production:
            return WattWatchData(status=STATUS_NO_DATA, analysis=None, sources=sources)
        findings = await self.solar.async_update(now, paused)
        if not paused:
            await self._handle_findings(findings)
        await self._store.async_save(self._state)
        active = self._not_acknowledged(findings)
        result = self.solar.result
        hours = sum(1 for slots in self.solar.hours.values() for o in slots if o is not None and o.actual is not None)
        if paused:
            status = STATUS_PAUSED
        elif active:
            status = STATUS_ANOMALY
        elif hours == 0:
            status = STATUS_NO_DATA
        elif result is None or result.status == "learning":
            status = STATUS_LEARNING
        else:
            status = STATUS_MONITORING
        return WattWatchData(
            status=status,
            analysis=None,
            sources=sources,
            hours_of_data=hours,
            snoozed_until=self._snoozed_until(),
            active=active,
            last_alert=self._state.get("last_alert"),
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
        history: list[dict] = self._state.setdefault("history", [])
        history.append(
            {
                "at": dt_util.utcnow().isoformat(),
                "key": finding.key,
                "detector": finding.detector,
                "message": message,
                "value": finding.value,
                "expected": finding.expected,
                "unit": finding.unit,
                "critical": finding.critical,
                "normal": False,
            }
        )
        self._state["history"] = history[-200:]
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
        if snoozed and not finding.critical:
            return
        await self._send(title, message, language, critical=finding.critical)

    async def async_test_notification(self) -> None:
        """Send a sample alert to the configured targets (no event is fired)."""
        language = self.hass.config.language or "en"
        pt = language.startswith("pt")
        message = (
            "Notificação de teste do WattWatch. Se a estás a ver, os alertas deste monitor chegam aqui."
            if pt
            else "WattWatch test notification. If you can see this, alerts from this monitor arrive here."
        )
        await self._send(format_title(self.monitor_name, language), message, language, actions=False)

    async def _send(
        self, title: str, message: str, language: str, critical: bool = False, actions: bool = True
    ) -> None:
        pt = language.startswith("pt")
        for service in self.options.get(CONF_NOTIFY) or []:
            data: dict[str, Any] = {"title": title, "message": message}
            if service.startswith("mobile_app_"):
                data["data"] = {
                    "tag": f"wattwatch-{self.entry.entry_id}",
                    "group": "wattwatch",
                }
                if actions:
                    data["data"]["actions"] = [
                        {"action": f"{NOTIFY_ACTION_NORMAL}{self.entry.entry_id}", "title": "É normal" if pt else "It's normal"},
                        {"action": f"{NOTIFY_ACTION_SNOOZE}{self.entry.entry_id}", "title": "Silenciar 24h" if pt else "Snooze 24h"},
                    ]
                if critical:
                    # Android: alarm stream, high priority. iOS: critical alert.
                    data["data"].update(
                        {
                            "ttl": 0,
                            "priority": "high",
                            "channel": "alarm_stream",
                            "push": {"sound": {"name": "default", "critical": 1, "volume": 1.0}},
                        }
                    )
            try:
                await self.hass.services.async_call("notify", service, data, blocking=True)
            except Exception as err:  # noqa: BLE001 - one bad target must not stop the others
                _LOGGER.warning("%s: notify.%s failed: %s", self.monitor_name, service, err)

    # -------------------------------------------------------------- panel

    def display_temperature(self) -> dict[str, Any]:
        """Temperature and its effect in the unit Home Assistant is set to (the model works in °C)."""
        a = self.data.analysis if self.data else None
        unit = self.hass.config.units.temperature_unit
        temp = a.temperature if a else None
        slope = a.temperature_slope if a else None
        if unit == "°F":
            temp = None if temp is None else round(temp * 9 / 5 + 32, 1)
            slope = None if slope is None else round(slope * 5 / 9, 4)  # kWh per °F
        return {"temperature": temp, "kwh_per_degree": slope, "temperature_unit": unit}

    @property
    def history(self) -> list[dict[str, Any]]:
        return list(self._state.get("history", []))

    def summary(self) -> dict[str, Any]:
        """Compact state of the monitor for the panel's list."""
        data = self.data
        a = data.analysis if data else None
        language = self.hass.config.language or "en"
        solar = self.solar.summary(dt_util.now()) if self.solar else {}
        confidence = round(a.confidence * 100) if a else None
        if self.solar and self.solar.result:
            confidence = round(self.solar.result.confidence * 100)
        return {
            "entry_id": self.entry.entry_id,
            "name": self.monitor_name,
            "kind": self.options.get(CONF_KIND, DEFAULT_KIND),
            "status": data.status if data else STATUS_NO_DATA,
            "confidence": confidence,
            **solar,
            "actual_so_far": a.actual_so_far if a else None,
            "expected_so_far": a.expected_so_far if a else None,
            "expected_today": a.expected_today if a else None,
            "deviation_pct": a.deviation_so_far_pct if a else None,
            "until_hour": a.hour + 1 if a and a.hour is not None else None,
            "base_load_w": a.base_load_w if a else None,
            "base_load_normal_w": a.base_load_normal_w if a else None,
            "people_home": a.people_home if a else None,
            "current_cycle_minutes": self.current_cycle_minutes,
            "cycle_typical_minutes": self.cycle_profile.typical_minutes if self.cycle_profile else None,
            "cycle_limit_minutes": self.cycle_profile.limit_minutes if self.cycle_profile else None,
            "snoozed_until": data.snoozed_until.isoformat() if data and data.snoozed_until else None,
            "on_holiday": self.on_holiday and self.uses_holidays,
            "alerts": [
                {"key": f.key, "detector": f.detector, "message": format_message(self.monitor_name, f, language)}
                for f in (data.active if data else [])
            ],
        }

    async def async_detail(self) -> dict[str, Any]:
        """Everything the panel shows for one monitor."""
        now = dt_util.now()
        if self.solar is not None:
            return {
                **self.summary(),
                **await self.solar.async_detail(now),
                "sensitivity": self.options.get(CONF_SENSITIVITY, DEFAULT_SENSITIVITY),
                "source_mode": self.options.get(CONF_SOURCE),
                "history": self.history[-30:],
            }
        charts = await self.hass.async_add_executor_job(
            self.engine().chart_data, self.days, now, self._excluded_days(), self.temps, self.occupancy, 14, self.holidays
        )
        a = self.data.analysis if self.data else None
        fb = self.feedback()
        o = self.options
        names = {}
        for stat_id in (self.data.sources if self.data else {}):
            state = self.hass.states.get(stat_id)
            names[stat_id] = state.name if state else stat_id
        return {
            **self.summary(),
            "charts": charts,
            "cycles": self.recent_cycles,
            "sources": [
                {"id": k, "name": names.get(k, k), "sign": v} for k, v in (self.data.sources if self.data else {}).items()
            ],
            "source_mode": o.get(CONF_SOURCE),
            "people": [
                {
                    "id": pid,
                    "name": (st.name if (st := self.hass.states.get(pid)) else pid),
                    "home": bool(st and st.state in HOME_STATES),
                }
                for pid in (o.get(CONF_OCCUPANCY) or [])
            ],
            "temperature_entity": o.get(CONF_TEMPERATURE_ENTITY),
            "temperature_location": o.get(CONF_TEMPERATURE_LOCATION, "outdoor"),
            "holiday_calendar": o.get(CONF_HOLIDAY_CALENDAR) if self.uses_holidays else None,
            "holiday_keyword": (o.get(CONF_HOLIDAY_KEYWORD) or default_holiday_keyword(self.hass.config.language))
            if self.uses_holidays
            else None,
            "holiday_days": len(self.holidays),
            "drift": (
                {
                    **self.drift.as_dict(),
                    "location": o.get(CONF_TEMPERATURE_LOCATION, "outdoor") if o.get(CONF_TEMPERATURE_ENTITY) else None,
                    "accepted": (self._state.get("drift") or {}).get("accepted"),
                }
                if self.uses_drift and self.drift
                else None
            ),
            "away_ignore": [
                {"id": eid, "name": (st.name if (st := self.hass.states.get(eid)) else eid)}
                for eid in (o.get(CONF_AWAY_IGNORE) or [])
            ],
            **self.display_temperature(),
            "uses_temperature": a.uses_temperature if a else False,
            "uses_occupancy": a.uses_occupancy if a else False,
            "sensitivity": o.get(CONF_SENSITIVITY, DEFAULT_SENSITIVITY),
            "limits": a.limits if a else {},
            "learned": {
                "tolerance": {k: round(v, 2) for k, v in fb.tolerance.items() if v > 1.01},
                "base_from": fb.base_from.isoformat() if fb.base_from else None,
                "cycle_accept_minutes": fb.cycle_accept_minutes,
            },
            "reference_days": a.reference_days if a else 0,
            "reference_nights": a.reference_nights if a else 0,
            "history": self.history[-30:],
        }

    # -------------------------------------------------------- diagnostics

    async def async_backtest(self, days_back: int = 30) -> list[dict[str, Any]]:
        """Which alerts the current settings would have given in the last days."""
        if self.solar is not None:
            return []
        sources = await self.async_sources()
        days, _ = await self.async_fetch_days(sources, days_back + HISTORY_DAYS)
        temps = await self.async_fetch_temps(days_back + HISTORY_DAYS)
        occupancy = await self.async_fetch_occupancy(days_back + HISTORY_DAYS)
        now = dt_util.now().replace(minute=EVAL_MINUTE, second=0, microsecond=0)
        start = now - timedelta(days=days_back)
        found = await self.hass.async_add_executor_job(
            backtest, self.engine(), days, start, now, self._excluded_days(), temps, occupancy, self.holidays, self.ignored
        )
        return [f.as_dict() for f in found]
