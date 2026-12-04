/* WattWatch card — shows every WattWatch monitor (or the ones you list). */
const WW_VERSION = "0.3.0";

const T = {
  en: {
    title: "WattWatch",
    learning: "Learning", monitoring: "Watching", anomaly: "Anomaly", paused: "Paused", no_data: "No data",
    confidence: "confidence", today: "Today until {h}h", normal: "normal", base: "Base load (night)",
    cycle_now: "Running for {m} min", cycle_idle: "Off", typical: "typical cycle {m} min",
    limit: "warns after {m} min", normal_btn: "It's normal", snooze_btn: "Snooze 24h", snoozed: "Snoozed until {t}",
    none: "No WattWatch monitors yet. Add one in Settings → Devices & services.",
    learned: "Learned:", tol: "more tolerant", base_from: "base load since {d}", accept: "cycles up to {m} min are fine",
  },
  pt: {
    title: "WattWatch",
    learning: "A aprender", monitoring: "A vigiar", anomaly: "Anomalia", paused: "Em pausa", no_data: "Sem dados",
    confidence: "confiança", today: "Hoje até às {h}h", normal: "normal", base: "Consumo de base (noite)",
    cycle_now: "Ligado há {m} min", cycle_idle: "Desligado", typical: "ciclo típico {m} min",
    limit: "avisa ao fim de {m} min", normal_btn: "É normal", snooze_btn: "Silenciar 24h", snoozed: "Silenciado até às {t}",
    none: "Ainda não há monitores WattWatch. Adiciona um em Definições → Dispositivos e serviços.",
    learned: "Aprendido:", tol: "mais tolerante", base_from: "consumo de base desde {d}", accept: "ciclos até {m} min são normais",
  },
};

const STATUS_COLOR = {
  learning: "var(--info-color, #039be5)",
  monitoring: "var(--success-color, #43a047)",
  anomaly: "var(--error-color, #db4437)",
  paused: "var(--disabled-text-color, #9e9e9e)",
  no_data: "var(--warning-color, #ffa600)",
};

class WattWatchCard extends HTMLElement {
  setConfig(config) {
    this._config = config || {};
    this._sig = null;
  }

  static getStubConfig() {
    return {};
  }

  getCardSize() {
    return 1 + 3 * this._monitors().length;
  }

  set hass(hass) {
    this._hass = hass;
    const sig = this._monitors()
      .map((id) => hass.states[id] && hass.states[id].last_updated)
      .join("|") + hass.language;
    if (sig === this._sig) return;
    this._sig = sig;
    this._render();
  }

