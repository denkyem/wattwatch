# Changelog

## 0.1.0 — 2026-12-04

First release.

- Monitors for home consumption (from the Energy dashboard: grid + solar − export ± battery) or for any energy sensors, added up.
- Known loads can be discounted (e.g. EV chargers), so charging is not reported.
- Learns from the recorder's long-term statistics: confident on day one when there is history. Weekdays and weekends are learned separately. Uses weighted medians and MAD, and recent weeks weigh more.
- Optional outdoor temperature: a robust consumption-vs-temperature line explains heating and cooling. Uses the coldest half of the last 24 hours, so a sensor in the sun still works.
- Detectors:
  - day above normal: checked every hour, and the full previous day is checked again in the morning;
  - night base load rising for several nights in a row.
- Few, trustworthy alerts: relative, absolute and statistical margins, persistence, a minimum confidence, and one alert per day (base load at most every 14 days).
- `wattwatch_anomaly` event on every finding. Optional notifications with a *Snooze 24h* action, and a test notification button.
- Entities: status, anomaly, expected today, deviation today, base load, confidence.
- Diagnostics with a 30-day back-test and the hourly series used.
- English and Portuguese.
