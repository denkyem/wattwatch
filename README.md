# WattWatch

> [!WARNING]
> **Vibe-coded, no warranty.** WattWatch was written largely with an AI assistant, as a personal project. It is tested, and it runs on the author's own Home Assistant, but it has not been reviewed or used widely. It is provided **as is, with no warranty of any kind**. Alerts can be wrong, late or missing, so don't rely on it for anything where safety or money is at stake (a fire risk, a freezer full of food, a tenant's bill). Use it at your own risk, and keep your own judgement and the appliance's own protections in place. Issues and pull requests are welcome.

WattWatch learns how much energy your home (or any device) normally uses and tells you when something is clearly out of the ordinary. You pick what to watch, it learns the pattern, and it only alerts once it trusts the data.

It learns from the **long-term statistics Home Assistant already keeps**. If you have history, it is confident on day one. New sensors go through a learning period, and the *Confidence* sensor shows how far along it is.

## Installation

Requires Home Assistant 2025.8 or newer, with the recorder (on by default). The Energy dashboard is optional; it is only needed to watch the home's consumption as the dashboard computes it.

### With the Marketplace (recommended)

On Home Assistant 2026.11 or newer:

1. Go to **Settings → Marketplace**.
2. Select **Add from link** (top right) and enter `https://github.com/denkyem/wattwatch`. If you are asked for the type, choose **Integration**. Adding a repository by link needs a GitHub account connected to the Marketplace; it asks you to connect one the first time.
3. Open **WattWatch** and install it.
4. Restart Home Assistant when the Marketplace asks you to.

The Marketplace then offers new versions as they are released.

On older versions of Home Assistant, the same works with HACS: menu (⋮) → **Custom repositories**, add the link with the type **Integration**, then download **WattWatch** and restart.

### By hand

1. Download the latest release from the [Releases page](https://github.com/denkyem/wattwatch/releases) (or the repository as a zip).
2. Copy the folder `custom_components/wattwatch` into the `custom_components` folder of your Home Assistant configuration (create it if it does not exist), so you end up with `config/custom_components/wattwatch/manifest.json`.
3. Restart Home Assistant.

To update, replace that folder with the new one and restart.

### Add a monitor

**Settings → Devices & services → Add integration → WattWatch**, then choose:

- **Home consumption (from the Energy dashboard)**, or
- **Devices or energy sensors**, for a flat, a sub-meter or a single appliance, or
- **Solar panels**, to know whether they are producing what the sun allowed (see [Solar panels](#solar-panels)).

Add one monitor per thing to watch. The **WattWatch** page appears in the sidebar after the restart, and the dashboard card is available as `custom:wattwatch-card` (see below). Both are served by the integration, so there is nothing else to install.

To remove WattWatch, delete its monitors in **Settings → Devices & services**, then remove it in the Marketplace (or HACS, or delete the folder) and restart.

## Kinds of monitor

| Kind | For | Detectors |
|---|---|---|
| **Total** | a home, a flat | day above normal, unusual hour, base load, home empty (with people) |
| **Always on** | fridge, freezer, rack | **stopped** (critical alert), day above normal, base load |
| **Cycles** | water heater, washing machine, dishwasher, heaters | **running too long** (live), **cycle much longer than normal**, day above normal |
| **Solar panels** | a solar installation (one per string or inverter) | **soiling** (cleaning advice), **sudden drop**, **string voltage**, **stopped with the sun up**, **new shade**, degradation (no alert) |

## What it detects

| Detector | Example |
|---|---|
| **Day above normal** | By 15h today the home has used 9 kWh, when 5 kWh is normal by that hour on a weekday. Checked every hour. The previous full day is checked again the next morning, to catch late evening anomalies. |
| **Unusual hour** | 2 kWh between 3h and 5h, when 0.4 kWh is normal at that time. Two hours in a row are needed, and there is at most one consumption alert per day, shared with the day check. |
| **Home empty, consumption up** (with people) | Nobody has been home for 2 hours, yet those 2 hours used 1.5 kWh, when an empty home normally uses at most 0.3 kWh. Was something left on? |
| **Stopped** (always on) | The freezer has used nothing for 2 h, when it never stops for that long. Sent as a **critical** notification, which rings even on silent and also gets through a snooze. |
| **Running too long** (cycles) | The water heater has been heating for 3 h, when a normal cycle takes 45 min and the longest normal ones about 1 h. Checked every minute from the power sensor, so the alert comes while it is still running. |
| **Cycle much longer than normal** (cycles) | A finished cycle took at least 1.5× the longest normal cycles. |
| **Base load going up** | At night (01h–06h) the home has drawn 260 W for 3 nights in a row, when 140 W is normal. Something new is always on, or an appliance is faulty. |
| **Slow wear** (optional, appliances with a thermostat) | Over the last months the water heater went from reheating 3 times a day to 4, with nobody using hot water; or the fridge draws 40 W at night when it drew 30 W in the same month last year. See [Slow wear](#slow-wear). |

### Few, trustworthy alerts

An alert is only sent when **all** of these hold:

- enough data has been learned (confidence ≥ 75%);
- the deviation is large in **relative** terms, in **absolute** terms (kWh / W) and **statistically** (robust z-score against the spread of the normal days);
- it persists (two consecutive hours for the daily check, several nights for the base load);
- it hasn't been reported already (once per day; base load at most once every 14 days).

How it learns:

- Weekdays and weekends are learned separately.
- It uses medians instead of averages, so one odd day does not distort what counts as normal.
- Recent weeks weigh more than older ones (half-life of 14 days), so it follows the seasons.

## Setting it up

*Settings → Devices & services → Add integration → WattWatch*. Every thing you watch is a *monitor*.

- **Home consumption (from the Energy dashboard)**: calculated as grid import + solar − export (+ battery discharge − charge), straight from your Energy dashboard configuration. It follows any change you make there.
- **Devices or energy sensors**: pick devices from your Energy dashboard and/or any energy sensor with long-term statistics. If you pick several, they are added up.

For each monitor you can set:

- **Discount**: known loads that are subtracted before the analysis. For example, discount an EV charger so that charging the car at night is not reported. The charger can have its own monitor.
- **Notifications** (optional): any `notify` service. On phones (`mobile_app_*`) the notification has a *Snooze 24h* button.
- **Pause entity** (optional): for example a guests switch. While it is on, nothing is reported, and those days are not used for learning.
- **Holiday calendar** and **word in the event title** (optional): days with an event whose title contains the word (default *Vacation*, or *Férias* in Portuguese; case and accents do not matter) are holidays. See [Holidays](#holidays).
- **Temperature** (optional) and **where it is measured** (outdoors, or next to the appliance). The outdoor temperature explains heating and cooling. A cold day is only an anomaly if consumption is above what is normal *for that temperature*. WattWatch fits a robust line (consumption vs temperature) on recent history and only uses it when it clearly explains the data. It uses the coldest half of the last 24 hours, so a sensor that gets direct sun during the day still works. The page shows temperatures in the unit Home Assistant is set to (°C or °F). For [slow wear](#slow-wear), a sensor next to the appliance is the better choice.
- **Watch for slow wear** (appliances: *Always on* and *Cycles*): see [Slow wear](#slow-wear). Off by default; turn it on for fridges, freezers and water heaters.
- **People who count** (optional): `person`, `device_tracker` or presence `binary_sensor` entities. Each day is compared with recent days of similar occupancy (who was home, and for how long), so a weekend with everyone in is compared with others like it. It also enables the **home empty** alert.
- **Sensitivity**: *Low* (the default) gives few, trustworthy alerts; *Normal* and *High* give more. Every limit it sets can be changed by hand (see below).

### Data quality

WattWatch is only as good as the statistics it reads. Prefer energy sensors that only ever increase (lifetime counters) over "today" sensors that reset every day. Some integrations reset their "today" sensor at odd times and the day's energy is then counted twice. *Download diagnostics* includes the hourly series it used, so such spikes are easy to spot.

### Advanced: limits by hand

The sensitivity sets every limit at once. To change a single limit, open the monitor's options: after the main form comes an **Advanced** step. Leave a field empty to keep the sensitivity's value.

| Field | Kinds | Meaning |
|---|---|---|
| Minimum extra with the home empty (W) | total | extra power, for 2 hours, over the empty home's usual peak (default ≈ 500 W on low) |
| Minimum extra with people home (W) | total | extra power over normal for that time of day, 2 hours in a row (default: 1.5× the average hourly consumption) |
| Minimum extra in a day (kWh) | total, always on | extra energy over normal by that time of day |
| Minimum rise of the base load (W) | total, always on | extra watts at night, several nights in a row |
| Hours stopped before the critical alert (h) | always on | consecutive hours without consumption |
| Warn when running longer than (min) | cycles | replaces the limit learned from the cycles |
| Appliances that may run while nobody is home | total | energy sensors (e.g. a dishwasher set to start later) whose consumption does not count for the home-empty alert |

The limits in use are shown in the `limits` attribute of the monitor's Status sensor.

## Entities per monitor

| Entity | |
|---|---|
| Status | `learning`, `monitoring`, `anomaly`, `holiday`, `paused`, `no_data` |
| Anomaly | binary sensor (problem), with the findings and their messages |
| Expected today | normal full-day consumption for today |
| Deviation today | consumption so far vs normal so far (%) |
| Base load | last night's base load (W), with the normal value as an attribute |
| Confidence | how much the monitor trusts what it learned (%) |
| Slow wear | only with *Watch for slow wear*: how much more the appliance works than its reference (%), with the indicator, the reference, last year and the state (`learning`, `ok`, `drift`) as attributes |
| Snooze notifications 24h / Evaluate now / Send test notification | buttons |

## "It's normal"

Every alert can be marked as normal: from the notification (*It's normal* button), from the *It's normal (last alert)* button of the monitor, from the card, or with the `wattwatch.mark_normal` action. What the monitor learns depends on the alert:

| Alert | What changes |
|---|---|
| Day above normal / unusual hour | The monitor becomes more tolerant for that kind of alert (+25% each time, at most 3×). This fades out over about a month if you don't mark it again. |
| Base load going up | The new level becomes the normal one: base load is learned again from the night it started. |
| Running too long / long cycle | Cycles up to that length are fine from now on. |
| Stopped | The stop was intended (e.g. defrosting): nothing else changes. |
| Slow wear | The current level becomes the reference (for example after a repair you are happy with, or a new appliance). |
| Solar: soiling | No more cleaning advice until the next cleaning (heavy rain or *I cleaned the panels*). |
| Solar: sudden drop / string voltage | The new level becomes the normal one from the day it started. |
| Solar: new shade | Those hours of the day are no longer checked. |
| Solar: stopped | Nothing else changes. |

## Dashboard card

The integration serves its own card, so there is nothing to install. Add a card of type **WattWatch**, or in YAML:

```yaml
type: custom:wattwatch-card
# optional:
title: Energia
entities:            # the monitors' Status sensors; all monitors when omitted
  - sensor.wattwatch_casa_status
```

For each monitor the card shows:

- the status and the confidence;
- today so far against normal, with a bar whose middle mark is "normal";
- the base load against normal;
- for appliances, the current cycle against the typical one and the limit;
- what the monitor learned from you;
- the active alerts, with **It's normal** and **Snooze 24h** buttons.

## Holidays

With a holiday calendar, a home on holiday is watched differently:

| | On holiday days |
|---|---|
| More than normal (day, hour, base load) | not reported: an empty home is no reference |
| Home empty and consumption up | still reported |
| Always-on device stopped | still reported (critical) |
| Appliances (cycles) | not affected: an appliance set to start as you leave is watched as usual |
| Learning | holiday days are left out of what is normal, so the home does not look quiet on your return |

The Status sensor shows `holiday` and has an `on_holiday` attribute. Monitors of kind *Cycles* ignore the calendar.

An appliance set to start after you leave (a dishwasher, a washing machine) can look like something left on. Add its energy sensor to **Appliances that may run while nobody is home** in the Advanced step of the home's monitor: its consumption is then subtracted for the home-empty alert, on holiday or not. Leave heaters and the oven out of that list; leaving them on is what the alert is for.

## Slow wear

An appliance with a thermostat (water heater, fridge, freezer) can wear out slowly: insulation, a door seal, a thermostat, a dirty condenser. It then works a little more every month. No single day looks odd, and the usual "normal" (the last few weeks) follows the drift, so the other checks never see it. *Watch for slow wear* keeps one number per day for months and compares it with the past.

**What is measured** (higher is worse):

| Kind | Indicator | Why |
|---|---|---|
| Always on (fridge, freezer) | mean power at night, 01h–06h (W) | nobody opens the door at night: it is what the appliance needs just to keep cold |
| Cycles (water heater) | maintenance reheats per day | from the time between two short reheats in a row with no use in between: how fast the water cools down on its own. Showers and washing up don't count. |

WattWatch keeps this number itself, once a day, for over two years, so it does not depend on how long Home Assistant keeps its history. When turned on, it fills in the past it can find: years of night power from the long-term statistics (hourly, kept forever), and the last weeks of reheats from the 5-minute statistics (kept as long as the recorder keeps history, 10 days by default).

**What it is compared with:**

- **The same time last year** (±15 days), when there is a year of history. This weighs most (70%), because it is the same season.
- **The 3 months before** the period being judged (30%, or all of it while there is no year of history).
- **Temperature**, when the monitor has one: how much the indicator depends on it is learned from the past, and both sides are corrected to the same temperature, so a colder winter does not look like wear. A sensor **next to the appliance** explains much more than the outdoor temperature (which reaches the appliance late, dampened by the house), so its correction counts more. The weight is learned from the data (how much of the variation the temperature explains); with the outdoor temperature the correction is also capped at ±15%, so a cold spell cannot hide real wear.

**When it warns:**

| Sensitivity | Warns from |
|---|---|
| Low | +25% |
| Normal | +20% |
| High | +15% |

- Both the median of the **last 3 weeks** and the median of the **last week** must be above the limit, so one bad week, or something already getting better, is not enough.
- Without a year of history it needs **60 days** of data and **10% more** (+35% on *Low*).
- It warns once, then again only if it gets another **15%** worse. When it is back to normal, a new rise is told again.
- **It's normal** accepts the current level as the reference (after a repair, or a new appliance).

Example: a water heater that needed 3 maintenance reheats a day a year ago and now needs 4 (+33%): *"It reheats more and more often with no use: ~4.0 times a day (every 6.0 h); the same month last year it was ~3.0 (every 8.0 h) (+33%). The insulation or the thermostat may be wearing out."*

Leave it off for appliances that only run when someone starts them (machines, oven, heaters): their use changes with people, not with wear.

## Solar panels

A day's production only means something next to the sunlight of that day. The **Solar panels** monitor compares, hour by hour, what the panels produced with what their peak power would give with the sunlight that fell on them, corrected for heat (hot panels produce less). That ratio is the **efficiency** (the "performance ratio"). It hides the weather, so what is left are the panels themselves. The *clean panels* line on the page is built hour by hour: each hour keeps its usual share from the sunny days around that date, so a tree or a chimney that shades the panels every afternoon does not count as a fault.

### What it needs

| Field | |
|---|---|
| Energy produced | energy sensor of the panels or the inverter, with long-term statistics (a lifetime counter is best). Suggested from the Energy dashboard. |
| Peak power, tilt, orientation | e.g. 6 × 400 W = 2.4 kWp, 30°, 180° (degrees from north: 90 east, 180 south, 270 west). Suggested from the Energy dashboard's solar forecast when it has them. |
| Inverter maximum power (optional) | hours at the limit are left out. |
| String voltage and panels in the string (optional) | for the voltage check. |
| Open-Meteo (on by default) | the sunlight on the panel plane, temperature, cloud cover and rain, for the location set in Home Assistant. Free for non-commercial use, no account or key; the history since the first production is fetched once and kept, then a few calls a day. Off: a clear-sky model is used and only the sunniest days of each fortnight count; rain then comes from an optional weather entity. |
| Air temperature (optional) | instead of Open-Meteo's. A sensor that gets warmer than the air (sun, a wall) makes hot days look worse than they were. |
| Price (optional) | any sensor with the price of the moment (single rate, two-rate, dynamic), or a fixed price. Its hourly history values the energy lost to soiling hour by hour. Suggested from the Energy dashboard. |

Several strings or inverters: one monitor each, so a problem in one is not hidden by the others.

### What it watches

Only **sunny days** are used to judge the panels: on cloudy days the sunlight data is too rough.

| Check | How |
|---|---|
| **Soiling** | Since the last cleaning (a day with at least 5 mm of rain, or the *I cleaned the panels* button), the efficiency slowly goes down. The loss is the drop from the level of the first sunny days after it. Cleaning is advised when the loss passes 5% on the last sunny days **and** no heavy rain is forecast for the next 7 days (the rain will clean them for free). The alert says how much energy and money was lost in the last 30 days. It warns again only at every further 5%. |
| **Sudden drop** | Two sunny days in a row below the 3 weeks before by 20/15/10% (Low/Normal/High): a faulty panel, a new shade, or dust brought by the wind. |
| **String voltage** (optional) | The voltage in good light, brought back to 25 °C, against the month before. One bypass diode of one panel is about 1/(3 × panels) of the string voltage: with 6 panels, a step of about 6%. Warns from 60% of one diode's step. |
| **Stopped** | Nothing produced for 2 hours with the sun well up. Even under heavy cloud panels make something, so this is the inverter stopped, a power cut (grid-tied inverters switch off without the grid) or the sensor no longer updating. Checked every hour. |
| **New shade** | Some hours of the day lose much more than the rest, compared with the same weeks last year (a tree that grew, a new building). Needs a year of history. |
| **Degradation** | The last 12 months against the 12 before. Normal panels lose about 0.5% a year. Shown on the page and as a sensor; no alert. Needs two years of history. |

The limits (5%, 5 mm, the sudden drop) can be changed in the monitor's **Advanced** step.

### Entities

*Status* and *Anomaly* as for every monitor, plus *Expected today* (what clean panels should make today with the forecast sunlight), *Efficiency* (%), *Soiling* (%, with the energy and money lost in the last 30 days, the rain forecast and whether cleaning is advised), *Degradation per year* and the **I cleaned the panels** button (also the `wattwatch.cleaned` action).

### On the page

Efficiency now and right after the last cleaning; today hour by hour against clean panels (and the Energy dashboard's forecast, if there is one), and any earlier day with the ‹ › arrows or by clicking a day in the last 30 days; soiling, energy lost and rain coming; the last 30 days against what clean panels would have made (cloudy days faded); production per month against the same month last year, with the sunlight of each; years; the panels and string checks; and how it is set up.

## WattWatch page

The integration adds a **WattWatch** page to the sidebar (nothing to install). On top, the same verdict as the card. Two tabs:

- **Monitors**: the list of monitors on the left, grouped by kind; on the right, the selected monitor:
  - the active alerts, with **It's normal** and **Snooze 24h**;
  - **Today**: consumption per hour against the learned normal (the part clearly above normal is highlighted);
  - **Last 14 days** (total monitors): each day against its normal, days that alerted in red, paused and holiday days in grey;
  - **Nights**: the base load of each night against normal;
  - **Recent cycles** (appliances): the length of each cycle, with the typical length and the warning limit;
  - **Slow wear** (when on): the last 12 months of the indicator against the same months a year before, the reference in use and the temperature effect;
  - **Solar panels**: see [Solar panels](#solar-panels);
  - **What it learned**: history used, confidence, sensitivity, the temperature and people effects, holidays, the limits in use, your feedback and the sensors it measures.
  - **Evaluate now** and a shortcut to the monitor's settings.
- **Alerts**: every alert sent, by day, and whether it was marked normal.

`/wattwatch/<config entry id>` opens a monitor directly. On a phone the list and the monitor are separate screens.

The page talks to Home Assistant through the WebSocket commands `wattwatch/monitors`, `wattwatch/detail`, `wattwatch/alerts` and `wattwatch/action`.

## Actions

| Action | Target | |
|---|---|---|
| `wattwatch.mark_normal` | a monitor's Status sensor | the last alert was normal |
| `wattwatch.snooze` | a monitor's Status sensor | no notifications for 24 h |
| `wattwatch.cleaned` | a solar monitor's Status sensor | the panels were cleaned today |

## Event

Every finding fires `wattwatch_anomaly`, even when notifications are snoozed. Example:

```yaml
event_type: wattwatch_anomaly
data:
  monitor: Home
  detector: daily            # daily | daily_final | base_load | hour | away | stopped | running_long | cycle_long | drift | soiling | solar_drop | string_voltage | solar_stopped | shade
  day: "2026-12-04"
  value: 9.1
  expected: 5.2
  unit: kWh
  deviation_pct: 75
  message: "Today's consumption is above normal: ..."
  snoozed: false
```

## Diagnostics

*Download diagnostics* on a monitor includes a **30-day back-test**. It lists which alerts the current settings would have sent in the last 30 days, which is handy to judge the sensitivity.

## Roadmap

Nothing planned right now. Ideas and issues are welcome.