  _t(key, vars = {}) {
    const lang = (this._hass && this._hass.language || "en").startsWith("pt") ? "pt" : "en";
    let s = (T[lang][key] || T.en[key] || key);
    for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, v);
    return s;
  }

  _monitors() {
    if (!this._hass) return [];
    if (Array.isArray(this._config.entities) && this._config.entities.length) {
      return this._config.entities.filter((id) => this._hass.states[id]);
    }
    return Object.keys(this._hass.states)
      .filter((id) => id.startsWith("sensor.") && this._hass.states[id].attributes.wattwatch === true)
      .sort((a, b) => {
        const order = { total: 0, always_on: 1, cycles: 2 };
        const sa = this._hass.states[a].attributes, sb = this._hass.states[b].attributes;
        return (order[sa.kind] ?? 3) - (order[sb.kind] ?? 3) || String(sa.monitor).localeCompare(String(sb.monitor));
      });
  }

  _num(v, d = 1) {
    if (v === null || v === undefined || isNaN(v)) return "–";
    return new Intl.NumberFormat(this._hass.language, { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
  }

  _esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  _monitorHtml(id) {
    const st = this._hass.states[id];
    const a = st.attributes;
    const status = st.state;
    const color = STATUS_COLOR[status] || STATUS_COLOR.no_data;
    let body = "";

    if (a.kind !== "cycles" && a.actual_so_far !== null && a.actual_so_far !== undefined && a.until_hour) {
      const exp = a.expected_so_far || 0;
      const ratio = exp > 0 ? a.actual_so_far / exp : 0;
      const width = Math.min(100, (ratio / 2) * 100);
      const barColor = ratio > 1.5 ? "var(--error-color, #db4437)" : ratio > 1.15 ? "var(--warning-color, #ffa600)" : "var(--success-color, #43a047)";
      body += `
        <div class="line"><span>${this._t("today", { h: a.until_hour })}</span>
          <span><b>${this._num(a.actual_so_far)} kWh</b> · ${this._t("normal")} ${this._num(exp)}</span></div>
        <div class="bar"><div class="fill" style="width:${width}%;background:${barColor}"></div><div class="mark"></div></div>`;
    }
    if (a.kind !== "cycles" && a.base_load_w !== null && a.base_load_w !== undefined) {
      body += `<div class="line"><span>${this._t("base")}</span>
        <span><b>${this._num(a.base_load_w, 0)} W</b> · ${this._t("normal")} ${this._num(a.base_load_normal_w, 0)} W</span></div>`;
    }
    if (a.kind === "cycles") {
      const now = a.current_cycle_minutes;
      const left = now !== null && now !== undefined ? this._t("cycle_now", { m: this._num(now, 0) }) : this._t("cycle_idle");
      const right = [
        a.cycle_typical_minutes ? this._t("typical", { m: this._num(a.cycle_typical_minutes, 0) }) : null,
        a.cycle_limit_minutes ? this._t("limit", { m: this._num(a.cycle_limit_minutes, 0) }) : null,
      ].filter(Boolean).join(" · ");
      body += `<div class="line"><span><b>${left}</b></span><span>${right}</span></div>`;
    }

    const learned = [];
    if (a.tolerance && Object.keys(a.tolerance).length) learned.push(this._t("tol"));
    if (a.base_learned_from) learned.push(this._t("base_from", { d: a.base_learned_from }));
    if (a.cycle_accept_minutes) learned.push(this._t("accept", { m: this._num(a.cycle_accept_minutes, 0) }));
    if (learned.length) body += `<div class="learned">${this._t("learned")} ${learned.join(" · ")}</div>`;

    const messages = a.messages || [];
    if (messages.length) {
      body += `<div class="alert">${messages.map((m) => `<div>${this._esc(m)}</div>`).join("")}
        <div class="actions">
          <button data-act="mark_normal" data-id="${id}">${this._t("normal_btn")}</button>
          <button data-act="snooze" data-id="${id}" class="ghost">${this._t("snooze_btn")}</button>
        </div></div>`;
    }
    if (a.snoozed_until) {
      const t = new Date(a.snoozed_until).toLocaleTimeString(this._hass.language, { hour: "2-digit", minute: "2-digit" });
      body += `<div class="learned">🔕 ${this._t("snoozed", { t })}</div>`;
    }

    return `
      <div class="monitor">
        <div class="head">
          <span class="name" data-more="${id}">${this._esc(a.monitor || st.attributes.friendly_name)}</span>
          <span class="chip" style="background:${color}">${this._t(status)}</span>
        </div>
        <div class="conf">${a.confidence ?? "–"}% ${this._t("confidence")}</div>
        ${body}
      </div>`;
  }

  _render() {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const ids = this._monitors();
    const title = this._config.title ?? this._t("title");
    this.shadowRoot.innerHTML = `
      <style>
        ha-card { padding: 12px 16px 16px; }
        .title { font-size: 1.15rem; font-weight: 500; margin: 4px 0 8px; }
        .monitor { padding: 10px 0; border-top: 1px solid var(--divider-color, #e0e0e0); }
        .monitor:first-of-type { border-top: none; }
        .head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
        .name { font-weight: 500; cursor: pointer; }
        .chip { color: #fff; font-size: .75rem; padding: 2px 10px; border-radius: 12px; white-space: nowrap; }
        .conf, .learned { color: var(--secondary-text-color); font-size: .8rem; margin-top: 2px; }
        .line { display: flex; justify-content: space-between; gap: 8px; font-size: .9rem; margin-top: 6px; flex-wrap: wrap; }
        .line span:last-child { color: var(--secondary-text-color); }
        .line b { color: var(--primary-text-color); font-weight: 500; }
        .bar { position: relative; height: 6px; border-radius: 3px; background: var(--divider-color, #e0e0e0); margin-top: 4px; overflow: hidden; }
        .fill { height: 100%; border-radius: 3px; }
        .mark { position: absolute; left: 50%; top: 0; bottom: 0; width: 2px; background: var(--primary-text-color); opacity: .5; }
        .alert { margin-top: 8px; padding: 8px 10px; border-radius: 8px; font-size: .88rem;
                 background: color-mix(in srgb, var(--error-color, #db4437) 12%, transparent); }
        .alert > div + div { margin-top: 4px; }
        .actions { display: flex; gap: 8px; margin-top: 8px; flex-wrap: wrap; }
        button { font: inherit; font-size: .85rem; border: none; border-radius: 16px; padding: 6px 14px; cursor: pointer;
                 background: var(--primary-color); color: var(--text-primary-color, #fff); }
        button.ghost { background: transparent; color: var(--primary-color); border: 1px solid var(--primary-color); }
        .empty { color: var(--secondary-text-color); padding: 8px 0; }
      </style>
      <ha-card>
        ${title ? `<div class="title">${this._esc(title)}</div>` : ""}
        ${ids.length ? ids.map((id) => this._monitorHtml(id)).join("") : `<div class="empty">${this._t("none")}</div>`}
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
    description: "Energy monitors: today vs normal, base load, cycles and alerts.",
    preview: true,
  });
  console.info(`%c WATTWATCH-CARD %c ${WW_VERSION} `, "background:#43a047;color:#fff", "");
}
