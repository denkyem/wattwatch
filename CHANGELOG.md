# Changelog

## 0.8.1 — 2026-12-10

- Solar: the *Clean panels* line is now worked out **hour by hour**. Each hour gets its own share, learned from the sunny days around that date, so it follows the shade of the morning or the afternoon instead of spreading one daily figure over the whole day. *Expected today* is more accurate too.
- Solar page: the day chart can go **back in time**. Use ‹ › to move day by day, or click a day in *Last 30 days* to see it hour by hour, with that day's sunlight, efficiency (sunny days), cloud and rain. It goes back to the first day with data.
- New `wattwatch/solar_day` websocket command (one day, hour by hour).

## 0.8.0 — 2026-12-09

- **Solar panels**, a new kind of monitor: compares the production hour by hour with the sunlight that fell on the panels (Open-Meteo, on by default; or a clear-sky model), corrected for heat, and judges the panels on sunny days only.
  - **Soiling**: loss since the last cleaning (heavy rain or the new *I cleaned the panels* button); advises cleaning from 5% when no heavy rain is forecast for the next 7 days, with the energy and money lost in the last 30 days (price sensor of the moment, hourly, or a fixed price).
  - **Sudden drop** (two sunny days well below the weeks before), **string voltage** (optional sensor; one bypass diode or panel less), **stopped with the sun up** (hourly), **new shade** (hours of the day against last year), **degradation** per year (no alert).
  - Sensors *Expected today*, *Efficiency*, *Soiling*, *Degradation per year*; `wattwatch.cleaned` action; a solar section on the WattWatch page (today, soiling, last 30 days, months against last year with the sunlight, years, panels and string, setup) and a row on the card.
  - Everything is set up in the UI; defaults come from the Energy dashboard and its solar forecast; limits in the Advanced step.

## 0.7.3 — 2026-12-07

- Icon and logo (light and dark), shown on the integration page from Home Assistant 2026.3 (`brand/` folder).

## 0.7.2 — 2026-12-07

- Texts: the temperature row on the page says where it is measured (outdoors or next to the appliance) and whether consumption goes up with cold or with heat (fridges); clearer description of the temperature option; "in the calendar" for holidays.

## 0.7.1 — 2026-12-07

- Slow wear: adding or changing the temperature sensor now fills in the temperature of every stored day (not only the last weeks), so last year's comparison is corrected too.

## 0.7.0 — 2026-12-07

- **Slow wear** (optional, per monitor, *Always on* and *Cycles*): warns when an appliance with a thermostat works more and more over months. Indicator: night power (fridge, freezer) or maintenance reheats per day (water heater). Kept daily by WattWatch for over two years (filled from the long-term statistics when turned on), compared with the same time last year (70%) and the 3 months before (30%), corrected for temperature. Warns from +25/20/15% (Low/Normal/High) sustained for 3 weeks; +10% more and 60 days needed without a year of history; warns again only if 15% worse; *It's normal* accepts the new level.
- Temperature: new **where it is measured** option (outdoors or next to the appliance). Next to the appliance weighs more for slow wear; the outdoor correction is capped at ±15%.
- New *Slow wear* sensor (only when turned on) and a *Slow wear* section on the WattWatch page: the last 12 months against the year before.
- README: a warning that this is a vibe-coded project with no warranty.

## 0.6.3 — 2026-12-07

- Alert texts: when the normal is next to nothing, the message says so instead of a meaningless percentage (e.g. "+75878%").

## 0.6.2 — 2026-12-07

- README: installation from the Marketplace (Home Assistant 2026.11 or newer); HACS only for older versions. No code changes.

## 0.6.1 — 2026-12-07

- Temperatures on the page and in the attributes follow Home Assistant's unit system (°C or °F); the effect is shown per degree of that unit.
- README: installation (HACS and by hand), adding a monitor, removing.

## 0.6.0 — 2026-12-07

- **Holidays from a calendar**: per monitor, a calendar and a word in the event title (default *Vacation* / *Férias*). On holiday days "more than normal" (day, hour, base load) is not reported and those days are left out of learning; the home-empty and always-on-stopped alerts go on. *Cycles* monitors are not affected, so an appliance set to start as you leave is still watched.
- New status `holiday` and `on_holiday` attribute; the card, the page and the 14-day chart show holidays.
- **Appliances that may run while nobody is home** (Advanced step, total monitors): their consumption is subtracted for the home-empty alert, so a dishwasher set to start later is not taken for something left on.

## 0.5.1 — 2026-12-04

- The page shows an error message instead of an empty box when a monitor's details can't be loaded.

## 0.5.0 — 2026-12-04

- **WattWatch page** in the sidebar: verdict, monitor list and, per monitor, today by hour, the last 14 days, nights and recent cycles against normal, plus what it learned (history, temperature and people effects, limits, feedback, sources). Alerts can be marked normal or snoozed from the page.
- **Alerts tab** with the history of alerts sent (kept per monitor, last 200; monitors created before 0.5 start with their last alert).
- WebSocket commands `wattwatch/monitors`, `wattwatch/detail`, `wattwatch/alerts`, `wattwatch/action`.

## 0.4.1 — 2026-12-04

- **Advanced options step**: set limits by hand per monitor (W, kWh, hours, minutes); empty fields follow the sensitivity.
- The limits in use are shown in the Status sensor's `limits` attribute.
- Home empty: on low sensitivity, at least ~500 W more than the empty home's usual peak for 2 hours.
- Diagnostics no longer fail while a monitor is reloading.

## 0.4.0 — 2026-12-04

- **People who count**: optional `person` / `device_tracker` / presence entities per monitor. Each day (and hour, and night) is compared with recent days of similar occupancy, using an occupancy-similarity weighting on top of the temperature model. Falls back to same-type days when too few similar days exist.
- **Home empty, consumption up**: nobody home for the last 2 hours and consumption clearly above what the empty home normally uses.
- Status attributes `people_home` and `uses_occupancy`.

## 0.3.0 — 2026-12-04

- **It's normal**: teach a monitor from the notification, a button, the card or the `wattwatch.mark_normal` action. Day and hour alerts become more tolerant (fades out in about a month). For base load, the new level becomes normal. Long cycles up to that length become fine.
- **Dashboard card** (`custom:wattwatch-card`), served by the integration. A verdict line on top ("All normal" or how many things are out of the ordinary), then the active alerts with *It's normal* and *Snooze 24h* buttons, then one compact row per monitor: today against normal for homes and always-on devices, the current cycle for appliances. Details on hover; a tap opens the monitor.
- `wattwatch.mark_normal` and `wattwatch.snooze` actions on the Status sensor.
- Status sensor attributes carry everything the card needs.

## 0.2.0 — 2026-12-04

- Monitor kinds: **Total**, **Always on** and **Cycles**.
- Unusual hour: a clock hour well above normal for that time of day, two hours in a row. One consumption alert per day.
- Always on: **stopped** when there has been no consumption for longer than ever seen; sent as a critical notification that also bypasses snooze.
- Cycles: learns cycles from the 5-minute statistics of a power sensor. Warns **live** when an appliance runs too long, and when a finished cycle is much longer than normal.
- Status attributes with the learned cycle profile.
- Unusual hour is only reported when it beats the highest two hours of the last 14 days and is not a new routine (similar on 2+ of the last 7 days).
- Devices that are normally off (e.g. a heater at the start of the season) are not reported for being used.
- Cycles monitors are watched only through their cycles (daily use of heaters and machines is a choice, not a fault). Generous "running too long" limit, and a lower on/off threshold so the quiet phases of a machine stay inside one cycle.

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
