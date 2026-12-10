/* WattWatch sidebar page: every monitor, what it learned, and the alerts it sent. */
const WWP_VERSION = "0.8.1";

const TXT = {
  en: {
    title: "WattWatch",
    tab_monitors: "Monitors",
    tab_alerts: "Alerts",
    all_ok: "All normal",
    attention: { one: "1 thing out of the ordinary", other: "{n} things out of the ordinary" },
    learning_all: "Still learning",
    summary: { one: "1 monitor", other: "{n} monitors" },
    learning_n: { one: ", 1 still learning", other: ", {n} still learning" },
    kind_total: "Total consumption",
    kind_always_on: "Always on",
    kind_cycles: "Cycles",
    st_monitoring: "Normal",
    st_anomaly: "Out of the ordinary",
    st_learning: "Learning {p}%",
    st_paused: "Paused",
    st_holiday: "On holiday",
    holiday_n: { one: ", 1 in holiday mode", other: ", {n} in holiday mode" },
    st_no_data: "No data",
    snoozed_until: "Notifications snoozed until {t}",
    row_total: "{a} kWh today, normal {e}",
    row_base: "Base {b} W, normal {n}",
    row_on: "On for {m} min, typical {t}",
    row_off: "Off, typical cycle {t} min",
    row_learning: "Collecting history",
    evaluate: "Evaluate now",
    configure: "Settings",
    back: "Monitors",
    normal_btn: "It's normal",
    snooze_btn: "Snooze 24h",
    today: "Today",
    today_read: "Until {h}h: {a} kWh, normal {e} kWh ({d}).",
    today_read_nodev: "Until {h}h: {a} kWh, normal {e} kWh.",
    today_none: "No complete hour yet today.",
    days: "Last 14 days",
    days_read: "Normal is about {e} kWh a day. Highlighted days had an alert.",
    nights: "Nights",
    nights_read: "Lowest steady consumption between 1h and 5h. Normal is about {n} W.",
    cycles: "Recent cycles",
    cycles_read: "Typical cycle {t} min. Warns when a cycle passes {l} min.",
    cycles_none: "No cycles in the last 30 days.",
    legend_actual: "Measured",
    legend_excess: "Above normal",
    legend_normal: "Normal",
    legend_alert: "Alerted",
    legend_limit: "Warning limit",
    legend_typical: "Typical",
    legend_running: "Running",
    learned: "What it learned",
    l_reference: "History used",
    l_reference_v: "{d} days, {n} nights",
    l_confidence: "Confidence",
    l_sensitivity: "Sensitivity",
    sens_low: "Low", sens_normal: "Normal", sens_high: "High",
    l_temperature_outdoor: "Outdoor temperature",
    l_temperature_appliance: "Temperature next to the appliance",
    l_temp_uses_cold: "{s} kWh more a day per degree colder (now {t} {u})",
    l_temp_uses_warm: "{s} kWh more a day per degree warmer (now {t} {u})",
    l_temp_flat: "No visible effect on the daily consumption (now {t} {u})",
    l_people: "People",
    l_people_home: "home",
    l_people_away: "away",
    l_limits: "Warns when above normal by",
    lim_daily_extra_kwh: "{v} kWh in the day",
    lim_home_extra_w: "{v} W for 2 hours, someone home",
    lim_away_extra_w: "{v} W for 2 hours, nobody home",
    lim_base_extra_w: "{v} W at night, 3 nights in a row",
    lim_stopped_hours: "stopped for {v} h",
    lim_cycle: "cycle longer than {v} min",
    l_feedback: "Your feedback",
    fb_tolerance: "{d}: {x}× more tolerant",
    fb_base_from: "base load relearned from {t}",
    fb_cycle: "cycles up to {m} min are fine",
    fb_none: "None yet. Use “It's normal” on an alert to teach it.",
    l_sources: "Measures",
    det_daily: "Daily", det_daily_final: "Daily", det_hour: "Hourly", det_away: "Nobody home", det_drift: "Slow wear",
    det_base_load: "Base load", det_stopped: "Stopped", det_cycle_long: "Long cycle", det_running_long: "Long cycle",
    alerts_none: "No alerts yet. WattWatch only warns when something is clearly out of the ordinary.",
    marked_normal: "Marked normal",
    critical: "Critical",
    none: "No monitors yet. Add one in Settings → Devices & services → Add integration → WattWatch.",
    error: "Couldn't load WattWatch: {e}",
    hour_tip: "{h}h–{h2}h: {a} kWh, normal {e}",
    day_tip: "{d}: {a} kWh, normal {e}",
    night_tip: "Night of {d}: {a} W, normal {e}",
    cycle_tip: "{d}: {m} min, {k} kWh",
    excluded: "paused, not used",
    excluded_holiday: "holiday, not used",
    l_holidays: "Holidays",
    l_holidays_v: "Events with “{k}” in the calendar {c}. {n} days left out of what is normal.",
    l_holidays_now: "On holiday now: only the safety alerts (home empty, device stopped).",
    l_ignore: "Not counted with the home empty",
    drift: "Slow wear",
    drift_unit_night_w: "W at night",
    drift_unit_reheats: "reheats/day",
    drift_learning: "Gathering history: {n} days. It starts comparing at 60 days, or as soon as there is the same month of last year.",
    drift_read: "Last 3 weeks: {c} {u}; reference {r} {u} ({d}). Warns from +{t}%.",
    drift_ref_year: "Reference: the same month last year (70%) and the months before (30%).",
    drift_ref_recent: "Reference: the months before (no year of history yet, so it needs +10% more to warn).",
    drift_bad: "It is working more and more to keep its temperature.",
    drift_temp: "Temperature explains {p}% of the variation ({s} {u} per °C); the comparison is corrected for it.",
    drift_temp_none: "No temperature effect found.",
    drift_accepted: "Level accepted as normal: {a} {u}.",
    legend_this_year: "This year",
    legend_last_year: "Last year",
    month_tip: "{m}: {a} (last year {p})",
    kind_solar: "Solar panels",
    row_solar: "{a} kWh today, efficiency {r}%",
    row_solar_today: "{a} kWh today",
    cleaned_btn: "I cleaned the panels",
    det_soiling: "Soiling", det_solar_drop: "Sudden drop", det_string_voltage: "String voltage", det_solar_stopped: "Stopped", det_shade: "New shade",
    sol_eff: "Efficiency",
    sol_eff_read: "On the last sunny days the panels gave {r}% of what the sunlight allowed. Right after the last cleaning: {c}%.",
    sol_eff_read_noclean: "On the last sunny days the panels gave {r}% of what the sunlight allowed.",
    sol_eff_explain: "Efficiency is the production divided by what the peak power would give with the sunlight that fell on the panels, corrected for heat. It hides the weather; only sunny days are used to judge the panels.",
    sol_learning: "Learning: {n} of {m} sunny days.",
    sol_today: "Today",
    sol_yesterday: "Yesterday",
    sol_prev: "Previous day",
    sol_next: "Next day",
    sol_day_read: "{a} kWh. Clean panels would have made {e} kWh with that day's sunlight.",
    sol_day_ratio_read: "Sunny day: efficiency {r}%.",
    sol_day_cloudy_read: "Cloudy day ({c}% cloud cover): not used to judge the panels.",
    sol_day_rain_read: "Rain: {r} mm.",
    sol_day_nodata: "No data for this day.",
    sol_hour_tip: "{h}h–{h2}h: {a} kWh, clean panels {e} kWh; sunlight {s} W/m²",
    sol_today_read: "{a} kWh so far. With the forecast sunlight, clean panels would make {e} kWh today.",
    sol_today_read_noexp: "{a} kWh so far.",
    sol_forecast_energy: "Forecast in the Energy dashboard: {f} kWh.",
    legend_clean: "Clean panels",
    legend_cloudy: "Cloudy day",
    sol_soiling: "Soiling",
    sol_soiling_read: "{s}% less than right after {how} ({d}).",
    sol_soiling_rain: "the last heavy rain",
    sol_soiling_hand: "the last cleaning",
    sol_soiling_wait: "Measuring since {how} ({d}): it needs a few sunny days after it.",
    sol_lost: "Lost in the last 30 days: about {k} kWh{m}.",
    sol_rain_next: "Rain forecast for the next 7 days: {r} mm.",
    sol_clean_now: "Cleaning is worth it: no heavy rain is coming.",
    sol_clean_rain: "Heavy rain is coming: it should clean them for free.",
    sol_clean_ok: "No cleaning needed (recommended from {t}%).",
    sol_days: "Last 30 days",
    sol_days_read: "Bars: production. Line: what clean panels would have made with each day's sunlight. Faded bars are cloudy days, not used to judge the panels. Click a day to see it hour by hour.",
    sol_day_tip: "{d}: {a} kWh, clean panels {e} kWh{x}",
    sol_day_ratio: ", efficiency {r}%",
    sol_day_cloudy: " (cloudy)",
    sol_day_rain: ", rain {r} mm",
    sol_months: "Months",
    sol_months_read: "Production per month; the line is the same month last year. The tip shows the sunlight of each, which explains most of the difference.",
    sol_month_tip: "{m}: {a} kWh (last year {p}); sunlight {s} kWh/m² (last year {sp}); efficiency {r}%",
    sol_years: "Years",
    sol_year_v: "{a} kWh with {s} kWh/m² of sunlight ({n} days)",
    sol_health: "Panels and string",
    sol_drop_none: "No sudden drop: the last sunny days are in line with the weeks before.",
    sol_drop: "The last sunny days are {p}% below the weeks before.",
    sol_voltage: "String voltage at 25 °C: {v} V, normal {r} V.",
    sol_voltage_now: "String voltage at 25 °C: {v} V.",
    sol_shade_none: "No new shade compared with the same time last year.",
    sol_shade: "More loss than last year between {h}.",
    sol_degradation: "Degradation: {p}% per year (last 12 months against the 12 before).",
    sol_degradation_wait: "Degradation: needs two years of history ({n} days so far).",
    sol_setup: "How it is set up",
    sol_l_panels: "Panels",
    sol_l_panels_v: "{k} kWp, tilt {t}°, azimuth {a}°",
    sol_l_string: "{n} panels in the string",
    sol_l_source: "Sunlight",
    sol_l_source_om: "Open-Meteo: irradiance on the panel plane, temperature, cloud and rain",
    sol_l_source_cs: "Clear-sky model: only the sunniest days count",
    sol_l_weather_error: "Open-Meteo unavailable: {e}",
    sol_l_price: "Price",
    sol_l_price_fixed: "{v} per kWh",
    sol_l_thresholds: "Warns when",
    sol_th_soiling: "soiling passes {v}% with no heavy rain coming",
    sol_th_rain: "a day with {v} mm of rain counts as a cleaning",
    sol_th_drop: "two sunny days in a row fall {v}% below the weeks before",
    sol_th_voltage: "the string voltage drops {v}%",
    sol_th_stopped: "nothing is produced for 2 hours with the sun up",
    sol_th_shade: "some hours lose {v}% more than last year",
    sol_l_cleanings: "Cleaned by hand",
    sol_acc_soiling: "soiling accepted since {d}",
    sol_acc_drop: "new level accepted from {d}",
    sol_acc_voltage: "string voltage relearned from {d}",
    sol_acc_shade: "shade accepted at {h}",
  },
  pt: {
    title: "WattWatch",
    tab_monitors: "Monitores",
    tab_alerts: "Alertas",
    all_ok: "Tudo normal",
    attention: { one: "1 coisa fora do normal", other: "{n} coisas fora do normal" },
    learning_all: "Ainda a aprender",
    summary: { one: "1 monitor", other: "{n} monitores" },
    learning_n: { one: ", 1 ainda a aprender", other: ", {n} ainda a aprender" },
    kind_total: "Consumo total",
    kind_always_on: "Sempre ligado",
    kind_cycles: "Por ciclos",
    st_monitoring: "Normal",
    st_anomaly: "Fora do normal",
    st_learning: "A aprender {p}%",
    st_paused: "Em pausa",
    st_holiday: "De férias",
    holiday_n: { one: ", 1 em modo férias", other: ", {n} em modo férias" },
    st_no_data: "Sem dados",
    snoozed_until: "Notificações silenciadas até {t}",
    row_total: "{a} kWh hoje, normal {e}",
    row_base: "Base {b} W, normal {n}",
    row_on: "Ligado há {m} min, típico {t}",
    row_off: "Desligado, ciclo típico {t} min",
    row_learning: "A recolher histórico",
    evaluate: "Avaliar agora",
    configure: "Configurar",
    back: "Monitores",
    normal_btn: "É normal",
    snooze_btn: "Silenciar 24h",
    today: "Hoje",
    today_read: "Até às {h}h: {a} kWh, o normal seria {e} kWh ({d}).",
    today_read_nodev: "Até às {h}h: {a} kWh, o normal seria {e} kWh.",
    today_none: "Ainda não há nenhuma hora completa hoje.",
    days: "Últimos 14 dias",
    days_read: "O normal anda pelos {e} kWh por dia. Os dias destacados tiveram alerta.",
    nights: "Noites",
    nights_read: "Consumo mínimo estável entre a 1h e as 5h. O normal anda pelos {n} W.",
    cycles: "Ciclos recentes",
    cycles_read: "Ciclo típico de {t} min. Avisa quando um ciclo passa dos {l} min.",
    cycles_none: "Nenhum ciclo nos últimos 30 dias.",
    legend_actual: "Medido",
    legend_excess: "Acima do normal",
    legend_normal: "Normal",
    legend_alert: "Com alerta",
    legend_limit: "Limite de aviso",
    legend_typical: "Típico",
    legend_running: "A decorrer",
    learned: "O que aprendeu",
    l_reference: "Histórico usado",
    l_reference_v: "{d} dias, {n} noites",
    l_confidence: "Confiança",
    l_sensitivity: "Sensibilidade",
    sens_low: "Baixa", sens_normal: "Normal", sens_high: "Alta",
    l_temperature_outdoor: "Temperatura exterior",
    l_temperature_appliance: "Temperatura junto ao aparelho",
    l_temp_uses_cold: "Mais {s} kWh por dia por cada grau a menos (agora {t} {u})",
    l_temp_uses_warm: "Mais {s} kWh por dia por cada grau a mais (agora {t} {u})",
    l_temp_flat: "Sem efeito visível no consumo diário (agora {t} {u})",
    l_people: "Pessoas",
    l_people_home: "em casa",
    l_people_away: "fora",
    l_limits: "Avisa quando passa do normal em",
    lim_daily_extra_kwh: "{v} kWh no dia",
    lim_home_extra_w: "{v} W durante 2 horas, com alguém em casa",
    lim_away_extra_w: "{v} W durante 2 horas, sem ninguém em casa",
    lim_base_extra_w: "{v} W à noite, 3 noites seguidas",
    lim_stopped_hours: "parado há {v} h",
    lim_cycle: "ciclo com mais de {v} min",
    l_feedback: "O teu feedback",
    fb_tolerance: "{d}: {x}× mais tolerante",
    fb_base_from: "consumo de base reaprendido desde {t}",
    fb_cycle: "ciclos até {m} min são normais",
    fb_none: "Ainda nenhum. Usa “É normal” num alerta para o ensinar.",
    l_sources: "Mede",
    det_daily: "Diário", det_daily_final: "Diário", det_hour: "Por hora", det_away: "Sem ninguém em casa", det_drift: "Degradação lenta",
    det_base_load: "Consumo de base", det_stopped: "Parado", det_cycle_long: "Ciclo longo", det_running_long: "Ciclo longo",
    alerts_none: "Ainda não há alertas. O WattWatch só avisa quando algo está claramente fora do normal.",
    marked_normal: "Marcado como normal",
    critical: "Crítico",
    none: "Ainda não há monitores. Adiciona um em Definições → Dispositivos e serviços → Adicionar integração → WattWatch.",
    error: "Não foi possível carregar o WattWatch: {e}",
    hour_tip: "{h}h–{h2}h: {a} kWh, normal {e}",
    day_tip: "{d}: {a} kWh, normal {e}",
    night_tip: "Noite de {d}: {a} W, normal {e}",
    cycle_tip: "{d}: {m} min, {k} kWh",
    excluded: "em pausa, não usado",
    excluded_holiday: "férias, não usado",
    l_holidays: "Férias",
    l_holidays_v: "Eventos com “{k}” no calendário {c}. {n} dias ficam fora do que é normal.",
    l_holidays_now: "De férias agora: só os alertas de segurança (casa vazia, equipamento parado).",
    l_ignore: "Não contam com a casa vazia",
    drift: "Degradação lenta",
    drift_unit_night_w: "W de noite",
    drift_unit_reheats: "reaquecimentos/dia",
    drift_learning: "A juntar histórico: {n} dias. Começa a comparar aos 60 dias, ou assim que houver o mesmo mês do ano anterior.",
    drift_read: "Últimas 3 semanas: {c} {u}; referência {r} {u} ({d}). Avisa a partir de +{t}%.",
    drift_ref_year: "Referência: o mesmo mês do ano passado (70%) e os meses anteriores (30%).",
    drift_ref_recent: "Referência: os meses anteriores (ainda não há um ano de histórico, por isso precisa de mais 10% para avisar).",
    drift_bad: "Está a trabalhar cada vez mais para manter a temperatura.",
    drift_temp: "A temperatura explica {p}% da variação ({s} {u} por °C); a comparação é corrigida por ela.",
    drift_temp_none: "Sem efeito visível da temperatura.",
    drift_accepted: "Nível aceite como normal: {a} {u}.",
    legend_this_year: "Este ano",
    legend_last_year: "Ano anterior",
    month_tip: "{m}: {a} (ano anterior {p})",
    kind_solar: "Painéis solares",
    row_solar: "{a} kWh hoje, eficiência {r}%",
    row_solar_today: "{a} kWh hoje",
    cleaned_btn: "Limpei os painéis",
    det_soiling: "Sujidade", det_solar_drop: "Queda súbita", det_string_voltage: "Tensão da string", det_solar_stopped: "Parado", det_shade: "Sombra nova",
    sol_eff: "Eficiência",
    sol_eff_read: "Nos últimos dias de sol os painéis renderam {r}% do que a luz permitia. Logo depois da última limpeza: {c}%.",
    sol_eff_read_noclean: "Nos últimos dias de sol os painéis renderam {r}% do que a luz permitia.",
    sol_eff_explain: "A eficiência é a produção a dividir pelo que a potência de pico daria com a luz que caiu nos painéis, corrigida pelo calor. Esconde o tempo que fez; só os dias de sol servem para avaliar os painéis.",
    sol_learning: "A aprender: {n} de {m} dias de sol.",
    sol_today: "Hoje",
    sol_yesterday: "Ontem",
    sol_prev: "Dia anterior",
    sol_next: "Dia seguinte",
    sol_day_read: "{a} kWh. Painéis limpos teriam dado {e} kWh com a luz desse dia.",
    sol_day_ratio_read: "Dia de sol: eficiência {r}%.",
    sol_day_cloudy_read: "Dia com nuvens ({c}%): não serve para avaliar os painéis.",
    sol_day_rain_read: "Chuva: {r} mm.",
    sol_day_nodata: "Sem dados para este dia.",
    sol_hour_tip: "{h}h–{h2}h: {a} kWh, painéis limpos {e} kWh; sol {s} W/m²",
    sol_today_read: "{a} kWh até agora. Com o sol previsto, painéis limpos dariam {e} kWh hoje.",
    sol_today_read_noexp: "{a} kWh até agora.",
    sol_forecast_energy: "Previsão no painel de Energia: {f} kWh.",
    legend_clean: "Painéis limpos",
    legend_cloudy: "Dia nublado",
    sol_soiling: "Sujidade",
    sol_soiling_read: "{s}% menos do que logo depois {how} ({d}).",
    sol_soiling_rain: "da última chuva forte",
    sol_soiling_hand: "da última limpeza",
    sol_soiling_wait: "A medir desde {how} ({d}): precisa de alguns dias de sol depois disso.",
    sol_lost: "Perdido nos últimos 30 dias: cerca de {k} kWh{m}.",
    sol_rain_next: "Chuva prevista para os próximos 7 dias: {r} mm.",
    sol_clean_now: "Vale a pena limpar: não vem aí chuva forte.",
    sol_clean_rain: "Vem aí chuva forte: deve limpá-los de graça.",
    sol_clean_ok: "Não é preciso limpar (recomenda a partir de {t}%).",
    sol_days: "Últimos 30 dias",
    sol_days_read: "Barras: produção. Linha: o que painéis limpos teriam dado com o sol de cada dia. As barras esbatidas são dias nublados, que não servem para avaliar os painéis. Clica num dia para o ver hora a hora.",
    sol_day_tip: "{d}: {a} kWh, painéis limpos {e} kWh{x}",
    sol_day_ratio: ", eficiência {r}%",
    sol_day_cloudy: " (nublado)",
    sol_day_rain: ", chuva {r} mm",
    sol_months: "Meses",
    sol_months_read: "Produção por mês; a linha é o mesmo mês do ano anterior. A dica mostra o sol de cada um, que explica a maior parte da diferença.",
    sol_month_tip: "{m}: {a} kWh (ano anterior {p}); sol {s} kWh/m² (ano anterior {sp}); eficiência {r}%",
    sol_years: "Anos",
    sol_year_v: "{a} kWh com {s} kWh/m² de sol ({n} dias)",
    sol_health: "Painéis e string",
    sol_drop_none: "Sem quedas súbitas: os últimos dias de sol estão em linha com as semanas anteriores.",
    sol_drop: "Os últimos dias de sol estão {p}% abaixo das semanas anteriores.",
    sol_voltage: "Tensão da string a 25 °C: {v} V, normal {r} V.",
    sol_voltage_now: "Tensão da string a 25 °C: {v} V.",
    sol_shade_none: "Sem sombras novas em relação à mesma altura do ano passado.",
    sol_shade: "Mais perdas do que no ano passado entre as {h}.",
    sol_degradation: "Degradação: {p}% por ano (últimos 12 meses contra os 12 anteriores).",
    sol_degradation_wait: "Degradação: precisa de dois anos de histórico ({n} dias até agora).",
    sol_setup: "Como está configurado",
    sol_l_panels: "Painéis",
    sol_l_panels_v: "{k} kWp, inclinação {t}°, azimute {a}°",
    sol_l_string: "{n} painéis na string",
    sol_l_source: "Luz do sol",
    sol_l_source_om: "Open-Meteo: irradiância no plano dos painéis, temperatura, nuvens e chuva",
    sol_l_source_cs: "Modelo de céu limpo: só contam os dias mais soalheiros",
    sol_l_weather_error: "Open-Meteo indisponível: {e}",
    sol_l_price: "Preço",
    sol_l_price_fixed: "{v} por kWh",
    sol_l_thresholds: "Avisa quando",
    sol_th_soiling: "a sujidade passa dos {v}% sem chuva forte à vista",
    sol_th_rain: "um dia com {v} mm de chuva conta como limpeza",
    sol_th_drop: "dois dias de sol seguidos ficam {v}% abaixo das semanas anteriores",
    sol_th_voltage: "a tensão da string desce {v}%",
    sol_th_stopped: "não produz nada durante 2 horas com o sol alto",
    sol_th_shade: "algumas horas perdem mais {v}% do que no ano passado",
    sol_l_cleanings: "Limpos à mão",
    sol_acc_soiling: "sujidade aceite desde {d}",
    sol_acc_drop: "novo nível aceite a partir de {d}",
    sol_acc_voltage: "tensão da string reaprendida a partir de {d}",
    sol_acc_shade: "sombra aceite às {h}",
  },
};

