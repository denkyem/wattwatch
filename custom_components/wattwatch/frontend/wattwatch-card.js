/* WattWatch card: one verdict line, active alerts, then one compact row per monitor. */
const WW_VERSION = "0.7.0";

const T = {
  en: {
    all_ok: "All normal",
    attention: { one: "1 thing out of the ordinary", other: "{n} things out of the ordinary" },
    learning_all: "Still learning",
    monitors: { one: "1 monitor", other: "{n} monitors" },
    learning: "learning {p}%", paused: "paused", no_data: "no data",
    off: "off", running: "on for {m} min", of_typical: "typical {m}",
    normal_btn: "It's normal", snooze_btn: "Snooze 24h", snoozed: "snoozed",
    none: "No monitors yet. Add one in Settings → Devices & services → WattWatch.",
    tip_today: "Today until {h}h: {a} kWh, normal {e} kWh", tip_base: "Base load {b} W, normal {n} W",
    tip_cycle: "Typical cycle {t} min, warns after {l} min",
    tip_holiday: "On holiday: only the safety alerts",
    tip_solar: "Efficiency {r}% (clean {c}%)", tip_soiling: "Soiling {s}%",
  },
  pt: {
    all_ok: "Tudo normal",
    attention: { one: "1 coisa fora do normal", other: "{n} coisas fora do normal" },
    learning_all: "Ainda a aprender",
    monitors: { one: "1 monitor", other: "{n} monitores" },
    learning: "a aprender {p}%", paused: "em pausa", no_data: "sem dados",
    off: "desligado", running: "ligado há {m} min", of_typical: "típico {m}",
    normal_btn: "É normal", snooze_btn: "Silenciar 24h", snoozed: "silenciado",
    none: "Ainda não há monitores. Adiciona um em Definições → Dispositivos e serviços → WattWatch.",
    tip_today: "Hoje até às {h}h: {a} kWh, normal {e} kWh", tip_base: "Consumo de base {b} W, normal {n} W",
    tip_cycle: "Ciclo típico {t} min, avisa ao fim de {l} min",
    tip_holiday: "De férias: só os alertas de segurança",
    tip_solar: "Eficiência {r}% (limpos {c}%)", tip_soiling: "Sujidade {s}%",
  },
};

function iconFor(a) {
  const n = String(a.monitor || "").toLowerCase();
  if (a.kind === "solar") return "mdi:solar-panel";
  if (a.kind === "total") return /duplex|apart|flat|sót|sot/.test(n) ? "mdi:home-city-outline" : "mdi:home-lightning-bolt-outline";
  if (/arca|freez|congel/.test(n)) return "mdi:fridge-industrial-outline";
  if (/frig|fridge/.test(n)) return "mdi:fridge-outline";
  if (/termo|boiler|water|cilindro/.test(n)) return "mdi:water-boiler";
  if (/loi[cç]a|dish/.test(n)) return "mdi:dishwasher";
  if (/roupa|wash|lavar/.test(n)) return "mdi:washing-machine";
  if (/aquec|heat|radi/.test(n)) return "mdi:radiator";
  if (/forno|oven/.test(n)) return "mdi:stove";
  if (a.kind === "always_on") return "mdi:power-plug-outline";
  return "mdi:sine-wave";
}

class WattWatchCard extends HTMLElement {
  setConfig(config) {
    this._config = config || {};
    this._sig = null;
  }

  static getStubConfig() {
    return {};
  }

  getCardSize() {
    return 2 + Math.ceil(this._monitors().length / 2);
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  set hass(hass) {
    this._hass = hass;
    const sig = this._monitors().map((id) => hass.states[id] && hass.states[id].last_updated).join("|") + hass.language;
    if (sig === this._sig) return;
    this._sig = sig;
    this._render();
  }

  _lang() {
    return (this._hass && this._hass.language || "en").startsWith("pt") ? "pt" : "en";
  }

  _t(key, vars = {}) {
    let s = T[this._lang()][key] ?? T.en[key] ?? key;
    if (typeof s === "object") s = vars.n === 1 ? s.one : s.other;
    for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, v);
    return s;
  }

