"""Data side of a solar panels monitor: statistics, Open-Meteo, prices and state.

solar.py does the analysis; this module fetches what it needs and keeps it:
- the hourly production from the recorder's long-term statistics;
- the hourly irradiance on the panel plane, temperature, cloud cover and rain
  from Open-Meteo (history once, then a few calls a day), kept in its own store;
- optional: air temperature sensor, string voltage, price of electricity.
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta, timezone
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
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
    CONF_SENSITIVITY,
    CONF_TEMPERATURE_ENTITY,
    CONF_TILT,
    CONF_VOLTAGE_ENTITY,
    CONF_WEATHER_ENTITY,
    DEFAULT_SENSITIVITY,
    DOMAIN,
)
from .engine import Finding
from .solar import (
    DETECTOR_SHADE,
    DETECTOR_SOILING,
    DETECTOR_SOLAR_DROP,
    DETECTOR_SOLAR_STOPPED,
    DETECTOR_STRING_VOLTAGE,
    KEEP_DAYS,
    STOP_HOURS,
    HourObs,
    Hours,
    SolarDay,
    SolarMemory,
    SolarResult,
    SolarSettings,
    clean_level,
    clear_sky_poa,
    daily_series,
    daily_voltage,
    evaluate,
    hour_rows,
    hour_shape,
    hourly_loss,
    monthly_series,
    reference_kwh,
    stopped_hours,
    summarize_day,
    yearly_series,
)

if TYPE_CHECKING:
    from .coordinator import WattWatchCoordinator

_LOGGER = logging.getLogger(__name__)

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
HOURLY = "global_tilted_irradiance,temperature_2m,cloud_cover,precipitation"
ARCHIVE_DELAY_DAYS = 6  # the history service is a few days behind; the forecast service fills the gap
FORECAST_EVERY = timedelta(hours=3)
WEATHER_STORE_VERSION = 1
RAINY_STATES = {"rainy", "pouring", "lightning-rainy", "snowy-rainy", "hail"}


def _num(value: Any) -> float | None:
    try:
        return None if value in (None, "") else float(value)
    except (TypeError, ValueError):
        return None


def om_azimuth(compass: float) -> float:
    """Open-Meteo counts the azimuth from south (0), east negative; ours from north (180 = south)."""
    az = (compass - 180) % 360
    return az - 360 if az > 180 else az


def parse_open_meteo(payload: dict) -> dict[str, list[list[float | None] | None]]:
    """UTC day -> 24 hours of [irradiance W/m², temperature °C, cloud %, rain mm].

    Irradiance and rain are given for the hour that ends at each time stamp;
    temperature and cloud cover at the time stamp, so they are averaged over the
    two ends of the hour.
    """
    hourly = (payload or {}).get("hourly") or {}
    times = hourly.get("time") or []
    gti = hourly.get("global_tilted_irradiance") or []
    temp = hourly.get("temperature_2m") or []
    cloud = hourly.get("cloud_cover") or []
    rain = hourly.get("precipitation") or []

    def at(values: list, i: int) -> float | None:
        return _num(values[i]) if 0 <= i < len(values) else None

    def mid(values: list, i: int) -> float | None:
        a, b = at(values, i - 1), at(values, i)
        if a is None or b is None:
            return b if a is None else a
        return (a + b) / 2

    out: dict[str, list[list[float | None] | None]] = {}
    for i, ts in enumerate(times):
        start = datetime.fromtimestamp(int(ts) - 3600, tz=timezone.utc)
        slots = out.setdefault(start.date().isoformat(), [None] * 24)
        poa = at(gti, i)
        t = mid(temp, i)
        c = mid(cloud, i)
        p = at(rain, i)
        if poa is None and t is None and c is None and p is None:
            continue
        slots[start.hour] = [
            None if poa is None else round(poa, 1),
            None if t is None else round(t, 1),
            None if c is None else round(c),
            None if p is None else round(p, 2),
        ]
    return out


class SolarMonitor:
    """Keeps what a solar monitor knows between runs."""

    def __init__(self, coordinator: WattWatchCoordinator) -> None:
        self.c = coordinator
        self.hass = coordinator.hass
        entry_id = coordinator.entry.entry_id
        self._store: Store[dict[str, Any]] = Store(self.hass, WEATHER_STORE_VERSION, f"{DOMAIN}.{entry_id}.weather")
        self._weather: dict[str, Any] = {}
        self._weather_loaded = False
        self._weather_dirty = False
        self.hours: Hours = {}
        self.days: dict[date, SolarDay] = {}
        self.voltage: dict[date, float] = {}
        self.result: SolarResult | None = None
        self.loss_kwh: float | None = None
        self.loss_money: float | None = None
        self.built_for: date | None = None
        self.weather_error: str | None = None
        self.stopped_finding: Finding | None = None
        self.findings: list[Finding] = []

    # ------------------------------------------------------------ config

    @property
    def o(self) -> dict[str, Any]:
        return self.c.options

    @property
    def kwp(self) -> float:
        return max(0.01, _num(self.o.get(CONF_KWP)) or 1.0)

    @property
    def tilt(self) -> float:
        return _num(self.o.get(CONF_TILT)) or 0.0

    @property
    def azimuth(self) -> float:
        value = _num(self.o.get(CONF_AZIMUTH))
        return 180.0 if value is None else value

    @property
    def uses_open_meteo(self) -> bool:
        return bool(self.o.get(CONF_OPEN_METEO, True))

    @property
    def location(self) -> tuple[float, float]:
        return float(self.hass.config.latitude), float(self.hass.config.longitude)

    def settings(self) -> SolarSettings:
        panels = _num(self.o.get(CONF_PANELS))
        return SolarSettings(
            kwp=self.kwp,
            sensitivity=self.o.get(CONF_SENSITIVITY, DEFAULT_SENSITIVITY),
            soiling_pct=_num(self.o.get(CONF_ADV_SOILING_PCT)) or 5.0,
            rain_mm=_num(self.o.get(CONF_ADV_RAIN_MM)) or 5.0,
            fault_pct=_num(self.o.get(CONF_ADV_FAULT_PCT)),
            panels=int(panels) if panels else None,
        )

    def _state(self) -> dict[str, Any]:
        return self.c._state.setdefault("solar", {})  # noqa: SLF001

    def memory(self) -> SolarMemory:
        st = self._state()

        def day(key: str) -> date | None:
            try:
                return date.fromisoformat(st[key]) if st.get(key) else None
            except ValueError:
                return None

        cleanings = []
        for raw in st.get("cleanings", []):
            try:
                cleanings.append(date.fromisoformat(raw))
            except ValueError:
                continue
        return SolarMemory(
            cleanings=cleanings,
            soiling_accepted=day("soiling_accepted"),
            drop_from=day("drop_from"),
            voltage_from=day("voltage_from"),
            shade_accepted=list(st.get("shade_accepted", [])),
            rain_next_mm=_num(self._weather.get("rain_next")),
            excluded=self.c._excluded_days(),  # noqa: SLF001
        )

    # ------------------------------------------------------------ weather

    async def _load_weather(self) -> None:
        if self._weather_loaded:
            return
        self._weather = await self._store.async_load() or {}
        self._weather_loaded = True
        lat, lon = self.location
        key = f"{lat:.3f},{lon:.3f},{self.tilt:.1f},{self.azimuth:.1f}"
        if self._weather.get("key") != key:  # panels or place changed: the irradiance is different
            self._weather = {"key": key, "days": {}, "src": {}}

    async def _get(self, url: str, params: dict[str, Any]) -> dict | None:
        session = async_get_clientsession(self.hass)
        try:
            async with asyncio.timeout(45):
                resp = await session.get(url, params=params)
                if resp.status != 200:
                    text = (await resp.text())[:200]
                    raise RuntimeError(f"HTTP {resp.status}: {text}")
                return await resp.json()
        except Exception as err:  # noqa: BLE001 - keep what is stored
            self.weather_error = str(err) or type(err).__name__
            _LOGGER.warning("%s: Open-Meteo unavailable: %s", self.c.monitor_name, self.weather_error)
            return None

    def _params(self) -> dict[str, Any]:
        lat, lon = self.location
        return {
            "latitude": round(lat, 4),
            "longitude": round(lon, 4),
            "hourly": HOURLY,
            "tilt": round(self.tilt, 1),
            "azimuth": round(om_azimuth(self.azimuth), 1),
            "timeformat": "unixtime",
            "timezone": "GMT",
        }

    def _merge(self, parsed: dict[str, list], src: str) -> None:
        days = self._weather.setdefault("days", {})
        sources = self._weather.setdefault("src", {})
        for key, slots in parsed.items():
            if src == "f" and sources.get(key) == "a":
                continue  # the history service is better than the forecast's past days
            old = days.get(key) or [None] * 24
            days[key] = [new if new is not None else prev for new, prev in zip(slots, old)]
            sources[key] = src
        self._weather_dirty = True

    async def _refresh_weather(self, now: datetime, first_day: date | None) -> None:
        utc_today = dt_util.utcnow().date()
        w = self._weather
        last_forecast = dt_util.parse_datetime(w.get("forecast_at") or "")
        if last_forecast is None or dt_util.utcnow() - last_forecast >= FORECAST_EVERY:
            params = {**self._params(), "past_days": ARCHIVE_DELAY_DAYS + 3, "forecast_days": 8}
            payload = await self._get(FORECAST_URL, params)
            if payload is not None:
                parsed = parse_open_meteo(payload)
                self._merge(parsed, "f")
                w["forecast_at"] = dt_util.utcnow().isoformat()
                w["rain_next"] = round(self._rain_next(parsed), 1)
                self.weather_error = None
        if w.get("archive_checked") == utc_today.isoformat() or first_day is None:
            return
        # history: every missing day, and the forecast's days once the history has them
        end = utc_today - timedelta(days=ARCHIVE_DELAY_DAYS)
        start = max(first_day - timedelta(days=1), utc_today - timedelta(days=KEEP_DAYS))
        missing = []
        d = start
        while d <= end:
            if (w.get("src") or {}).get(d.isoformat()) != "a":
                missing.append(d)
            d += timedelta(days=1)
        ok = True
        for chunk_start, chunk_end in _ranges(missing, max_days=370):
            params = {**self._params(), "start_date": chunk_start.isoformat(), "end_date": chunk_end.isoformat()}
            payload = await self._get(ARCHIVE_URL, params)
            if payload is None:
                ok = False
                break
            self._merge({k: v for k, v in parse_open_meteo(payload).items() if k <= end.isoformat()}, "a")
        if ok:
            w["archive_checked"] = utc_today.isoformat()
            self.weather_error = None
        cutoff = (utc_today - timedelta(days=KEEP_DAYS + 2)).isoformat()
        w["days"] = {k: v for k, v in w.get("days", {}).items() if k >= cutoff}
        w["src"] = {k: v for k, v in w.get("src", {}).items() if k >= cutoff}

    def _rain_next(self, parsed: dict[str, list]) -> float:
        """Rain forecast over the next 7 days (mm)."""
        now = dt_util.utcnow()
        until = now + timedelta(days=7)
        total = 0.0
        for key, slots in parsed.items():
            day = date.fromisoformat(key)
            for h, v in enumerate(slots):
                if v is None or v[3] is None:
                    continue
                t = datetime(day.year, day.month, day.day, h, tzinfo=timezone.utc)
                if now <= t < until:
                    total += v[3]
        return total

    async def _rain_from_weather_entity(self) -> None:
        """Without Open-Meteo: the forecast rain of the next 7 days from a weather entity."""
        entity_id = self.o.get(CONF_WEATHER_ENTITY)
        if not entity_id:
            return
        try:
            resp = await self.hass.services.async_call(
                "weather",
                "get_forecasts",
                {"entity_id": entity_id, "type": "daily"},
                blocking=True,
                return_response=True,
            )
            forecast = ((resp or {}).get(entity_id) or {}).get("forecast") or []
            self._weather["rain_next"] = round(sum(_num(f.get("precipitation")) or 0.0 for f in forecast[:7]), 1)
        except Exception as err:  # noqa: BLE001 - optional
            _LOGGER.debug("%s: weather forecast unavailable: %s", self.c.monitor_name, err)

    async def _rain_days_from_history(self, start: datetime, end: datetime) -> dict[date, float]:
        """Without Open-Meteo: days the weather entity reported rain (counted as heavy rain)."""
        entity_id = self.o.get(CONF_WEATHER_ENTITY)
        if not entity_id:
            return {}
        from homeassistant.components.recorder import history  # noqa: PLC0415

        try:
            result = await get_instance(self.hass).async_add_executor_job(
                lambda: history.get_significant_states(
                    self.hass, start, end, [entity_id], significant_changes_only=False, minimal_response=True,
                    no_attributes=True,
                )
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("%s: weather history unavailable: %s", self.c.monitor_name, err)
            return {}
        rain: dict[date, float] = {}
        for row in result.get(entity_id) or []:
            state = row.get("state") if isinstance(row, dict) else row.state
            when = row.get("last_changed") if isinstance(row, dict) else row.last_changed
            when = dt_util.parse_datetime(when) if isinstance(when, str) else when
            if state in RAINY_STATES and when is not None:
                rain[dt_util.as_local(when).date()] = 99.0
        return rain

    # ------------------------------------------------------------ statistics

    async def _stats(self, entity_id: str, start: datetime, end: datetime, kind: str, units: dict | None) -> list[dict]:
        try:
            result = await get_instance(self.hass).async_add_executor_job(
                statistics_during_period, self.hass, start, end, {entity_id}, "hour", units, {kind}
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("%s: statistics for %s unavailable: %s", self.c.monitor_name, entity_id, err)
            return []
        return result.get(entity_id, [])

    async def _production(self, start: datetime, end: datetime) -> dict[float, float]:
        entity_id = self.o.get(CONF_PRODUCTION_ENTITY)
        if not entity_id:
            return {}
        rows = await self._stats(entity_id, start, end, "change", {"energy": "kWh"})
        return {float(r["start"]): max(0.0, float(r["change"])) for r in rows if r.get("change") is not None}

    async def _local_hourly(self, entity_id: str | None, days_back: int, units: dict | None) -> dict[datetime, float]:
        """Hourly means of a sensor, keyed by naive local hour."""
        if not entity_id:
            return {}
        end = dt_util.utcnow()
        start = (end - timedelta(days=days_back)).replace(minute=0, second=0, microsecond=0)
        rows = await self._stats(entity_id, start, end, "mean", units)
        out = {}
        for r in rows:
            if r.get("mean") is None:
                continue
            local = dt_util.as_local(dt_util.utc_from_timestamp(float(r["start"])))
            out[datetime(local.year, local.month, local.day, local.hour)] = float(r["mean"])
        return out

    async def _prices(self) -> dict[datetime, float] | None:
        fixed = _num(self.o.get(CONF_PRICE_FIXED))
        entity_id = self.o.get(CONF_PRICE_ENTITY)
        hourly = await self._local_hourly(entity_id, 31, None) if entity_id else {}
        if hourly:
            return hourly
        if entity_id and (state := self.hass.states.get(entity_id)) is not None:
            fixed = _num(state.state) if _num(state.state) is not None else fixed
        if fixed is None:
            return None
        now = dt_util.now()
        out = {}
        t = datetime(now.year, now.month, now.day) - timedelta(days=31)
        while t < datetime(now.year, now.month, now.day, 23):
            out[t] = fixed
            t += timedelta(hours=1)
        return out

    # ------------------------------------------------------------ build

    def _build(
        self,
        prod: dict[float, float],
        start: datetime,
        end: datetime,
        temps: dict[datetime, float],
        rain_days: dict[date, float],
    ) -> Hours:
        """Hours per local day, from start to end (UTC hour starts)."""
        lat, lon = self.location
        wdays = self._weather.get("days") or {}
        use_weather = self.uses_open_meteo
        hours: Hours = {}
        t = start
        while t < end:
            ts = t.timestamp()
            wslot = None
            if use_weather:
                slots = wdays.get(t.date().isoformat())
                wslot = slots[t.hour] if slots else None
            local = dt_util.as_local(t)
            air = temps.get(datetime(local.year, local.month, local.day, local.hour))
            obs = HourObs(
                actual=prod.get(ts),
                poa=wslot[0] if wslot else None,
                temp=air if air is not None else (wslot[1] if wslot else None),
                cloud=wslot[2] if wslot else None,
                precip=wslot[3] if wslot else None,
                clear_poa=clear_sky_poa(t, lat, lon, self.tilt, self.azimuth),
            )
            if obs.precip is None and local.date() in rain_days and local.hour == 12:
                obs.precip = rain_days[local.date()]
            hours.setdefault(local.date(), [None] * 24)[local.hour] = obs
            t += timedelta(hours=1)
        return hours

    def _summarize(self, hours: Hours) -> dict[date, SolarDay]:
        inverter = _num(self.o.get(CONF_INVERTER_KW))
        return {d: summarize_day(d, slots, self.kwp, inverter) for d, slots in hours.items()}

    async def _rebuild(self, now: datetime, full: bool) -> None:
        end_today = dt_util.as_utc(dt_util.start_of_local_day(now) + timedelta(days=1))
        if full:
            start = (dt_util.utcnow() - timedelta(days=KEEP_DAYS)).replace(minute=0, second=0, microsecond=0)
        else:  # yesterday and today only
            start = dt_util.as_utc(dt_util.start_of_local_day(now) - timedelta(days=1))
        prod = await self._production(start, dt_util.utcnow())
        if full and prod:
            start = dt_util.utc_from_timestamp(min(prod))
        if full and self.uses_open_meteo:
            await self._refresh_weather(now, start.date())
        elif self.uses_open_meteo:
            await self._refresh_weather(now, None)
        else:
            await self._rain_from_weather_entity()
        span = max(2, (dt_util.utcnow() - start).days + 2)
        temps = await self._local_hourly(self.o.get(CONF_TEMPERATURE_ENTITY), span, {"temperature": "°C"})
        rain_days = {} if self.uses_open_meteo else await self._rain_days_from_history(start, dt_util.utcnow())
        hours = await self.hass.async_add_executor_job(self._build, prod, start, end_today, temps, rain_days)
        days = await self.hass.async_add_executor_job(self._summarize, hours)
        if full:
            self.hours, self.days = hours, days
        else:
            self.hours.update(hours)
            self.days.update(days)
        if full and self.o.get(CONF_VOLTAGE_ENTITY):
            volts_local = await self._local_hourly(self.o.get(CONF_VOLTAGE_ENTITY), 75, {"voltage": "V"})
            volts = {(k.date(), k.hour): v for k, v in volts_local.items()}
            self.voltage = await self.hass.async_add_executor_job(
                daily_voltage, {d: s for d, s in self.hours.items() if d >= now.date() - timedelta(days=75)}, volts, self.kwp
            )
        if self._weather_dirty:
            await self._store.async_save(self._weather)
            self._weather_dirty = False

    # ------------------------------------------------------------ run

    async def async_update(self, now: datetime, paused: bool) -> list[Finding]:
        await self._load_weather()
        today = now.date()
        full = self.built_for != today or not self.days
        await self._rebuild(now, full)
        if full:
            self.built_for = today
        result = await self.hass.async_add_executor_job(
            evaluate, self.days, today, self.settings(), self.memory(), self.voltage or None
        )
        self.result = result
        self.loss_kwh, self.loss_money = None, None
        if result.soiling_pct is not None and result.soiling_since is not None:
            prices = await self._prices()
            self.loss_kwh, self.loss_money = await self.hass.async_add_executor_job(
                hourly_loss, self.hours, result.soiling_since, today, result.soiling_pct, prices, self.kwp
            )
        findings = [
            Finding(
                key=f.key,
                detector=f.detector,
                day=f.day,
                value=f.value,
                expected=f.expected,
                unit=f.unit,
                deviation_pct=f.deviation_pct,
                context={
                    **f.context,
                    "currency": self.hass.config.currency,
                    **(
                        {"lost_kwh": round(self.loss_kwh, 1), "lost_money": None if self.loss_money is None else round(self.loss_money, 2)}
                        if f.detector == DETECTOR_SOILING and self.loss_kwh is not None
                        else {}
                    ),
                },
            )
            for f in result.findings
        ]
        stopped = self._stopped(now)
        if stopped and not paused:
            findings.append(stopped)
        self.findings = findings
        return findings

    def _stopped(self, now: datetime) -> Finding | None:
        """No production for 2 hours with the sun well up."""
        last: list[HourObs | None] = []
        t = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=6)
        while t < now.replace(minute=0, second=0, microsecond=0):
            local = dt_util.as_local(t)
            slots = self.hours.get(local.date())
            last.append(slots[local.hour] if slots else None)
            t += timedelta(hours=1)
        count = stopped_hours(last, self.kwp)
        if count < STOP_HOURS:
            self.stopped_finding = None
            return None
        first = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=count)
        key = f"{DETECTOR_SOLAR_STOPPED}:{dt_util.as_local(first).strftime('%Y-%m-%dT%H')}"
        ratio = (self.result.ratio_clean or self.result.ratio_now) if self.result else None
        expected = sum(
            reference_kwh(o.poa if o.poa is not None else o.clear_poa, o.temp, self.kwp) * (ratio or 0.8)
            for o in last[-count:]
            if o is not None
        )
        finding = Finding(
            key=key,
            detector=DETECTOR_SOLAR_STOPPED,
            day=dt_util.as_local(first).date(),
            value=0.0,
            expected=round(expected, 2),
            unit="kWh",
            deviation_pct=-100.0,
            hours=count,
            context={"since": dt_util.as_local(first).isoformat()},
        )
        self.stopped_finding = finding
        return finding

    # ------------------------------------------------------------ feedback

    async def async_cleaned(self, day: date | None = None) -> None:
        st = self._state()
        day = day or dt_util.now().date()
        cleanings = [c for c in st.get("cleanings", []) if c != day.isoformat()]
        st["cleanings"] = sorted([*cleanings, day.isoformat()])[-50:]

    def accept(self, key: str, last_alert: dict | None) -> None:
        """'It's normal' on a solar alert."""
        detector = key.split(":", 1)[0]
        st = self._state()
        finding = next((f for f in self.findings if f.key == key), None)
        context = finding.context if finding else ((last_alert or {}).get("context") or {})
        day = finding.day.isoformat() if finding else (key.split(":")[1][:10] if ":" in key else None)
        if detector == DETECTOR_SOILING:
            st["soiling_accepted"] = context.get("since") or (self.result.soiling_since.isoformat() if self.result and self.result.soiling_since else None)
        elif detector == DETECTOR_SOLAR_DROP and day:
            st["drop_from"] = day
        elif detector == DETECTOR_STRING_VOLTAGE and day:
            st["voltage_from"] = day
        elif detector == DETECTOR_SHADE:
            hours = context.get("hours") or [int(h) for h in key.split(":", 1)[1].split("-") if h.isdigit()]
            st["shade_accepted"] = sorted(set(st.get("shade_accepted", [])) | set(hours))
        # stopped: nothing to learn

    # ------------------------------------------------------------ page

    async def async_energy_forecast_today(self) -> float | None:
        """Today's production forecast from the Energy dashboard's solar forecast, if any (kWh)."""
        try:
            from homeassistant.components.energy.websocket_api import async_get_energy_platforms  # noqa: PLC0415

            from .coordinator import async_energy_prefs  # noqa: PLC0415

            prefs = await async_energy_prefs(self.hass) or {}
            platforms = await async_get_energy_platforms(self.hass)
            today = dt_util.now().date()
            total = 0.0
            found = False
            for src in prefs.get("energy_sources") or []:
                if src.get("type") != "solar":
                    continue
                for entry_id in src.get("config_entry_solar_forecast") or []:
                    entry = self.hass.config_entries.async_get_entry(entry_id)
                    fn = platforms.get(entry.domain) if entry else None
                    if fn is None:
                        continue
                    forecast = await fn(self.hass, entry_id)
                    for when, wh in ((forecast or {}).get("wh_hours") or {}).items():
                        t = dt_util.parse_datetime(when)
                        if t is not None and dt_util.as_local(t).date() == today:
                            total += float(wh) / 1000
                            found = True
            return round(total, 2) if found else None
        except Exception as err:  # noqa: BLE001 - optional
            _LOGGER.debug("%s: Energy solar forecast unavailable: %s", self.c.monitor_name, err)
            return None

    def day_detail(self, day: date, now: datetime) -> dict[str, Any]:
        """One day hour by hour, for the page (today, or any day with data)."""
        today = now.date()
        r = self.result
        if day >= today:
            level = (r.ratio_clean or r.ratio_now) if r else None
        else:
            level = clean_level(self.days, day, today)
        shape = hour_shape(self.days, min(day, today), today)
        slots = self.hours.get(day) or [None] * 24
        rows = hour_rows(
            slots,
            self.kwp,
            level,
            shape,
            done_before=now.hour if day == today else (0 if day > today else 24),
            weather=self.uses_open_meteo,
        )
        s = self.days.get(day)
        has_exp = any(x["expected"] is not None for x in rows)
        return {
            "day": day.isoformat(),
            "today": day == today,
            "first_day": min(self.days).isoformat() if self.days else None,
            "hours": rows,
            "actual": round(sum(x["actual"] or 0 for x in rows), 2),
            "expected": round(sum(x["expected"] or 0 for x in rows), 2) if has_exp else None,
            "level": None if level is None else round(level * 100, 1),
            "ratio": None if not s or s.ratio is None or day >= today else round(s.ratio * 100, 1),
            "clear": bool(s and s.clear and day < today),
            "cloud": None if not s or s.cloud is None else round(s.cloud),
            "rain": None if not s or s.rain_mm is None else round(s.rain_mm, 1),
        }

    def summary(self, now: datetime) -> dict[str, Any]:
        r = self.result
        day = self.day_detail(now.date(), now)
        actual = day["actual"]
        expected_day = day["expected"]
        return {
            "solar_ratio": None if not r or r.ratio_now is None else round(r.ratio_now * 100, 1),
            "soiling_pct": None if not r or r.soiling_pct is None else round(r.soiling_pct, 1),
            "recommend_cleaning": bool(r and r.recommend_cleaning),
            "produced_today": round(actual, 2),
            "expected_today": None if expected_day is None else round(expected_day, 1),
        }

    async def async_detail(self, now: datetime) -> dict[str, Any]:
        r = self.result
        today = now.date()
        o = self.o
        s = self.settings()
        return {
            "solar": r.as_dict() if r else None,
            "solar_day": self.day_detail(today, now),
            "solar_days": daily_series(self.days, today, (r.ratio_clean or r.ratio_now) if r else None),
            "solar_months": monthly_series(self.days, today),
            "solar_years": yearly_series(self.days),
            "solar_loss_kwh": None if self.loss_kwh is None else round(self.loss_kwh, 1),
            "solar_loss_money": None if self.loss_money is None else round(self.loss_money, 2),
            "currency": self.hass.config.currency,
            "energy_forecast_today": await self.async_energy_forecast_today(),
            "weather_error": self.weather_error,
            "cleanings": self._state().get("cleanings", [])[-5:],
            "solar_config": {
                "kwp": self.kwp,
                "tilt": self.tilt,
                "azimuth": self.azimuth,
                "panels": s.panels,
                "inverter_kw": _num(o.get(CONF_INVERTER_KW)),
                "open_meteo": self.uses_open_meteo,
                "production_entity": o.get(CONF_PRODUCTION_ENTITY),
                "voltage_entity": o.get(CONF_VOLTAGE_ENTITY),
                "price_entity": o.get(CONF_PRICE_ENTITY),
                "price_fixed": _num(o.get(CONF_PRICE_FIXED)),
                "temperature_entity": o.get(CONF_TEMPERATURE_ENTITY),
                "weather_entity": o.get(CONF_WEATHER_ENTITY),
                "soiling_pct": s.soiling_pct,
                "rain_mm": s.rain_mm,
                "drop_pct": s.drop_pct,
                "voltage_pct": round(s.voltage_pct, 1),
                "shade_pct": s.shade_pct,
                "accepted": {k: v for k, v in self._state().items() if k in ("soiling_accepted", "drop_from", "voltage_from", "shade_accepted") and v},
            },
        }

    async def async_remove(self) -> None:
        await self._store.async_remove()


def _ranges(days: list[date], max_days: int) -> list[tuple[date, date]]:
    """Consecutive runs of days, split so none is longer than max_days."""
    out: list[tuple[date, date]] = []
    for d in sorted(days):
        if out and (d - out[-1][1]).days == 1 and (d - out[-1][0]).days < max_days:
            out[-1] = (out[-1][0], d)
        else:
            out.append((d, d))
    return out
