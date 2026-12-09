"""Diagnostics: settings, current analysis and a 30-day back-test."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.core import HomeAssistant

from . import WattWatchConfigEntry


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: WattWatchConfigEntry) -> dict[str, Any]:
    coordinator = getattr(entry, "runtime_data", None)
    if coordinator is None:  # entry is (re)loading
        return {"options": {**entry.data, **entry.options}, "status": "loading"}
    data = coordinator.data
    analysis = None
    if data and data.analysis:
        analysis = asdict(data.analysis)
        analysis["now"] = data.analysis.now.isoformat()
        analysis["findings"] = [f.as_dict() for f in data.analysis.findings]
    try:
        backtest = await coordinator.async_backtest(30)
    except Exception as err:  # noqa: BLE001
        backtest = f"failed: {err}"
    daily_totals = {
        d.isoformat(): round(sum(v for v in slots if v is not None), 2)
        for d, slots in sorted(coordinator.days.items())
    }
    series = {
        d.isoformat(): [None if v is None else round(v, 3) for v in slots]
        for d, slots in sorted(coordinator.days.items())
    }
    temps = (
        {d.isoformat(): [None if v is None else round(v, 1) for v in slots] for d, slots in sorted(coordinator.temps.items())}
        if coordinator.temps
        else None
    )
    solar = None
    if coordinator.solar is not None:
        sm = coordinator.solar
        solar = {
            "result": sm.result.as_dict() if sm.result else None,
            "findings": [f.as_dict() for f in sm.findings],
            "weather_error": sm.weather_error,
            "loss_kwh_30_days": sm.loss_kwh,
            "loss_money_30_days": sm.loss_money,
            "voltage_by_day": {d.isoformat(): round(v, 1) for d, v in sorted(sm.voltage.items())},
            "days": {
                d.isoformat(): {
                    "mode": s.mode,
                    "actual_kwh": round(s.actual, 2),
                    "reference_kwh": round(s.reference, 2),
                    "ratio": None if s.ratio is None else round(s.ratio, 3),
                    "sun_kwh_m2": round(s.poa_kwh, 2),
                    "cloud": None if s.cloud is None else round(s.cloud),
                    "rain_mm": None if s.rain_mm is None else round(s.rain_mm, 1),
                    "clear": s.clear,
                }
                for d, s in sorted(sm.days.items())
            },
        }
    return {
        "options": {**entry.data, **entry.options},
        "solar": solar,
        "status": data.status if data else None,
        "sources": data.sources if data else None,
        "hours_of_data": data.hours_of_data if data else None,
        "analysis": analysis,
        "backtest_30_days": backtest,
        "daily_totals": daily_totals,
        "hourly_kwh": series,
        "hourly_temperature": temps,
    }