  _monitors() {
    if (!this._hass) return [];
    if (Array.isArray(this._config.entities) && this._config.entities.length) {
      return this._config.entities.filter((id) => this._hass.states[id]);
    }
    const order = { total: 0, solar: 1, always_on: 2, cycles: 3 };
    return Object.keys(this._hass.states)
      .filter((id) => id.startsWith("sensor.") && this._hass.states[id].attributes.wattwatch === true)
      .sort((a, b) => {
        const sa = this._hass.states[a].attributes, sb = this._hass.states[b].attributes;
        return (order[sa.kind] ?? 4) - (order[sb.kind] ?? 4) || String(sa.monitor).localeCompare(String(sb.monitor));
      });
  }

  _num(v, d = 1) {
    if (v === null || v === undefined || isNaN(v)) return "–";
    return new Intl.NumberFormat(this._hass.language, { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
  }

  _esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  /* Bar: normal sits at 40% of the track, so above-normal has room to show. */
  _bar(ratio, tone) {
    const w = Math.max(2, Math.min(100, ratio * 40));
    return `<div class="track"><div class="fill ${tone}" style="width:${w}%"></div><div class="tick"></div></div>`;
  }

  _row(id) {
    const st = this._hass.states[id];
    const a = st.attributes;
    const status = st.state;
    const alert = status === "anomaly";
    let bar = "";
    let value = "";
    const tip = [];

    if (a.kind === "solar") {
      const sol = a.solar || {};
      if (sol.ratio_now !== null && sol.ratio_now !== undefined) {
        const dirty = sol.recommend_cleaning;
        const fault = sol.status === "fault";
        value = `<span class="dev ${fault ? "bad" : dirty ? "warn" : ""}">${this._num(sol.ratio_now, 0)}%</span>`;
        tip.push(this._t("tip_solar", { r: this._num(sol.ratio_now, 0), c: this._num(sol.ratio_clean, 0) }));
        if (sol.soiling_pct !== null && sol.soiling_pct !== undefined) tip.push(this._t("tip_soiling", { s: this._num(sol.soiling_pct, 1) }));
      }
    } else if (a.kind === "cycles") {
      const now = a.current_cycle_minutes;
      const typical = a.cycle_typical_minutes;
      if (now !== null && now !== undefined) {
        const late = a.cycle_limit_minutes && typical && now > (a.cycle_limit_minutes + typical) / 2;
        bar = this._bar(typical ? now / typical : 0, late ? "warn" : "on");
        value = `${this._num(now, 0)} min`;
      } else {
        value = `<span class="quiet">${this._t("off")}</span>`;
      }
      if (typical) tip.push(this._t("tip_cycle", { t: this._num(typical, 0), l: this._num(a.cycle_limit_minutes, 0) }));
    } else if (a.actual_so_far !== null && a.actual_so_far !== undefined && a.expected_so_far) {
      const ratio = a.actual_so_far / a.expected_so_far;
      const tone = ratio > 1.5 ? "bad" : ratio > 1.25 ? "warn" : "";
      bar = this._bar(ratio, tone);
      const dev = a.deviation_pct ?? 0;
      const sign = dev > 0.5 ? "+" : dev < -0.5 ? "−" : "";
      value = `<span class="dev ${tone}">${sign}${this._num(Math.abs(dev), 0)}%</span>`;
      tip.push(this._t("tip_today", { h: a.until_hour, a: this._num(a.actual_so_far), e: this._num(a.expected_so_far) }));
      if (a.base_load_w !== null && a.base_load_w !== undefined) {
        tip.push(this._t("tip_base", { b: this._num(a.base_load_w, 0), n: this._num(a.base_load_normal_w, 0) }));
      }
    }
    if (status === "holiday" || a.on_holiday) tip.push(this._t("tip_holiday"));
    if (status === "learning" || status === "paused" || status === "no_data") {
      bar = "";
      value = `<span class="quiet">${status === "learning" ? this._t("learning", { p: a.confidence ?? 0 }) : this._t(status)}</span>`;
    }

    return `
      <button class="row ${alert ? "alerting" : ""}" data-more="${id}" title="${this._esc(tip.join("\n"))}">
        <ha-icon icon="${iconFor(a)}"></ha-icon>
        <span class="name">${this._esc(a.monitor || a.friendly_name)}</span>
        <span class="barcell">${bar}</span>
        <span class="value">${value}</span>
      </button>`;
  }

  _grouped(ids) {
    let last = null;
    return ids
      .map((id) => {
        const kind = this._hass.states[id].attributes.kind;
        const gap = last !== null && kind !== last ? '<div class="gap"></div>' : "";
        last = kind;
        return gap + this._row(id);
      })
      .join("");
  }

  _alerts(ids) {
    const items = [];
    for (const id of ids) {
      const a = this._hass.states[id].attributes;
      for (const m of a.messages || []) items.push({ id, a, m });
    }
    if (!items.length) return "";
    return `<div class="alerts">${items
      .map(
        ({ id, a, m }) => `
        <div class="alert">
          <div class="who"><ha-icon icon="${iconFor(a)}"></ha-icon>${this._esc(a.monitor)}${
            a.snoozed_until ? `<span class="snz">${this._t("snoozed")}</span>` : ""
          }</div>
          <div class="msg">${this._esc(m)}</div>
          <div class="actions">
            <button class="act primary" data-act="mark_normal" data-id="${id}">${this._t("normal_btn")}</button>
            ${a.snoozed_until ? "" : `<button class="act" data-act="snooze" data-id="${id}">${this._t("snooze_btn")}</button>`}
          </div>
        </div>`
      )
      .join("")}</div>`;
  }

  _render() {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const ids = this._monitors();
    const states = ids.map((id) => this._hass.states[id].state);
    const anomalies = ids.reduce((n, id) => n + (this._hass.states[id].attributes.messages || []).length, 0);
    const watching = states.filter((s) => s === "monitoring" || s === "anomaly" || s === "holiday").length;
    let verdict, vtone;
    if (anomalies) {
      verdict = this._t("attention", { n: anomalies });
      vtone = "bad";
    } else if (ids.length && !watching) {
      verdict = this._t("learning_all");
      vtone = "info";
    } else {
      verdict = this._t("all_ok");
      vtone = "ok";
    }

    this.shadowRoot.innerHTML = `
      <style>
        :host { --ww-ok: var(--success-color, #43a047); --ww-warn: var(--warning-color, #ffa600);
                --ww-bad: var(--error-color, #db4437); --ww-info: var(--info-color, #039be5);
                --ww-track: var(--secondary-background-color, rgba(127,127,127,.15)); }
        ha-card { padding: 14px 0 8px; overflow: hidden; }
        .verdict { display: flex; align-items: baseline; gap: 10px; padding: 0 16px 10px; }
        .verdict .dot { width: 10px; height: 10px; border-radius: 50%; flex: none; align-self: center; }
        .verdict .dot.ok { background: var(--ww-ok); }
        .verdict .dot.bad { background: var(--ww-bad); }
        .verdict .dot.info { background: var(--ww-info); }
        .verdict .text { font-size: 1.15rem; font-weight: 500; color: var(--primary-text-color); }
        .verdict .count { margin-left: auto; font-size: .85rem; color: var(--secondary-text-color); }

        .alerts { padding: 0 12px 8px; display: grid; gap: 8px; }
        .alert { border-radius: 10px; padding: 10px 12px; background: color-mix(in srgb, var(--ww-bad) 9%, transparent);
                 border: 1px solid color-mix(in srgb, var(--ww-bad) 30%, transparent); }
        .who { display: flex; align-items: center; gap: 6px; font-weight: 500; font-size: .9rem; color: var(--primary-text-color); }
        .who ha-icon { --mdc-icon-size: 18px; color: var(--ww-bad); }
        .snz { margin-left: auto; font-weight: 400; font-size: .8rem; color: var(--secondary-text-color); }
        .msg { margin-top: 4px; font-size: .88rem; line-height: 1.4; color: var(--primary-text-color); }
        .actions { display: flex; gap: 6px; margin-top: 8px; }
        .act { font: inherit; font-size: .82rem; padding: 5px 12px; border-radius: 14px; cursor: pointer;
               border: 1px solid var(--divider-color); background: transparent; color: var(--primary-text-color); }
        .act.primary { border-color: transparent; background: var(--primary-color); color: var(--text-primary-color, #fff); }
        .act:focus-visible, .row:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; }

        .rows { display: grid; }
        .gap { height: 6px; }
        .row { all: unset; box-sizing: border-box; display: grid; cursor: pointer; align-items: center; min-height: 34px;
               grid-template-columns: 20px minmax(0, 1fr) minmax(60px, 34%) 84px; column-gap: 10px; padding: 3px 16px; }
        .row:hover { background: color-mix(in srgb, var(--primary-text-color) 4%, transparent); }
        .row ha-icon { --mdc-icon-size: 20px; color: var(--secondary-text-color); }
        .row.alerting ha-icon, .row.alerting .name { color: var(--ww-bad); }
        .name { font-size: .92rem; color: var(--primary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .track { position: relative; height: 4px; border-radius: 2px; background: var(--ww-track); }
        .fill { position: absolute; inset: 0 auto 0 0; border-radius: 2px; background: var(--secondary-text-color); opacity: .5; }
        .fill.on { background: var(--primary-color); opacity: .85; }
        .fill.warn { background: var(--ww-warn); opacity: 1; }
        .fill.bad { background: var(--ww-bad); opacity: 1; }
        .tick { position: absolute; left: 40%; top: -3px; bottom: -3px; width: 2px; border-radius: 1px;
                background: var(--primary-text-color); opacity: .3; }
        .value { justify-self: end; font-size: .86rem; font-variant-numeric: tabular-nums; color: var(--primary-text-color); white-space: nowrap; }
        .dev.warn { color: var(--ww-warn); font-weight: 500; }
        .dev.bad { color: var(--ww-bad); font-weight: 500; }
        .quiet { color: var(--secondary-text-color); font-size: .8rem; }
        .empty { padding: 4px 16px 10px; color: var(--secondary-text-color); font-size: .9rem; }
      </style>
      <ha-card>
        ${this._config.title ? `<div class="verdict"><span class="text">${this._esc(this._config.title)}</span></div>` : ""}
        <div class="verdict">
          <span class="dot ${vtone}"></span>
          <span class="text">${verdict}</span>
          <span class="count">${this._t("monitors", { n: ids.length })}</span>
        </div>
        ${this._alerts(ids)}
        ${ids.length ? `<div class="rows">${this._grouped(ids)}</div>` : `<div class="empty">${this._t("none")}</div>`}
      </ha-card>`;

    this.shadowRoot.querySelectorAll("button[data-act]").forEach((b) =>
      b.addEventListener("click", (ev) => {
        ev.stopPropagation();
        this._hass.callService("wattwatch", b.dataset.act, { entity_id: b.dataset.id });
      })
    );
    this.shadowRoot.querySelectorAll("[data-more]").forEach((el) =>
      el.addEventListener("click", () => {
        const e = new Event("hass-more-info", { bubbles: true, composed: true });
        e.detail = { entityId: el.dataset.more };
        this.dispatchEvent(e);
      })
    );
  }
}

if (!customElements.get("wattwatch-card")) {
  customElements.define("wattwatch-card", WattWatchCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "wattwatch-card",
    name: "WattWatch",
    description: "Is everything normal? One line per energy monitor, with alerts on top.",
    preview: true,
  });
  console.info(`%c WATTWATCH-CARD %c ${WW_VERSION} `, "background:#43a047;color:#fff", "");
}
