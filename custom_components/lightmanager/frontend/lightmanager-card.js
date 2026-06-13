/**
 * Light Manager custom Lovelace card (Article XII, FR-058..063, FR-067).
 *
 * Vanilla JS, no build step. Auto-registered as a frontend resource by the
 * integration. Renders an area's mode, status icons (motion/occupancy/lux),
 * a timer progress bar and a settings popup exposing the runtime number
 * entities + the "set lux threshold" button. Localised EN/IT/FR/ES/DE with an
 * English fallback.
 */

const T = {
  en: {
    idle: "Idle", active: "Automatic", warning: "Warning", temp_override: "Manual",
    perm_override: "Override", suspended: "Suspended",
    motion: "Motion", occupancy: "Occupancy", lux: "Brightness",
    settings: "Settings", set_lux: "Set lux threshold from sensor",
    unavailable: "Unavailable", close: "Close", not_found: "Entity not found",
  },
  it: {
    idle: "Inattivo", active: "Automatico", warning: "Avviso", temp_override: "Manuale",
    perm_override: "Override", suspended: "Sospeso",
    motion: "Movimento", occupancy: "Presenza", lux: "Luminosità",
    settings: "Impostazioni", set_lux: "Imposta soglia lux dal sensore",
    unavailable: "Non disponibile", close: "Chiudi", not_found: "Entità non trovata",
  },
  fr: {
    idle: "Inactif", active: "Automatique", warning: "Avertissement", temp_override: "Manuel",
    perm_override: "Dérogation", suspended: "Suspendu",
    motion: "Mouvement", occupancy: "Présence", lux: "Luminosité",
    settings: "Paramètres", set_lux: "Définir le seuil lux depuis le capteur",
    unavailable: "Indisponible", close: "Fermer", not_found: "Entité introuvable",
  },
  es: {
    idle: "Inactivo", active: "Automático", warning: "Aviso", temp_override: "Manual",
    perm_override: "Anulación", suspended: "Suspendido",
    motion: "Movimiento", occupancy: "Presencia", lux: "Brillo",
    settings: "Ajustes", set_lux: "Establecer umbral de lux desde el sensor",
    unavailable: "No disponible", close: "Cerrar", not_found: "Entidad no encontrada",
  },
  de: {
    idle: "Inaktiv", active: "Automatisch", warning: "Warnung", temp_override: "Manuell",
    perm_override: "Übersteuerung", suspended: "Ausgesetzt",
    motion: "Bewegung", occupancy: "Anwesenheit", lux: "Helligkeit",
    settings: "Einstellungen", set_lux: "Lux-Schwelle vom Sensor setzen",
    unavailable: "Nicht verfügbar", close: "Schließen", not_found: "Entität nicht gefunden",
  },
};

class LightManagerCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._config = null;
    this._showSettings = false;
  }

  // Validate config; throw on missing entity (Article XII).
  setConfig(config) {
    if (!config || !config.entity) {
      throw new Error("lightmanager-card: 'entity' (the area controller light) is required");
    }
    this._config = {
      entity: config.entity,
      icon_main: config.icon_main || "mdi:lightbulb",
      icon_soft: config.icon_soft || "mdi:weather-night",
    };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return 3;
  }

  _t(key) {
    const lang = (this._hass && this._hass.locale && this._hass.locale.language) || "en";
    const dict = T[lang] || T.en;
    return dict[key] !== undefined ? dict[key] : T.en[key];
  }

  // Resolve the area's state sensor (the one carrying card attributes).
  _stateSensor() {
    if (!this._hass) return null;
    const ent = this._hass.entities && this._hass.entities[this._config.entity];
    const deviceId = ent && ent.device_id;
    if (!deviceId) return null;
    for (const [entityId, e] of Object.entries(this._hass.entities)) {
      if (e.device_id === deviceId && entityId.startsWith("sensor.")) {
        const st = this._hass.states[entityId];
        if (st && st.attributes && st.attributes.motion_entities !== undefined) return st;
      }
    }
    return null;
  }

  _deviceEntities(domain) {
    if (!this._hass) return [];
    const ent = this._hass.entities && this._hass.entities[this._config.entity];
    const deviceId = ent && ent.device_id;
    if (!deviceId) return [];
    return Object.keys(this._hass.entities).filter(
      (id) => this._hass.entities[id].device_id === deviceId && id.startsWith(domain + ".")
    );
  }

  _moreInfo(entityId) {
    if (!entityId) return;
    const ev = new Event("hass-more-info", { bubbles: true, composed: true });
    ev.detail = { entityId };
    this.dispatchEvent(ev);
  }

  _setNumber(entityId, value) {
    this._hass.callService("number", "set_value", { entity_id: entityId, value: Number(value) });
  }

  _pressButton(entityId) {
    this._hass.callService("button", "press", { entity_id: entityId });
  }

  _render() {
    if (!this.shadowRoot || !this._config) return;
    if (!this._hass) {
      this.shadowRoot.innerHTML = this._style() + `<ha-card><div class="msg">…</div></ha-card>`;
      return;
    }
    const controller = this._hass.states[this._config.entity];
    if (!controller) {
      this.shadowRoot.innerHTML =
        this._style() + `<ha-card><div class="msg">${this._t("not_found")}</div></ha-card>`;
      return;
    }
    const sensor = this._stateSensor();
    const a = (sensor && sensor.attributes) || {};
    const stateVal = sensor ? sensor.state : "idle";
    const profile = a.profile || "normal";
    const icon = profile === "soft" ? this._config.icon_soft : this._config.icon_main;
    const areaName = a.area_name || (controller.attributes.friendly_name || "");

    const luxState = a.lux !== undefined ? "active" : "unavailable";
    const motionCls = this._iconClass(a.motion);
    const occCls = this._iconClass(a.occupancy);
    const luxCls = luxState;

    this.shadowRoot.innerHTML =
      this._style() +
      `
      <ha-card>
        <div class="header">
          <div class="mode mode-${stateVal}">${this._t(stateVal)}</div>
          <button class="cfg" aria-label="${this._t("settings")}" title="${this._t("settings")}">
            <ha-icon icon="mdi:cog"></ha-icon>
          </button>
        </div>
        <div class="center">
          <ha-icon class="profile-icon" icon="${icon}"></ha-icon>
          <div class="name">${areaName}</div>
        </div>
        <div class="status">
          <button class="stat ${motionCls}" data-src="motion" aria-label="${this._t("motion")}">
            <ha-icon icon="mdi:motion-sensor"></ha-icon><span>${this._t("motion")}</span>
          </button>
          <button class="stat ${occCls}" data-src="occupancy" aria-label="${this._t("occupancy")}">
            <ha-icon icon="mdi:account-group"></ha-icon><span>${this._t("occupancy")}</span>
          </button>
          <button class="stat ${luxCls}" data-src="lux" aria-label="${this._t("lux")}">
            <ha-icon icon="mdi:brightness-5"></ha-icon>
            <span>${a.lux !== undefined ? a.lux + " lx" : this._t("unavailable")}</span>
          </button>
        </div>
        <div class="timerbar ${a.timer_active ? "on" : "off"}" role="progressbar">
          <ha-icon icon="mdi:timer-outline"></ha-icon>
          <div class="track"><div class="fill"></div></div>
        </div>
        ${this._showSettings ? this._settingsHtml() : ""}
      </ha-card>`;

    // Wire interactions (keyboard-operable buttons, FR-067).
    this.shadowRoot.querySelector(".cfg").onclick = () => {
      this._showSettings = !this._showSettings;
      this._render();
    };
    this.shadowRoot.querySelectorAll(".stat").forEach((el) => {
      el.onclick = () => {
        const src = el.getAttribute("data-src");
        let target = null;
        if (src === "motion") target = (a.motion_entities || [])[0];
        else if (src === "occupancy") target = a.occupancy_entity;
        else if (src === "lux") target = a.lux_entity;
        this._moreInfo(target);
      };
    });
    if (this._showSettings) this._wireSettings();
  }

  _iconClass(active) {
    return active ? "active" : "inactive";
  }

  _settingsHtml() {
    const numbers = this._deviceEntities("number");
    const buttons = this._deviceEntities("button");
    const rows = numbers
      .map((id) => {
        const st = this._hass.states[id];
        if (!st) return "";
        const name = st.attributes.friendly_name || id;
        const min = st.attributes.min !== undefined ? st.attributes.min : 0;
        const max = st.attributes.max !== undefined ? st.attributes.max : 100;
        const step = st.attributes.step || 1;
        return `
          <label class="row">
            <span>${name}</span>
            <input type="number" data-num="${id}" value="${st.state}"
                   min="${min}" max="${max}" step="${step}" />
          </label>`;
      })
      .join("");
    const btnRows = buttons
      .map(
        (id) =>
          `<button class="action" data-btn="${id}">${this._t("set_lux")}</button>`
      )
      .join("");
    return `
      <div class="settings">
        <div class="settings-head">
          <strong>${this._t("settings")}</strong>
          <button class="close" aria-label="${this._t("close")}">✕</button>
        </div>
        ${rows}
        ${btnRows}
      </div>`;
  }

  _wireSettings() {
    this.shadowRoot.querySelector(".close").onclick = () => {
      this._showSettings = false;
      this._render();
    };
    this.shadowRoot.querySelectorAll("input[data-num]").forEach((el) => {
      el.onchange = () => this._setNumber(el.getAttribute("data-num"), el.value);
    });
    this.shadowRoot.querySelectorAll("button[data-btn]").forEach((el) => {
      el.onclick = () => this._pressButton(el.getAttribute("data-btn"));
    });
  }

  _style() {
    return `
      <style>
        ha-card { padding: 16px; }
        .header { display: flex; justify-content: space-between; align-items: center; }
        .mode {
          font-weight: 600; padding: 2px 10px; border-radius: 12px;
          background: var(--secondary-background-color); color: var(--primary-text-color);
        }
        .mode-active { background: var(--success-color, #43a047); color: #fff; }
        .mode-warning { background: var(--warning-color, #ffa600); color: #000; }
        .mode-temp_override, .mode-perm_override { background: var(--primary-color); color: #fff; }
        .mode-suspended { background: var(--disabled-text-color); color: #fff; }
        .cfg { background: none; border: none; cursor: pointer; color: var(--primary-text-color); }
        .center { text-align: center; padding: 12px 0; }
        .profile-icon { --mdc-icon-size: 56px; color: var(--primary-color); }
        .name { font-size: 1.1em; font-weight: 500; margin-top: 4px; }
        .status { display: flex; justify-content: space-around; margin-top: 8px; }
        .stat {
          display: flex; flex-direction: column; align-items: center; gap: 2px;
          background: none; border: none; cursor: pointer; font: inherit;
        }
        .stat span { font-size: 0.75em; }
        .stat.active { color: var(--primary-color); opacity: 1; }
        .stat.inactive { color: var(--disabled-text-color); opacity: 0.6; }
        .stat.unavailable { color: var(--error-color, #db4437); opacity: 0.5; font-style: italic; }
        .timerbar { display: flex; align-items: center; gap: 8px; margin-top: 12px; }
        .timerbar.off { visibility: hidden; }
        .timerbar .track { flex: 1; height: 6px; background: var(--divider-color); border-radius: 3px; overflow: hidden; }
        .timerbar .fill { height: 100%; width: 100%; background: var(--primary-color);
          animation: shrink 2s linear infinite; }
        @keyframes shrink { from { transform: translateX(0); } to { transform: translateX(-100%); } }
        .settings { margin-top: 12px; border-top: 1px solid var(--divider-color); padding-top: 8px; }
        .settings-head { display: flex; justify-content: space-between; align-items: center; }
        .close { background: none; border: none; cursor: pointer; font-size: 1em; color: var(--primary-text-color); }
        .row { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 4px 0; }
        .row input { width: 90px; }
        .action { margin-top: 8px; width: 100%; padding: 8px; cursor: pointer;
          background: var(--primary-color); color: #fff; border: none; border-radius: 8px; }
        .msg { text-align: center; color: var(--secondary-text-color); padding: 16px; }
      </style>`;
  }
}

customElements.define("lightmanager-card", LightManagerCard);
window.customCards = window.customCards || [];
window.customCards.push({
  type: "lightmanager-card",
  name: "Light Manager Card",
  description: "Area lighting automation status & controls",
});