const KIND_ORDER = ["total", "solar", "always_on", "cycles"];

function iconFor(m) {
  const n = String(m.name || "").toLowerCase();
  if (m.kind === "solar") return "mdi:solar-panel";
  if (m.kind === "total") return /duplex|apart|flat|sót|sot/.test(n) ? "mdi:home-city-outline" : "mdi:home-lightning-bolt-outline";
  if (/arca|freez|congel/.test(n)) return "mdi:fridge-industrial-outline";
  if (/frig|fridge/.test(n)) return "mdi:fridge-outline";
  if (/termo|boiler|water|cilindro/.test(n)) return "mdi:water-boiler";
  if (/loi[cç]a|dish/.test(n)) return "mdi:dishwasher";
  if (/roupa|wash|lavar/.test(n)) return "mdi:washing-machine";
  if (/aquec|heat|radi/.test(n)) return "mdi:radiator";
  if (/forno|oven/.test(n)) return "mdi:stove";
  if (m.kind === "always_on") return "mdi:power-plug-outline";
  return "mdi:sine-wave";
}

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const STYLE = `
:host {
  display: block;
  min-height: 100vh;
  background: var(--primary-background-color);
  color: var(--primary-text-color);
  font-family: var(--ha-font-family-body, var(--paper-font-body1_-_font-family, Roboto, sans-serif));
  --ww-ink: var(--primary-text-color);
  --ww-muted: var(--secondary-text-color);
  --ww-line: var(--divider-color, rgba(127,127,127,.25));
  --ww-card: var(--card-background-color, var(--ha-card-background, #fff));
  --ww-accent: var(--primary-color);
  --ww-bar: color-mix(in srgb, var(--primary-color) 70%, var(--ww-card));
  --ww-excess: var(--warning-color, #ffa600);
  --ww-alert: var(--error-color, #db4437);
  --ww-ok: var(--success-color, #43a047);
  --ww-normal: var(--primary-text-color);
  --ww-radius: var(--ha-card-border-radius, 12px);
}
* { box-sizing: border-box; }
button { font: inherit; color: inherit; }
.top {
  position: sticky; top: 0; z-index: 3;
  display: flex; align-items: center; gap: 4px;
  height: var(--header-height, 56px);
  padding: 0 12px 0 4px;
  background: var(--app-header-background-color, var(--primary-color));
  color: var(--app-header-text-color, #fff);
  border-bottom: var(--app-header-border-bottom, none);
}
.top .name { font-size: 20px; font-weight: 400; margin-left: 8px; flex: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.top .back { display: none; }
.tabs { display: flex; gap: 2px; height: 100%; }
.tab {
  background: none; border: 0; padding: 0 14px; cursor: pointer; height: 100%;
  color: inherit; opacity: .75; font-size: 14px; font-weight: 500; letter-spacing: .01em;
  border-bottom: 2px solid transparent;
}
.tab[aria-selected="true"] { opacity: 1; border-bottom-color: currentColor; }
.tab:focus-visible, .btn:focus-visible, .row:focus-visible, .iconbtn:focus-visible { outline: 2px solid var(--ww-accent); outline-offset: 2px; }
.iconbtn { background: none; border: 0; color: inherit; width: 48px; height: 48px; display: grid; place-items: center; cursor: pointer; border-radius: 50%; }

.wrap { max-width: 1240px; margin: 0 auto; padding: 20px 16px 48px; }
.verdict { display: flex; align-items: center; gap: 14px; margin: 4px 4px 20px; }
.verdict .mark { width: 44px; height: 44px; border-radius: 50%; display: grid; place-items: center; flex: none;
  background: color-mix(in srgb, var(--v-color) 16%, transparent); color: var(--v-color); }
.verdict .mark ha-icon { --mdc-icon-size: 26px; }
.verdict h1 { font-size: 26px; line-height: 1.15; font-weight: 500; margin: 0; letter-spacing: -.01em; }
.verdict p { margin: 2px 0 0; color: var(--ww-muted); font-size: 14px; }

.layout { display: grid; grid-template-columns: minmax(260px, 340px) minmax(0, 1fr); gap: 16px; align-items: start; }
.panel { background: var(--ww-card); border-radius: var(--ww-radius); border: 1px solid var(--ww-line); }
.list { padding: 6px 0; position: sticky; top: calc(var(--header-height, 56px) + 16px); }
.group { padding: 12px 16px 4px; font-size: 13px; color: var(--ww-muted); font-weight: 500; }
.row {
  display: grid; grid-template-columns: 36px 1fr auto; gap: 2px 10px; align-items: center;
  width: 100%; text-align: left; background: none; border: 0; padding: 9px 14px 9px 12px; cursor: pointer;
  border-left: 3px solid transparent;
}
.row:hover { background: color-mix(in srgb, var(--ww-ink) 4%, transparent); }
.row[aria-current="true"] { background: color-mix(in srgb, var(--ww-accent) 10%, transparent); border-left-color: var(--ww-accent); }
.row ha-icon { grid-row: span 2; color: var(--ww-muted); --mdc-icon-size: 22px; justify-self: center; }
.row .n { font-size: 15px; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.row .s { grid-column: 2 / 4; font-size: 12.5px; color: var(--ww-muted); font-variant-numeric: tabular-nums; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.dot { width: 8px; height: 8px; border-radius: 50%; background: var(--ww-ok); justify-self: end; }
.dot.anomaly { background: var(--ww-alert); box-shadow: 0 0 0 3px color-mix(in srgb, var(--ww-alert) 25%, transparent); }
.dot.learning, .dot.no_data { background: transparent; border: 1.5px solid var(--ww-muted); }
.dot.paused { background: var(--ww-muted); }
.dot.holiday { background: var(--ww-accent); }

.detail { padding: 20px 22px 24px; min-width: 0; }
.dhead { display: flex; align-items: flex-start; gap: 12px; flex-wrap: wrap; }
.dhead .who { flex: 1; min-width: 200px; }
.dhead h2 { margin: 0; font-size: 22px; font-weight: 500; letter-spacing: -.01em; }
.dhead .kind { color: var(--ww-muted); font-size: 13.5px; margin-top: 2px; }
.state { display: inline-flex; align-items: center; gap: 6px; font-size: 13.5px; margin-top: 8px; }
.actions { display: flex; gap: 8px; flex-wrap: wrap; }
.btn {
  border: 1px solid var(--ww-line); background: none; border-radius: 18px; padding: 7px 14px; cursor: pointer;
  font-size: 13.5px; font-weight: 500; color: var(--ww-accent); display: inline-flex; align-items: center; gap: 6px; text-decoration: none;
}
.btn:hover { background: color-mix(in srgb, var(--ww-accent) 8%, transparent); }
.btn.solid { background: var(--ww-accent); color: var(--text-primary-color, #fff); border-color: transparent; }
.btn[disabled] { opacity: .5; cursor: default; }
.btn ha-icon { --mdc-icon-size: 18px; }

.alerts { margin: 18px 0 4px; display: grid; gap: 8px; }
.alert { border-radius: 10px; padding: 12px 14px; background: color-mix(in srgb, var(--ww-alert) 9%, var(--ww-card)); border: 1px solid color-mix(in srgb, var(--ww-alert) 35%, transparent); }
.alert p { margin: 0 0 10px; font-size: 14.5px; line-height: 1.45; }
.alert .actions .btn { color: var(--ww-ink); }
.snoozed { margin-top: 10px; font-size: 13px; color: var(--ww-muted); display: flex; gap: 6px; align-items: center; }
.snoozed ha-icon { --mdc-icon-size: 16px; }

section.chart { margin-top: 26px; }
section.chart h3, section.learned h3 { margin: 0; font-size: 16px; font-weight: 500; }
.read { margin: 3px 0 12px; color: var(--ww-muted); font-size: 13.5px; line-height: 1.45; max-width: 70ch; }
.read b { color: var(--ww-ink); font-weight: 500; font-variant-numeric: tabular-nums; }
.plot { position: relative; margin-left: 52px; }
.plot svg { display: block; width: 100%; overflow: visible; }
.plot .yl { position: absolute; right: calc(100% + 8px); font-size: 11px; color: var(--ww-muted); transform: translateY(-50%); font-variant-numeric: tabular-nums; white-space: nowrap; }
.axis { position: relative; height: 16px; margin: 6px 0 0 52px; font-size: 11px; color: var(--ww-muted); font-variant-numeric: tabular-nums; }
.axis span { position: absolute; top: 0; transform: translateX(-50%); white-space: nowrap; }
.legend { display: flex; flex-wrap: wrap; gap: 6px 16px; margin-top: 10px; font-size: 12.5px; color: var(--ww-muted); }
.legend i { display: inline-block; width: 12px; height: 10px; border-radius: 2px; margin-right: 6px; vertical-align: -1px; }
.legend i.line { height: 0; border-top: 2px solid var(--ww-normal); border-radius: 0; vertical-align: 3px; }
.legend i.dash { height: 0; border-top: 2px dashed var(--ww-alert); border-radius: 0; vertical-align: 3px; }
.tip {
  position: absolute; z-index: 2; pointer-events: none; transform: translate(-50%, calc(-100% - 8px));
  background: var(--ww-ink); color: var(--ww-card); font-size: 12.5px; padding: 6px 9px; border-radius: 6px; white-space: nowrap;
  font-variant-numeric: tabular-nums; box-shadow: 0 2px 8px rgba(0,0,0,.18);
}
.hit { fill: transparent; cursor: default; }
.hit.pick { cursor: pointer; }
.chart-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.chart-head h3 { margin: 0; }
.daynav { display: flex; align-items: center; gap: 2px; }
.iconbtn.sm { width: 36px; height: 36px; }
.iconbtn:disabled { opacity: .3; cursor: default; }
.hit:hover + .hov, .hit.on + .hov { opacity: 1; }
.hov { opacity: 0; fill: color-mix(in srgb, var(--ww-ink) 7%, transparent); pointer-events: none; }

section.learned { margin-top: 30px; padding-top: 22px; border-top: 1px solid var(--ww-line); }
dl { display: grid; grid-template-columns: minmax(140px, 220px) 1fr; gap: 10px 20px; margin: 14px 0 0; font-size: 14px; }
dt { color: var(--ww-muted); }
dd { margin: 0; line-height: 1.45; font-variant-numeric: tabular-nums; }
dd ul { margin: 0; padding: 0; list-style: none; display: grid; gap: 3px; }
dl.years { grid-template-columns: 56px 1fr; gap: 4px 16px; font-size: 13.5px; }
.sign { display: inline-block; width: 1.2em; color: var(--ww-muted); }
.who-home { color: var(--ww-ok); }

.alist { padding: 4px 0; }
.aday { padding: 14px 20px 4px; font-size: 13px; color: var(--ww-muted); font-weight: 500; }
.aitem { display: grid; grid-template-columns: 36px 1fr auto; gap: 2px 12px; padding: 10px 20px 12px 16px; align-items: start; }
.aitem ha-icon { color: var(--ww-muted); --mdc-icon-size: 22px; margin-top: 2px; justify-self: center; }
.aitem .m { font-size: 14.5px; line-height: 1.45; }
.aitem .meta { grid-column: 2; font-size: 12.5px; color: var(--ww-muted); display: flex; gap: 10px; flex-wrap: wrap; }
.aitem .time { font-size: 12.5px; color: var(--ww-muted); font-variant-numeric: tabular-nums; }
.chip { display: inline-flex; align-items: center; gap: 4px; }
.chip.ok { color: var(--ww-ok); }
.chip.crit { color: var(--ww-alert); }
.chip ha-icon { --mdc-icon-size: 15px; margin: 0; color: inherit; }
.empty { padding: 40px 24px; text-align: center; color: var(--ww-muted); font-size: 14.5px; line-height: 1.5; max-width: 52ch; margin: 0 auto; }
.skeleton { height: 160px; border-radius: 8px; background: color-mix(in srgb, var(--ww-ink) 5%, transparent); margin-top: 26px; }

@media (max-width: 870px) {
  .layout { grid-template-columns: 1fr; }
  .list { position: static; }
  :host([data-view="detail"]) .list, :host([data-view="detail"]) .verdict { display: none; }
  :host([data-view="list"]) .detail { display: none; }
  :host([data-view="detail"]) .top .back { display: grid; }
  :host([data-view="detail"]) .top .menu { display: none; }
  .wrap { padding: 14px 10px 40px; }
  .detail { padding: 16px 16px 20px; }
  dl { grid-template-columns: 1fr; gap: 2px; }
  dd { margin-bottom: 10px; }
  .verdict h1 { font-size: 22px; }
}
@media (prefers-reduced-motion: no-preference) {
  .row, .btn, .tab { transition: background-color .15s, opacity .15s; }
}
`;

class WattWatchPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._tab = "monitors";
    this._monitors = null;
    this._details = {};
    this._solarSel = {};
    this._solarDayCache = {};
    this._alerts = null;
    this._selected = null;
    this._busy = {};
    this._sig = null;
    this._detailAt = {};
    this._detailErr = {};
    this._error = null;
    this._view = "list";
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this._menu) {
      this._menu.hass = hass;
    }
    const sig =
      Object.values(hass.states)
        .filter((s) => s.attributes && s.attributes.wattwatch)
        .map((s) => s.entity_id + s.last_updated)
        .join("|") + hass.language;
    if (sig !== this._sig) {
      this._sig = sig;
      this._load(first);
    }
  }

  set narrow(v) {
    this._narrow = v;
    if (this._menu) this._menu.narrow = v;
  }

  set route(r) {
    this._route = r;
    const id = r && r.path ? r.path.replace(/^\//, "").split("/")[0] : "";
    if (id && id !== this._selected) {
      this._selected = id;
      this._view = "detail";
      if (this.isConnected) this.setAttribute("data-view", "detail");
    }
  }

  set panel(p) {
    this._panel = p;
  }

  connectedCallback() {
    if (!this.hasAttribute("data-view")) this.setAttribute("data-view", this._view);
    this._skeleton();
  }

  // ------------------------------------------------------------ data

  async _load(first) {
    try {
      const res = await this._hass.callWS({ type: "wattwatch/monitors" });
      this._monitors = res.monitors;
      this._error = null;
      if (!this._selected || !this._monitors.some((m) => m.entry_id === this._selected)) {
        const firstBad = this._monitors.find((m) => m.status === "anomaly");
        this._selected = (firstBad || this._monitors[0] || {}).entry_id || null;
      }
      this._render();
      if (this._selected) this._loadDetail(this._selected, first);
      if (this._tab === "alerts") this._loadAlerts();
    } catch (err) {
      this._error = err && err.message ? err.message : String(err);
      this._render();
    }
  }

  async _loadDetail(id, force) {
    const last = this._detailAt[id] || 0;
    if (!force && this._details[id] && Date.now() - last < 60000) return;
    this._detailAt[id] = Date.now();
    try {
      this._details[id] = await this._hass.callWS({ type: "wattwatch/detail", entry_id: id });
      delete this._detailErr[id];
    } catch (err) {
      this._detailAt[id] = 0;
      this._detailErr[id] = (err && err.message) || String(err);
    }
    if (id === this._selected) this._render();
  }

  async _loadAlerts() {
    try {
      const res = await this._hass.callWS({ type: "wattwatch/alerts" });
      this._alerts = res.alerts;
      this._render();
    } catch (err) {
      this._alerts = [];
      this._render();
    }
  }

  async _action(id, action, key) {
    const busyKey = `${id}:${action}:${key || ""}`;
    this._busy[busyKey] = true;
    this._render();
    try {
      const msg = { type: "wattwatch/action", entry_id: id, action };
      if (key) msg.key = key;
      await this._hass.callWS(msg);
      await this._loadDetail(id, true);
      const res = await this._hass.callWS({ type: "wattwatch/monitors" });
      this._monitors = res.monitors;
      if (this._tab === "alerts") await this._loadAlerts();
    } finally {
      delete this._busy[busyKey];
      this._render();
    }
  }

  // ------------------------------------------------------------ text helpers

  _lang() {
    return (this._hass && this._hass.language || "en").startsWith("pt") ? "pt" : "en";
  }

  _t(key, vars = {}) {
    let s = TXT[this._lang()][key] ?? TXT.en[key] ?? key;
    if (typeof s === "object") s = vars.n === 1 ? s.one : s.other;
    for (const [k, v] of Object.entries(vars)) s = s.split(`{${k}}`).join(v);
    return s;
  }

  _num(v, digits = 1) {
    if (v === null || v === undefined || Number.isNaN(v)) return "–";
    return new Intl.NumberFormat(this._hass.language || "en", {
      maximumFractionDigits: digits,
      minimumFractionDigits: 0,
    }).format(v);
  }

  _pct(v) {
    if (v === null || v === undefined) return "";
    const s = this._num(Math.abs(v), 0);
    return `${v >= 0 ? "+" : "−"}${s}%`;
  }

  _day(iso, opts = { weekday: "short", day: "numeric" }) {
    const [y, m, d] = iso.split("-").map(Number);
    return new Date(y, m - 1, d).toLocaleDateString(this._hass.language || "en", opts);
  }

  _time(iso) {
    const d = new Date(iso);
    return d.toLocaleTimeString(this._hass.language || "en", { hour: "2-digit", minute: "2-digit" });
  }

  _statusText(m) {
    if (m.status === "learning") return this._t("st_learning", { p: m.confidence ?? 0 });
    return this._t(`st_${m.status}`);
  }

  _rowText(m) {
    if (m.kind === "solar") {
      if (m.solar_ratio !== null && m.solar_ratio !== undefined) return this._t("row_solar", { a: this._num(m.produced_today), r: this._num(m.solar_ratio, 0) });
      return this._t("row_solar_today", { a: this._num(m.produced_today) });
    }
    if (m.status === "learning" && !m.expected_today && m.kind !== "cycles") return this._t("row_learning");
    if (m.kind === "cycles") {
      if (m.current_cycle_minutes) return this._t("row_on", { m: this._num(m.current_cycle_minutes, 0), t: this._num(m.cycle_typical_minutes, 0) });
      if (m.cycle_typical_minutes) return this._t("row_off", { t: this._num(m.cycle_typical_minutes, 0) });
      return this._t("row_learning");
    }
    if (m.kind === "always_on" && m.base_load_w !== null && m.base_load_w !== undefined) {
      return this._t("row_base", { b: this._num(m.base_load_w, 0), n: this._num(m.base_load_normal_w, 0) });
    }
    return this._t("row_total", { a: this._num(m.actual_so_far), e: this._num(m.expected_so_far) });
  }

  // ------------------------------------------------------------ render

  _skeleton() {
    if (this.shadowRoot.childElementCount) return;
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
      <div class="top">
        <span class="menu"></span>
        <button class="iconbtn back" data-act="back" aria-label="${esc(this._t("back"))}"><ha-icon icon="mdi:arrow-left"></ha-icon></button>
        <div class="name">WattWatch</div>
        <div class="tabs" role="tablist"></div>
      </div>
      <div class="wrap"><div class="body"></div></div>`;
    const slot = this.shadowRoot.querySelector(".menu");
    if (customElements.get("ha-menu-button")) {
      this._menu = document.createElement("ha-menu-button");
      this._menu.hass = this._hass;
      this._menu.narrow = this._narrow;
      slot.appendChild(this._menu);
    }
    this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
    this.shadowRoot.addEventListener("pointerover", (ev) => this._tipShow(ev));
    this.shadowRoot.addEventListener("pointerout", (ev) => this._tipHide(ev));
    this.shadowRoot.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && this.getAttribute("data-view") === "detail") this._back();
    });
  }

  _render() {
    if (!this._hass) return;
    this._skeleton();
    const root = this.shadowRoot;
    root.querySelector(".tabs").innerHTML = ["monitors", "alerts"]
      .map((t) => `<button class="tab" role="tab" data-tab="${t}" aria-selected="${this._tab === t}">${esc(this._t(`tab_${t}`))}</button>`)
      .join("");
    const back = root.querySelector(".back");
    back.setAttribute("aria-label", this._t("back"));
    const body = root.querySelector(".body");
    const scroll = window.scrollY;
    if (this._error) {
      body.innerHTML = `<div class="panel empty">${esc(this._t("error", { e: this._error }))}</div>`;
      return;
    }
    if (!this._monitors) {
      body.innerHTML = `<div class="skeleton"></div>`;
      return;
    }
    if (!this._monitors.length) {
      body.innerHTML = `<div class="panel empty">${esc(this._t("none"))}</div>`;
      return;
    }
    body.innerHTML = this._tab === "alerts" ? this._verdict() + this._alertsView() : this._verdict() + this._monitorsView();
    if (Math.abs(window.scrollY - scroll) > 1) window.scrollTo(0, scroll);
  }

  _verdict() {
    const ms = this._monitors;
    const bad = ms.filter((m) => m.status === "anomaly");
    const learning = ms.filter((m) => m.status === "learning" || m.status === "no_data");
    const n = bad.reduce((acc, m) => acc + Math.max(1, (m.alerts || []).length), 0);
    let color = "var(--ww-ok)";
    let icon = "mdi:check";
    let title = this._t("all_ok");
    if (bad.length) {
      color = "var(--ww-alert)";
      icon = "mdi:alert-outline";
      title = this._t("attention", { n });
    } else if (learning.length === ms.length) {
      color = "var(--ww-muted)";
      icon = "mdi:school-outline";
      title = this._t("learning_all");
    }
    let sub = this._t("summary", { n: ms.length });
    if (learning.length && learning.length < ms.length) sub += this._t("learning_n", { n: learning.length });
    const away = ms.filter((m) => m.on_holiday).length;
    if (away) sub += this._t("holiday_n", { n: away });
    if (bad.length) sub = bad.map((m) => m.name).join(", ");
    return `<div class="verdict" style="--v-color:${color}">
      <div class="mark"><ha-icon icon="${icon}"></ha-icon></div>
      <div><h1>${esc(title)}</h1><p>${esc(sub)}</p></div></div>`;
  }

  _monitorsView() {
    const groups = KIND_ORDER.map((k) => [k, this._monitors.filter((m) => m.kind === k)]).filter(([, ms]) => ms.length);
    const list = groups
      .map(
        ([k, ms]) =>
          `<div class="group">${esc(this._t(`kind_${k}`))}</div>` +
          ms
            .map(
              (m) => `<button class="row" data-sel="${m.entry_id}" aria-current="${m.entry_id === this._selected}">
                <ha-icon icon="${iconFor(m)}"></ha-icon>
                <span class="n">${esc(m.name)}</span>
                <span class="dot ${m.status}" title="${esc(this._statusText(m))}" aria-label="${esc(this._statusText(m))}"></span>
                <span class="s">${esc(this._rowText(m))}</span>
              </button>`
            )
            .join("")
      )
      .join("");
    return `<div class="layout"><nav class="panel list">${list}</nav><article class="panel detail">${this._detailView()}</article></div>`;
  }

  _detailView() {
    const m = this._monitors.find((x) => x.entry_id === this._selected);
    if (!m) return "";
    const d = this._details[m.entry_id];
    const busyRefresh = this._busy[`${m.entry_id}:refresh:`];
    const stateColor =
      m.status === "anomaly" ? "var(--ww-alert)" : m.status === "monitoring" ? "var(--ww-ok)" : "var(--ww-muted)";
    let html = `<div class="dhead">
      <div class="who"><h2>${esc(m.name)}</h2><div class="kind">${esc(this._t(`kind_${m.kind}`))}</div>
        <div class="state"><span class="dot ${m.status}"></span><span style="color:${stateColor}">${esc(this._statusText(m))}</span></div>
      </div>
      <div class="actions">
        <button class="btn" data-act="refresh" ${busyRefresh ? "disabled" : ""}><ha-icon icon="mdi:refresh"></ha-icon>${esc(this._t("evaluate"))}</button>
        ${m.kind === "solar" ? `<button class="btn" data-act="cleaned" ${this._busy[`${m.entry_id}:cleaned:`] ? "disabled" : ""}><ha-icon icon="mdi:spray-bottle"></ha-icon>${esc(this._t("cleaned_btn"))}</button>` : ""}
        <a class="btn" href="/config/integrations/integration/wattwatch#config_entry=${m.entry_id}"><ha-icon icon="mdi:cog-outline"></ha-icon>${esc(this._t("configure"))}</a>
      </div></div>`;
    if ((m.alerts || []).length) {
      html += `<div class="alerts">${m.alerts
        .map(
          (a) => `<div class="alert"><p>${esc(a.message)}</p><div class="actions">
            <button class="btn" data-act="mark_normal" data-key="${esc(a.key)}" ${this._busy[`${m.entry_id}:mark_normal:${a.key}`] ? "disabled" : ""}><ha-icon icon="mdi:check"></ha-icon>${esc(this._t("normal_btn"))}</button>
            <button class="btn" data-act="snooze" ${this._busy[`${m.entry_id}:snooze:`] || m.snoozed_until ? "disabled" : ""}><ha-icon icon="mdi:bell-sleep-outline"></ha-icon>${esc(this._t("snooze_btn"))}</button>
          </div></div>`
        )
        .join("")}</div>`;
    }
    if (m.snoozed_until && new Date(m.snoozed_until) > new Date()) {
      const until = new Date(m.snoozed_until).toLocaleString(this._hass.language || "en", { weekday: "short", hour: "2-digit", minute: "2-digit" });
      html += `<div class="snoozed"><ha-icon icon="mdi:bell-sleep-outline"></ha-icon>${esc(this._t("snoozed_until", { t: until }))}</div>`;
    }
    if (!d && this._detailErr[m.entry_id]) {
      return html + `<p class="read" style="margin-top:24px">${esc(this._t("error", { e: this._detailErr[m.entry_id] }))}</p>`;
    }
    if (!d) return html + `<div class="skeleton"></div>`;
    if (m.kind === "solar") return html + this._solarView(d);
    if (m.kind === "cycles") {
      html += this._cyclesChart(d);
    } else {
      html += this._todayChart(d);
      if (m.kind === "total") html += this._daysChart(d);
      html += this._nightsChart(d);
    }
    if (d.drift) html += this._driftChart(d.drift);
    html += this._learned(d);
    return html;
  }

  // ------------------------------------------------------------ charts

  _alertedDays(d) {
    const days = new Set();
    for (const h of d.history || []) {
      const mt = String(h.key || "").match(/(\d{4}-\d{2}-\d{2})/);
      if (mt) days.add(`${h.detector === "base_load" ? "n" : "d"}:${mt[1]}`);
    }
    return days;
  }

  _niceMax(v) {
    if (!(v > 0)) return 1;
    const p = Math.pow(10, Math.floor(Math.log10(v)));
    for (const k of [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) if (k * p >= v) return k * p;
    return 10 * p;
  }

  /* Bars (measured) against a stepped "normal" line. items: {actual, expected, alert, tip, muted}. */
  _bars(items, { unit, digits = 1, height = 150, labels, labelEvery = 1, refLines = [], excess = true }) {
    const n = items.length;
    const W = n * 10;
    const H = height;
    const max = this._niceMax(
      Math.max(...items.map((i) => Math.max(i.actual ?? 0, i.expected ?? 0)), ...refLines.map((r) => r.value), 0) * 1.08
    );
    const y = (v) => H - (v / max) * H;
    const gap = n > 20 ? 1.6 : 2.4;
    let svg = "";
    // gridlines
    const ticks = [max / 2, max];
    for (const t of ticks) svg += `<line x1="0" x2="${W}" y1="${y(t)}" y2="${y(t)}" stroke="var(--ww-line)" stroke-width="1" vector-effect="non-scaling-stroke"/>`;
    svg += `<line x1="0" x2="${W}" y1="${H}" y2="${H}" stroke="var(--ww-muted)" stroke-opacity=".5" stroke-width="1" vector-effect="non-scaling-stroke"/>`;
    items.forEach((it, i) => {
      const x = i * 10 + gap / 2;
      const w = 10 - gap;
      if (it.actual !== null && it.actual !== undefined) {
        const a = it.actual;
        const e = it.expected;
        const top = y(a);
        const r = Math.min(1.4, w / 3);
        if (it.alert) {
          svg += this._bar(x, top, w, H - top, r, "var(--ww-alert)");
        } else if (it.running) {
          svg += this._bar(x, top, w, H - top, r, "var(--ww-accent)", 0.45);
        } else if (excess && e !== null && e !== undefined && a > e * 1.1 && !it.muted) {
          svg += this._bar(x, y(e), w, H - y(e), 0, "var(--ww-bar)");
          svg += this._bar(x, top, w, y(e) - top, r, "var(--ww-excess)");
        } else {
          svg += this._bar(x, top, w, H - top, r, it.muted ? "var(--ww-muted)" : "var(--ww-bar)", it.muted ? 0.35 : 1);
        }
      }
    });
    // normal: stepped line
    let path = "";
    let open = false;
    items.forEach((it, i) => {
      if (it.expected === null || it.expected === undefined) {
        open = false;
        return;
      }
      const yy = y(it.expected).toFixed(2);
      path += `${open ? "L" : "M"}${i * 10},${yy}L${i * 10 + 10},${yy}`;
      open = true;
    });
    if (path) svg += `<path d="${path}" fill="none" stroke="var(--ww-normal)" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>`;
    for (const r of refLines) {
      svg += `<line x1="0" x2="${W}" y1="${y(r.value)}" y2="${y(r.value)}" stroke="${r.color}" stroke-width="2" ${r.dash ? 'stroke-dasharray="5 4"' : ""} vector-effect="non-scaling-stroke"/>`;
    }
    // hit targets (whole column), hover tint after it
    items.forEach((it, i) => {
      const pick = it.day ? ` data-day="${esc(it.day)}"` : "";
      svg += `<rect class="hit${it.day ? " pick" : ""}"${pick} data-tip="${esc(it.tip)}" data-i="${i}" x="${i * 10}" y="0" width="10" height="${H}"/><rect class="hov" x="${i * 10}" y="0" width="10" height="${H}"/>`;
    });
    const yl = ticks
      .map((t) => `<span class="yl" style="top:${(y(t) / H) * 100}%">${esc(this._num(t, t < 1 ? 2 : digits))} ${esc(unit)}</span>`)
      .join("");
    const axis = labels
      ? `<div class="axis">${labels
          .map((l, i) => (i % labelEvery === 0 ? `<span style="left:${((i + 0.5) / n) * 100}%">${esc(l)}</span>` : ""))
          .join("")}</div>`
      : "";
    return `<div class="plot" data-n="${n}"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" height="${H}" role="img">${svg}</svg>${yl}</div>${axis}`;
  }

  _bar(x, yTop, w, h, r, fill, opacity = 1) {
    if (h <= 0) return "";
    r = Math.min(r, h);
    const x2 = x + w;
    const yB = yTop + h;
    const d = r
      ? `M${x},${yB}V${yTop + r}Q${x},${yTop} ${x + r},${yTop}H${x2 - r}Q${x2},${yTop} ${x2},${yTop + r}V${yB}Z`
      : `M${x},${yB}V${yTop}H${x2}V${yB}Z`;
    return `<path d="${d}" fill="${fill}" fill-opacity="${opacity}"/>`;
  }

  _legend(entries) {
    return `<div class="legend">${entries
      .map(([cls, color, label]) => `<span><i class="${cls}" style="${color ? `background:${color}` : ""}"></i>${esc(label)}</span>`)
      .join("")}</div>`;
  }

  _todayChart(d) {
    const rows = d.charts.today;
    const items = rows.map((r) => ({
      actual: r.actual,
      expected: r.expected,
      tip: this._t("hour_tip", {
        h: r.hour,
        h2: r.hour + 1,
        a: r.actual === null ? "–" : this._num(r.actual, 2),
        e: r.expected === null ? "–" : this._num(r.expected, 2),
      }),
    }));
    const labels = rows.map((r) => `${r.hour}h`);
    let read = this._t("today_none");
    if (d.until_hour) {
      read = this._t(d.deviation_pct !== null && d.deviation_pct !== undefined ? "today_read" : "today_read_nodev", {
        h: d.until_hour,
        a: `<b>${this._num(d.actual_so_far)}</b>`,
        e: `<b>${this._num(d.expected_so_far)}</b>`,
        d: this._pct(d.deviation_pct),
      });
    }
    const hasExcess = rows.some((r) => r.actual !== null && r.expected !== null && r.actual > r.expected * 1.1);
    return `<section class="chart"><h3>${esc(this._t("today"))}</h3><p class="read">${read}</p>
      ${this._bars(items, { unit: "kWh", digits: 1, labels, labelEvery: 3 })}
      ${this._legend([
        ["", "var(--ww-bar)", this._t("legend_actual")],
        ...(hasExcess ? [["", "var(--ww-excess)", this._t("legend_excess")]] : []),
        ["line", "", this._t("legend_normal")],
      ])}</section>`;
  }

  _daysChart(d) {
    const rows = d.charts.days;
    if (!rows.length) return "";
    const alerted = this._alertedDays(d);
    const items = rows.map((r) => ({
      actual: r.actual,
      expected: r.expected,
      alert: alerted.has(`d:${r.day}`),
      muted: r.excluded,
      tip:
        this._t("day_tip", {
          d: this._day(r.day, { weekday: "short", day: "numeric", month: "short" }),
          a: this._num(r.actual),
          e: r.expected === null ? "–" : this._num(r.expected),
        }) + (r.excluded ? ` (${this._t(r.holiday ? "excluded_holiday" : "excluded")})` : ""),
    }));
    const exp = rows.map((r) => r.expected).filter((v) => v !== null);
    const typical = exp.length ? exp.sort((a, b) => a - b)[Math.floor(exp.length / 2)] : null;
    const labels = rows.map((r) => this._day(r.day, { day: "numeric" }));
    const anyAlert = items.some((i) => i.alert);
    const anyExcess = items.some((i) => !i.alert && !i.muted && i.expected !== null && i.actual > i.expected * 1.1);
    return `<section class="chart"><h3>${esc(this._t("days"))}</h3>
      <p class="read">${this._t("days_read", { e: `<b>${this._num(typical)}</b>` })}</p>
      ${this._bars(items, { unit: "kWh", digits: 0, labels, labelEvery: rows.length > 10 ? 2 : 1 })}
      ${this._legend([
        ["", "var(--ww-bar)", this._t("legend_actual")],
        ...(anyExcess ? [["", "var(--ww-excess)", this._t("legend_excess")]] : []),
        ...(anyAlert ? [["", "var(--ww-alert)", this._t("legend_alert")]] : []),
        ["line", "", this._t("legend_normal")],
      ])}</section>`;
  }

  _nightsChart(d) {
    const rows = d.charts.nights;
    if (!rows.length) return "";
    const alerted = this._alertedDays(d);
    const items = rows.map((r) => ({
      actual: r.base_w,
      expected: r.normal_w,
      alert: alerted.has(`n:${r.day}`),
      tip: this._t("night_tip", {
        d: this._day(r.day, { weekday: "short", day: "numeric" }),
        a: this._num(r.base_w, 0),
        e: r.normal_w === null ? "–" : `${this._num(r.normal_w, 0)} W`,
      }),
    }));
    const normal = rows.length ? rows[rows.length - 1].normal_w : null;
    const labels = rows.map((r) => this._day(r.day, { day: "numeric" }));
    const anyAlert = items.some((i) => i.alert);
    const anyExcess = items.some((i) => !i.alert && i.expected !== null && i.actual > i.expected * 1.1);
    return `<section class="chart"><h3>${esc(this._t("nights"))}</h3>
      <p class="read">${this._t("nights_read", { n: `<b>${this._num(normal, 0)}</b>` })}</p>
      ${this._bars(items, { unit: "W", digits: 0, height: 110, labels, labelEvery: rows.length > 10 ? 2 : 1 })}
      ${this._legend([
        ["", "var(--ww-bar)", this._t("legend_actual")],
        ...(anyExcess ? [["", "var(--ww-excess)", this._t("legend_excess")]] : []),
        ...(anyAlert ? [["", "var(--ww-alert)", this._t("legend_alert")]] : []),
        ["line", "", this._t("legend_normal")],
      ])}</section>`;
  }

  _cyclesChart(d) {
    const cycles = d.cycles || [];
    const head = `<section class="chart"><h3>${esc(this._t("cycles"))}</h3>`;
    const read =
      d.cycle_typical_minutes && d.cycle_limit_minutes
        ? `<p class="read">${this._t("cycles_read", {
            t: `<b>${this._num(d.cycle_typical_minutes, 0)}</b>`,
            l: `<b>${this._num(d.cycle_limit_minutes, 0)}</b>`,
          })}</p>`
        : "";
    if (!cycles.length) return `${head}${read}<p class="read">${esc(this._t("cycles_none"))}</p></section>`;
    const limit = d.cycle_limit_minutes;
    const items = cycles.map((c) => {
      const when = new Date(c.start);
      const label = when.toLocaleString(this._hass.language || "en", { weekday: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
      return {
        actual: c.minutes,
        expected: null,
        alert: limit && c.minutes > limit,
        running: c.ongoing,
        tip: this._t("cycle_tip", { d: label, m: this._num(c.minutes, 0), k: this._num(c.kwh, 2) }),
      };
    });
    const labels = cycles.map((c) => new Date(c.start).toLocaleDateString(this._hass.language || "en", { day: "numeric" }));
    const refLines = [];
    if (d.cycle_typical_minutes) refLines.push({ value: d.cycle_typical_minutes, color: "var(--ww-normal)" });
    if (limit) refLines.push({ value: limit, color: "var(--ww-alert)", dash: true });
    const anyRunning = items.some((i) => i.running);
    const anyAlert = items.some((i) => i.alert);
    return `${head}${read}
      ${this._bars(items, { unit: "min", digits: 0, height: 140, labels, labelEvery: Math.max(1, Math.ceil(items.length / 12)), refLines })}
      ${this._legend([
        ["", "var(--ww-bar)", this._t("legend_actual")],
        ...(anyRunning ? [["", "color-mix(in srgb, var(--ww-accent) 45%, transparent)", this._t("legend_running")]] : []),
        ...(anyAlert ? [["", "var(--ww-alert)", this._t("legend_alert")]] : []),
        ...(d.cycle_typical_minutes ? [["line", "", this._t("legend_typical")]] : []),
        ...(limit ? [["dash", "", this._t("legend_limit")]] : []),
      ])}</section>`;
  }

  _driftChart(dr) {
    const unit = this._t(`drift_unit_${dr.indicator}`);
    const digits = dr.indicator === "night_w" ? 0 : 1;
    const head = `<section class="chart"><h3>${esc(this._t("drift"))}</h3>`;
    let read;
    if (dr.status === "learning" || dr.reference === null || dr.reference === undefined) {
      read = `<p class="read">${esc(this._t("drift_learning", { n: dr.days }))}</p>`;
    } else {
      read = `<p class="read">${this._t("drift_read", {
        c: `<b>${this._num(dr.current, digits)}</b>`,
        r: `<b>${this._num(dr.reference, digits)}</b>`,
        u: esc(unit),
        d: this._pct(dr.deviation_pct),
        t: this._num(dr.threshold_pct, 0),
      })}${dr.status === "drift" ? ` <b>${esc(this._t("drift_bad"))}</b>` : ""}</p>
      <p class="read">${esc(this._t(dr.uses_year ? "drift_ref_year" : "drift_ref_recent"))} ${
        dr.temp_r2 && dr.temp_r2 >= 0.1
          ? esc(this._t("drift_temp", { p: this._num(dr.temp_r2 * 100, 0), s: this._num(dr.temp_slope, 2), u: unit }))
          : esc(this._t("drift_temp_none"))
      }${dr.accepted ? ` ${esc(this._t("drift_accepted", { a: this._num(dr.accepted, digits), u: unit }))}` : ""}</p>`;
    }
    const months = (dr.months || []).filter((m, i, all) => m.value !== null || all.slice(0, i).some((x) => x.value !== null));
    if (!months.some((m) => m.value !== null)) return `${head}${read}</section>`;
    const items = months.map((m) => {
      const label = this._day(`${m.month}-01`, { month: "long", year: "numeric" });
      return {
        actual: m.value,
        expected: m.previous_year,
        tip: this._t("month_tip", {
          m: label,
          a: m.value === null ? "–" : `${this._num(m.value, digits)} ${unit}`,
          p: m.previous_year === null ? "–" : `${this._num(m.previous_year, digits)} ${unit}`,
        }),
      };
    });
    const labels = months.map((m) => this._day(`${m.month}-01`, { month: "short" }));
    const anyPrev = months.some((m) => m.previous_year !== null);
    return `${head}${read}
      ${this._bars(items, { unit: dr.indicator === "night_w" ? "W" : "", digits, height: 120, labels })}
      ${this._legend([
        ["", "var(--ww-bar)", this._t("legend_this_year")],
        ...(anyPrev ? [["line", "", this._t("legend_last_year")]] : []),
      ])}</section>`;
  }

  // ------------------------------------------------------------ solar panels

  _solarView(d) {
    const s = d.solar;
    if (!s) return `<section class="chart"><p class="read">${esc(this._t("sol_learning", { n: 0, m: 10 }))}</p></section>`;
    return (
      this._solarEff(d) +
      this._solarToday(d) +
      this._solarSoiling(d) +
      this._solarDays(d) +
      this._solarMonths(d) +
      this._solarHealth(d) +
      this._solarSetup(d)
    );
  }

  _solarEff(d) {
    const s = d.solar;
    let read;
    if (s.status === "learning" || s.ratio_now === null) {
      read = esc(this._t("sol_learning", { n: s.clear_days, m: 10 }));
    } else {
      read = this._t(s.ratio_clean ? "sol_eff_read" : "sol_eff_read_noclean", {
        r: `<b>${this._num(s.ratio_now, 0)}</b>`,
        c: `<b>${this._num(s.ratio_clean, 0)}</b>`,
      });
    }
    return `<section class="chart"><h3>${esc(this._t("sol_eff"))}</h3><p class="read">${read}</p>
      <p class="read">${esc(this._t("sol_eff_explain"))}</p></section>`;
  }

  _solarDayData(d) {
    const id = this._selected;
    const sel = this._solarSel[id];
    if (!sel || sel === (d.solar_day || {}).day) return d.solar_day;
    return this._solarDayCache[`${id}:${sel}`] || null;
  }

  async _solarGo(day) {
    const id = this._selected;
    const d = this._details[id];
    if (!d) return;
    const today = (d.solar_day || {}).day;
    this._solarSel[id] = day;
    const key = `${id}:${day}`;
    if (day !== today && !this._solarDayCache[key]) {
      this._render();
      try {
        this._solarDayCache[key] = await this._hass.callWS({ type: "wattwatch/solar_day", entry_id: id, day });
      } catch (e) {
        this._solarDayCache[key] = { day, hours: [], error: true };
      }
    }
    this._render();
    const sec = this.shadowRoot.querySelector("#solar-day");
    if (sec && sec.getBoundingClientRect().top < 0) sec.scrollIntoView({ block: "start" });
  }

  _shiftDay(iso, n) {
    const [y, m, dd] = iso.split("-").map(Number);
    const t = new Date(Date.UTC(y, m - 1, dd + n));
    return t.toISOString().slice(0, 10);
  }

  _solarToday(d) {
    const today = (d.solar_day || {}).day;
    if (!today) return "";
    const sel = this._solarSel[this._selected] || today;
    const data = this._solarDayData(d);
    const first = (d.solar_day || {}).first_day;
    const prev = this._shiftDay(sel, -1);
    const next = this._shiftDay(sel, 1);
    const title =
      sel === today
        ? this._t("sol_today")
        : sel === this._shiftDay(today, -1)
          ? this._t("sol_yesterday")
          : this._day(sel, { weekday: "short", day: "numeric", month: "short", year: "numeric" });
    const nav = `<div class="daynav">
      <button class="iconbtn sm" data-act="sday" data-day="${prev}" ${first && prev < first ? "disabled" : ""} aria-label="${esc(this._t("sol_prev"))}"><ha-icon icon="mdi:chevron-left"></ha-icon></button>
      <button class="iconbtn sm" data-act="sday" data-day="${next}" ${next > today ? "disabled" : ""} aria-label="${esc(this._t("sol_next"))}"><ha-icon icon="mdi:chevron-right"></ha-icon></button>
      ${sel !== today ? `<button class="btn" data-act="sday" data-day="${today}">${esc(this._t("sol_today"))}</button>` : ""}
    </div>`;
    const head = `<div class="chart-head"><h3>${esc(title)}</h3>${nav}</div>`;
    if (!data) return `<section class="chart" id="solar-day">${head}<div class="skeleton"></div></section>`;
    const rows = (data.hours || []).filter((r) => r.expected !== null || r.actual !== null);
    if (!rows.length) return `<section class="chart" id="solar-day">${head}<p class="read">${esc(this._t("sol_day_nodata"))}</p></section>`;
    const items = rows.map((r) => ({
      actual: r.actual,
      expected: r.expected,
      tip: this._t("sol_hour_tip", {
        h: r.hour,
        h2: r.hour + 1,
        a: r.actual === null ? "–" : this._num(r.actual, 2),
        e: r.expected === null ? "–" : this._num(r.expected, 2),
        s: r.sun === null ? "–" : this._num(r.sun, 0),
      }),
    }));
    const hasExp = data.expected !== null && data.expected !== undefined;
    let read;
    if (data.today) {
      read = this._t(hasExp ? "sol_today_read" : "sol_today_read_noexp", { a: `<b>${this._num(data.actual)}</b>`, e: `<b>${this._num(data.expected)}</b>` });
      if (d.energy_forecast_today !== null && d.energy_forecast_today !== undefined) {
        read += ` ${esc(this._t("sol_forecast_energy", { f: this._num(d.energy_forecast_today) }))}`;
      }
    } else {
      read = this._t(hasExp ? "sol_day_read" : "sol_today_read_noexp", { a: `<b>${this._num(data.actual)}</b>`, e: `<b>${this._num(data.expected)}</b>` });
      const extra = [];
      if (data.clear && data.ratio !== null) extra.push(this._t("sol_day_ratio_read", { r: this._num(data.ratio, 0) }));
      else if (data.cloud !== null && data.cloud !== undefined) extra.push(this._t("sol_day_cloudy_read", { c: this._num(data.cloud, 0) }));
      if (data.rain) extra.push(this._t("sol_day_rain_read", { r: this._num(data.rain, 1) }));
      if (extra.length) read += ` ${esc(extra.join(" "))}`;
    }
    return `<section class="chart" id="solar-day">${head}<p class="read">${read}</p>
      ${this._bars(items, { unit: "kWh", digits: 1, labels: rows.map((r) => `${r.hour}h`), labelEvery: 2, excess: false })}
      ${this._legend([
        ["", "var(--ww-bar)", this._t("legend_actual")],
        ...(hasExp ? [["line", "", this._t("legend_clean")]] : []),
      ])}</section>`;
  }

  _money(v) {
    if (v === null || v === undefined) return "";
    try {
      const lang = this._hass.language === "pt" ? "pt-PT" : this._hass.language || "en";
      return new Intl.NumberFormat(lang, { style: "currency", currency: this._details[this._selected]?.currency || "EUR" }).format(v);
    } catch (e) {
      return this._num(v, 2);
    }
  }

  _solarSoiling(d) {
    const s = d.solar;
    if (s.status === "learning") return "";
    const day = s.soiling_since ? this._day(s.soiling_since, { day: "numeric", month: "short" }) : "–";
    const how = this._t(s.soiling_since_rain ? "sol_soiling_rain" : "sol_soiling_hand");
    const lines = [];
    if (s.soiling_pct === null || s.soiling_pct === undefined) {
      lines.push(esc(this._t("sol_soiling_wait", { how, d: day })));
    } else {
      lines.push(this._t("sol_soiling_read", { s: `<b>${this._num(s.soiling_pct, 1)}</b>`, how: esc(how), d: esc(day) }));
      if (d.solar_loss_kwh) {
        const money = d.solar_loss_money !== null && d.solar_loss_money !== undefined ? ` (${this._money(d.solar_loss_money)})` : "";
        lines.push(esc(this._t("sol_lost", { k: this._num(d.solar_loss_kwh, 0), m: money })));
      }
      const t = (d.solar_config || {}).soiling_pct;
      if (s.recommend_cleaning) lines.push(`<b>${esc(this._t("sol_clean_now"))}</b>`);
      else if (s.soiling_pct >= t) lines.push(esc(this._t("sol_clean_rain")));
      else lines.push(esc(this._t("sol_clean_ok", { t: this._num(t, 1) })));
    }
    if (s.rain_next_mm !== null && s.rain_next_mm !== undefined) lines.push(esc(this._t("sol_rain_next", { r: this._num(s.rain_next_mm, 0) })));
    return `<section class="chart"><h3>${esc(this._t("sol_soiling"))}</h3>${lines.map((l) => `<p class="read">${l}</p>`).join("")}</section>`;
  }

  _solarDays(d) {
    const rows = d.solar_days || [];
    if (!rows.some((r) => r.actual !== null)) return "";
    const items = rows.map((r) => {
      let x = r.ratio !== null && r.ratio !== undefined && r.clear ? this._t("sol_day_ratio", { r: this._num(r.ratio, 0) }) : "";
      if (!r.clear && r.actual !== null) x += this._t("sol_day_cloudy");
      if (r.rain) x += this._t("sol_day_rain", { r: this._num(r.rain, 0) });
      return {
        actual: r.actual,
        expected: r.expected,
        muted: !r.clear,
        day: r.day,
        tip: this._t("sol_day_tip", {
          d: this._day(r.day, { weekday: "short", day: "numeric", month: "short" }),
          a: r.actual === null ? "–" : this._num(r.actual),
          e: r.expected === null ? "–" : this._num(r.expected),
          x,
        }),
      };
    });
    const labels = rows.map((r) => this._day(r.day, { day: "numeric" }));
    return `<section class="chart"><h3>${esc(this._t("sol_days"))}</h3><p class="read">${esc(this._t("sol_days_read"))}</p>
      ${this._bars(items, { unit: "kWh", digits: 0, labels, labelEvery: 3, excess: false })}
      ${this._legend([
        ["", "var(--ww-bar)", this._t("legend_actual")],
        ["", "var(--ww-muted)", this._t("legend_cloudy")],
        ["line", "", this._t("legend_clean")],
      ])}</section>`;
  }

  _solarMonths(d) {
    const months = (d.solar_months || []).filter((m, i, all) => m.actual !== null || all.slice(0, i).some((x) => x.actual !== null));
    if (!months.length) return "";
    const items = months.map((m) => ({
      actual: m.actual,
      expected: m.previous_year,
      tip: this._t("sol_month_tip", {
        m: this._day(`${m.month}-01`, { month: "long", year: "numeric" }),
        a: m.actual === null ? "–" : this._num(m.actual, 0),
        p: m.previous_year === null ? "–" : this._num(m.previous_year, 0),
        s: m.sun === null ? "–" : this._num(m.sun, 0),
        sp: m.sun_previous_year === null ? "–" : this._num(m.sun_previous_year, 0),
        r: m.ratio === null ? "–" : this._num(m.ratio, 0),
      }),
    }));
    const labels = months.map((m) => this._day(`${m.month}-01`, { month: "short" }));
    const years = (d.solar_years || [])
      .map((y) => `<dt>${y.year}</dt><dd>${esc(this._t("sol_year_v", { a: this._num(y.actual, 0), s: this._num(y.sun, 0), n: y.days }))}</dd>`)
      .join("");
    return `<section class="chart"><h3>${esc(this._t("sol_months"))}</h3><p class="read">${esc(this._t("sol_months_read"))}</p>
      ${this._bars(items, { unit: "kWh", digits: 0, height: 130, labels, excess: false })}
      ${this._legend([
        ["", "var(--ww-bar)", this._t("legend_this_year")],
        ...(months.some((m) => m.previous_year !== null) ? [["line", "", this._t("legend_last_year")]] : []),
      ])}
      ${years ? `<h3 style="margin-top:18px">${esc(this._t("sol_years"))}</h3><dl class="years">${years}</dl>` : ""}</section>`;
  }

  _solarHealth(d) {
    const s = d.solar;
    if (s.status === "learning") return "";
    const lines = [];
    lines.push(s.drop_pct >= 5 ? esc(this._t("sol_drop", { p: this._num(s.drop_pct, 0) })) : esc(this._t("sol_drop_none")));
    if (s.voltage_now) {
      lines.push(
        esc(
          s.voltage_ref
            ? this._t("sol_voltage", { v: this._num(s.voltage_now, 0), r: this._num(s.voltage_ref, 0) })
            : this._t("sol_voltage_now", { v: this._num(s.voltage_now, 0) })
        )
      );
    }
    if ((s.shade_hours || []).length) {
      const h = s.shade_hours;
      lines.push(esc(this._t("sol_shade", { h: `${h[0]}h–${h[h.length - 1] + 1}h` })));
    } else if (s.degradation_days >= 380) {
      lines.push(esc(this._t("sol_shade_none")));
    }
    lines.push(
      esc(
        s.degradation_pct_year !== null && s.degradation_pct_year !== undefined
          ? this._t("sol_degradation", { p: this._num(s.degradation_pct_year, 1) })
          : this._t("sol_degradation_wait", { n: s.degradation_days })
      )
    );
    return `<section class="chart"><h3>${esc(this._t("sol_health"))}</h3>${lines.map((l) => `<p class="read">${l}</p>`).join("")}</section>`;
  }

  _solarSetup(d) {
    const c = d.solar_config || {};
    const rows = [];
    let panels = this._t("sol_l_panels_v", { k: this._num(c.kwp, 2), t: this._num(c.tilt, 0), a: this._num(c.azimuth, 0) });
    if (c.panels) panels += `; ${this._t("sol_l_string", { n: c.panels })}`;
    rows.push([this._t("sol_l_panels"), esc(panels)]);
    let source = esc(this._t(c.open_meteo ? "sol_l_source_om" : "sol_l_source_cs"));
    if (d.weather_error) source += `<br>${esc(this._t("sol_l_weather_error", { e: d.weather_error }))}`;
    rows.push([this._t("sol_l_source"), source]);
    if (c.price_entity) {
      const st = this._hass.states[c.price_entity];
      rows.push([this._t("sol_l_price"), esc(st ? st.attributes.friendly_name || c.price_entity : c.price_entity)]);
    } else if (c.price_fixed) {
      rows.push([this._t("sol_l_price"), esc(this._t("sol_l_price_fixed", { v: this._money(c.price_fixed) }))]);
    }
    rows.push([this._t("l_confidence"), `${d.confidence ?? 0}%`]);
    rows.push([this._t("l_sensitivity"), this._t(`sens_${d.sensitivity}`)]);
    const th = [
      this._t("sol_th_soiling", { v: this._num(c.soiling_pct, 1) }),
      this._t("sol_th_rain", { v: this._num(c.rain_mm, 1) }),
      this._t("sol_th_drop", { v: this._num(c.drop_pct, 0) }),
      ...(c.voltage_entity ? [this._t("sol_th_voltage", { v: this._num(c.voltage_pct, 1) })] : []),
      this._t("sol_th_stopped"),
      this._t("sol_th_shade", { v: this._num(c.shade_pct, 0) }),
    ];
    rows.push([this._t("sol_l_thresholds"), `<ul>${th.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>`]);
    if ((d.cleanings || []).length) {
      rows.push([this._t("sol_l_cleanings"), esc(d.cleanings.map((x) => this._day(x, { day: "numeric", month: "short", year: "numeric" })).join(", "))]);
    }
    const acc = c.accepted || {};
    const fb = [];
    const fmt = (x) => this._day(x, { day: "numeric", month: "short" });
    if (acc.soiling_accepted) fb.push(this._t("sol_acc_soiling", { d: fmt(acc.soiling_accepted) }));
    if (acc.drop_from) fb.push(this._t("sol_acc_drop", { d: fmt(acc.drop_from) }));
    if (acc.voltage_from) fb.push(this._t("sol_acc_voltage", { d: fmt(acc.voltage_from) }));
    if ((acc.shade_accepted || []).length) fb.push(this._t("sol_acc_shade", { h: acc.shade_accepted.map((h) => `${h}h`).join(", ") }));
    rows.push([this._t("l_feedback"), fb.length ? `<ul>${fb.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>` : esc(this._t("fb_none"))]);
    const src = this._hass.states[c.production_entity];
    rows.push([this._t("l_sources"), esc(src ? src.attributes.friendly_name || c.production_entity : c.production_entity)]);
    return `<section class="learned"><h3>${esc(this._t("sol_setup"))}</h3><dl>${rows
      .map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v}</dd>`)
      .join("")}</dl></section>`;
  }

  // ------------------------------------------------------------ learned

  _learned(d) {
    const rows = [];
    if (d.kind !== "cycles") {
      rows.push([this._t("l_reference"), this._t("l_reference_v", { d: d.reference_days, n: d.reference_nights })]);
    }
    rows.push([this._t("l_confidence"), `${d.confidence ?? 0}%`]);
    rows.push([this._t("l_sensitivity"), this._t(`sens_${d.sensitivity}`)]);
    if (d.temperature_entity && d.kind !== "cycles") {
      const t = d.temperature === null || d.temperature === undefined ? "–" : this._num(d.temperature);
      rows.push([
        this._t(d.temperature_location === "appliance" ? "l_temperature_appliance" : "l_temperature_outdoor"),
        d.uses_temperature && d.kwh_per_degree
          ? this._t(d.kwh_per_degree < 0 ? "l_temp_uses_cold" : "l_temp_uses_warm", {
              s: this._num(Math.abs(d.kwh_per_degree), 2),
              t,
              u: d.temperature_unit || "°C",
            })
          : this._t("l_temp_flat", { t, u: d.temperature_unit || "°C" }),
      ]);
    }
    if ((d.people || []).length) {
      rows.push([
        this._t("l_people"),
        d.people
          .map((p) => `<span class="${p.home ? "who-home" : ""}">${esc(p.name)}</span> (${esc(this._t(p.home ? "l_people_home" : "l_people_away"))})`)
          .join(", "),
      ]);
    }
    if (d.holiday_calendar) {
      const st = this._hass.states[d.holiday_calendar];
      const cal = st ? st.attributes.friendly_name || d.holiday_calendar : d.holiday_calendar;
      let v = esc(this._t("l_holidays_v", { k: d.holiday_keyword, c: cal, n: d.holiday_days ?? 0 }));
      if (d.on_holiday) v += `<br>${esc(this._t("l_holidays_now"))}`;
      rows.push([this._t("l_holidays"), v]);
    }
    if ((d.away_ignore || []).length) {
      rows.push([this._t("l_ignore"), d.away_ignore.map((x) => esc(x.name)).join(", ")]);
    }
    const lim = [];
    const order = ["daily_extra_kwh", "home_extra_w", "away_extra_w", "base_extra_w", "stopped_hours"];
    const allowed = { total: order.slice(0, 4), always_on: ["daily_extra_kwh", "base_extra_w", "stopped_hours"], cycles: [] }[d.kind] || [];
    for (const k of order) {
      if (!allowed.includes(k)) continue;
      if (k === "away_extra_w" && !d.uses_occupancy && !(d.people || []).length) continue;
      if (k === "home_extra_w" && !(d.people || []).length) continue;
      const v = (d.limits || {})[k];
      if (v === null || v === undefined) continue;
      lim.push(this._t(`lim_${k}`, { v: this._num(v, k === "daily_extra_kwh" ? 2 : 0) }));
    }
    if (d.kind === "cycles" && d.cycle_limit_minutes) lim.push(this._t("lim_cycle", { v: this._num(d.cycle_limit_minutes, 0) }));
    if (lim.length) rows.push([this._t("l_limits"), `<ul>${lim.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>`]);
    const fb = [];
    const learned = d.learned || {};
    for (const [det, x] of Object.entries(learned.tolerance || {})) {
      fb.push(this._t("fb_tolerance", { d: this._t(`det_${det}`), x: this._num(x, 2) }));
    }
    if (learned.base_from) fb.push(this._t("fb_base_from", { t: this._day(learned.base_from.slice(0, 10), { day: "numeric", month: "short" }) }));
    if (learned.cycle_accept_minutes) fb.push(this._t("fb_cycle", { m: this._num(learned.cycle_accept_minutes, 0) }));
    rows.push([this._t("l_feedback"), fb.length ? `<ul>${fb.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>` : esc(this._t("fb_none"))]);
    if ((d.sources || []).length) {
      rows.push([
        this._t("l_sources"),
        `<ul>${d.sources
          .map((s) => `<li><span class="sign">${s.sign < 0 ? "−" : "+"}</span>${esc(s.name)}</li>`)
          .join("")}</ul>`,
      ]);
    }
    return `<section class="learned"><h3>${esc(this._t("learned"))}</h3><dl>${rows
      .map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v}</dd>`)
      .join("")}</dl></section>`;
  }

  // ------------------------------------------------------------ alerts tab

  _alertsView() {
    if (this._alerts === null) {
      this._loadAlerts();
      return `<div class="skeleton"></div>`;
    }
    if (!this._alerts.length) return `<div class="panel empty">${esc(this._t("alerts_none"))}</div>`;
    const byDay = new Map();
    for (const a of this._alerts) {
      const day = new Date(a.at);
      const key = `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, "0")}-${String(day.getDate()).padStart(2, "0")}`;
      if (!byDay.has(key)) byDay.set(key, []);
      byDay.get(key).push(a);
    }
    let html = `<div class="panel alist">`;
    for (const [day, items] of byDay) {
      html += `<div class="aday">${esc(this._day(day, { weekday: "long", day: "numeric", month: "long" }))}</div>`;
      for (const a of items) {
        const m = { name: a.monitor, kind: a.kind };
        html += `<div class="aitem"><ha-icon icon="${iconFor(m)}"></ha-icon>
          <div class="m">${esc(a.message)}</div><div class="time">${esc(this._time(a.at))}</div>
          <div class="meta"><span>${esc(a.monitor)}</span><span>${esc(this._t(`det_${a.detector}`))}</span>
          ${a.normal ? `<span class="chip ok"><ha-icon icon="mdi:check"></ha-icon>${esc(this._t("marked_normal"))}</span>` : ""}
          ${a.critical ? `<span class="chip crit"><ha-icon icon="mdi:alert"></ha-icon>${esc(this._t("critical"))}</span>` : ""}
          </div></div>`;
      }
    }
    return html + `</div>`;
  }

  // ------------------------------------------------------------ events

  _click(ev) {
    const path = ev.composedPath();
    const el = path.find((n) => n instanceof Element && (n.dataset.tab || n.dataset.sel || n.dataset.act || n.classList.contains("hit")));
    if (!el) return;
    if (el.classList && el.classList.contains("hit")) {
      if (el.dataset.day) {
        this._tipHide(null, true);
        this._solarGo(el.dataset.day);
        return;
      }
      this._tipShow({ target: el, composedPath: () => [el] }, true);
      return;
    }
    if (el.dataset.tab) {
      this._tab = el.dataset.tab;
      if (this._tab === "alerts") this._alerts = null;
      this.setAttribute("data-view", this._tab === "alerts" ? "alerts" : "list");
      this._render();
      return;
    }
    if (el.dataset.sel) {
      this._selected = el.dataset.sel;
      this.setAttribute("data-view", "detail");
      this._setUrl(this._selected);
      this._render();
      this._loadDetail(this._selected, false);
      window.scrollTo(0, 0);
      return;
    }
    const act = el.dataset.act;
    if (act === "back") {
      this._back();
    } else if (act === "sday") {
      if (!el.disabled) this._solarGo(el.dataset.day);
    } else if (act === "refresh" || act === "snooze" || act === "mark_normal" || act === "cleaned") {
      this._action(this._selected, act, el.dataset.key);
    }
  }

  _back() {
    this.setAttribute("data-view", "list");
    this._setUrl("");
    this._render();
  }

  _setUrl(id) {
    const base = (this._panel && this._panel.url_path) || "wattwatch";
    try {
      history.replaceState(history.state, "", `/${base}${id ? `/${id}` : ""}`);
    } catch (e) {
      /* preview */
    }
  }

  _tipShow(ev, sticky) {
    const t = ev.target;
    if (!t || !t.classList || !t.classList.contains("hit")) return;
    const plot = t.closest(".plot");
    if (!plot) return;
    this._tipHide(null, true);
    const n = Number(plot.dataset.n);
    const i = Number(t.dataset.i);
    const tip = document.createElement("div");
    tip.className = "tip";
    tip.textContent = t.dataset.tip;
    const pw = plot.clientWidth;
    let left = ((i + 0.5) / n) * pw;
    tip.style.left = `${left}px`;
    tip.style.top = `0px`;
    plot.appendChild(tip);
    const half = tip.offsetWidth / 2;
    left = Math.min(Math.max(left, half), pw - half);
    tip.style.left = `${left}px`;
    t.classList.add("on");
    this._tip = { el: tip, hit: t, sticky };
  }

  _tipHide(ev, force) {
    if (!this._tip) return;
    if (!force && ev && ev.target !== this._tip.hit) return;
    if (!force && this._tip.sticky && ev && ev.pointerType !== "mouse") return;
    this._tip.el.remove();
    this._tip.hit.classList.remove("on");
    this._tip = null;
  }
}

if (!customElements.get("wattwatch-panel")) customElements.define("wattwatch-panel", WattWatchPanel);
console.info(`%c WATTWATCH PANEL %c ${WWP_VERSION} `, "color:#fff;background:#03a9f4;font-weight:700", "");
