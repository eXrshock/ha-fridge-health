/* Dashboard cards of the integration Fridge Health. */

const PLATFORM = "fridge_health";
const TYPE = "fridge-health-card";
const MINI_TYPE = "fridge-health-mini-card";
const DIALOG = "fridge-health-dialog";
// The scale starts this far below normal and ends this far above the warning
const SCALE_BELOW = 20;
const SCALE_ABOVE = 15;

const TEXTS = {
  en: {
    description: "Condition, energy use and temperatures of a fridge or freezer.",
    mini: "One row with the condition. Tap to open the full card.",
    close: "Close",
    device: "Appliance",
    title: "Name (optional)",
    missing: "Choose an appliance of the integration Fridge Health.",
    more: "more energy",
    less: "less energy",
    same: "as normal",
    learning: "Still learning",
    learning_until: "first comparison after {total} days",
    no_comparison: "No comparison possible",
    room: "Room too warm or too cold",
    unreachable: "Sensor not reachable",
    too_warm: "too warm",
    fridge_warm: "Fridge too warm",
    freezer_warm: "Freezer too warm",
    limit: "limit {value} °C",
    check: "Please check",
    check_sensor: "check sensor",
    learning_day: "Still learning, day {day} of {total}",
    preliminary: "Not final yet",
    normal: "normal",
    fridge: "Fridge",
    freezer: "Freezer",
    energy: "Energy today",
    energy_normal: "normal {value}/day",
    runtime: "Compressor today",
    running: "running now",
    idle: "off now",
    door_open: "Door open",
    door_long: "Door open too long",
    door_unknown: "Door unknown",
    door_closed: "Door closed",
    openings: "opened {count}× today",
    open_time: "open for {time} in total",
  },
  de: {
    description: "Zustand, Energie und Temperaturen eines Kühl- oder Gefriergeräts.",
    mini: "Eine Zeile mit dem Zustand. Antippen öffnet die große Karte.",
    close: "Schließen",
    device: "Gerät",
    title: "Name (optional)",
    missing: "Wähle ein Gerät der Integration Fridge Health aus.",
    more: "mehr Energie",
    less: "weniger Energie",
    same: "wie normal",
    learning: "Lernt noch",
    learning_until: "erster Vergleich nach {total} Tagen",
    no_comparison: "Kein Vergleich möglich",
    room: "Raum zu warm oder zu kalt",
    unreachable: "Sensor nicht erreichbar",
    too_warm: "zu warm",
    fridge_warm: "Kühlfach zu warm",
    freezer_warm: "Eisfach zu warm",
    limit: "Grenze {value} °C",
    check: "Bitte prüfen",
    check_sensor: "Sensor prüfen",
    learning_day: "Lernt noch, Tag {day} von {total}",
    preliminary: "Noch nicht endgültig",
    normal: "normal",
    fridge: "Kühlfach",
    freezer: "Eisfach",
    energy: "Energie heute",
    energy_normal: "normal {value}/Tag",
    runtime: "Kompressor heute",
    running: "läuft gerade",
    idle: "gerade aus",
    door_open: "Tür offen",
    door_long: "Tür zu lange offen",
    door_unknown: "Tür unbekannt",
    door_closed: "Tür zu",
    openings: "heute {count}× geöffnet",
    open_time: "insgesamt {time} offen",
  },
};

const COLORS = {
  learning: "var(--info-color, #039be5)",
  good: "var(--success-color, #43a047)",
  better: "var(--success-color, #43a047)",
  notice: "var(--warning-color, #ffa600)",
  warning: "var(--error-color, #db4437)",
};

// Keeps the line, so that the card has the same height in every state
const EMPTY = "&nbsp;";
const ALERT_COLOR = "var(--error-color, #db4437)";

// Texts of the messages, the most important one first
const ALERTS = {
  freezer_too_warm: "freezer_warm",
  fridge_too_warm: "fridge_warm",
  door_open_too_long: "door_long",
  sensor_unreachable: "unreachable",
};

const STYLE = `
  :host { display: block; height: 100%; }
  ha-card { box-sizing: border-box; height: 100%; padding: 16px; overflow: hidden; }
  button {
    all: unset; box-sizing: border-box; cursor: pointer; border-radius: 8px;
    -webkit-tap-highlight-color: transparent;
  }
  button:focus-visible { outline: 2px solid var(--primary-color); }
  .head { display: flex; align-items: center; gap: 12px; width: 100%; }
  .icon {
    position: relative; flex: none; width: 40px; height: 40px; border-radius: 50%;
    display: flex; align-items: center; justify-content: center; color: var(--tone);
    overflow: hidden;
  }
  .icon::before {
    content: ""; position: absolute; inset: 0; background: var(--tone); opacity: 0.2;
  }
  .text { flex: 1; min-width: 0; }
  .name { font-size: 16px; font-weight: 500; line-height: 1.4; }
  .small { font-size: 12px; line-height: 1.4; color: var(--secondary-text-color); }
  .state { font-size: 14px; line-height: 1.4; }
  .extra { text-align: right; flex: none; }
  .extra b, .value { font-size: 18px; font-weight: 500; line-height: 1.4; }
  .scale { position: relative; display: flex; gap: 2px; margin-top: 16px; }
  .scale i { height: 8px; }
  .scale i:first-child { border-radius: 4px 0 0 4px; }
  .scale i:nth-child(3) { border-radius: 0 4px 4px 0; }
  .scale u {
    position: absolute; top: -4px; width: 4px; height: 16px; border-radius: 2px;
    margin-left: -2px; background: var(--primary-text-color);
    box-shadow: 0 0 0 2px var(--ha-card-background, var(--card-background-color));
  }
  .ticks { position: relative; height: 17px; margin-top: 6px; }
  .ticks span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
  .progress {
    height: 8px; margin-top: 16px; border-radius: 4px; overflow: hidden;
    background: var(--divider-color);
  }
  .progress i { display: block; height: 100%; background: var(--tone); }
  ha-card.mini { container-type: inline-size; display: flex; min-height: 56px; padding: 0; }
  .mini .head { padding: 0 12px; border-radius: inherit; }
  .mini .name { font-size: 14px; }
  .mini .extra b { font-size: 14px; }
  @container (max-width: 260px) {
    .mini .extra { display: none; }
  }
  .grid {
    display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px;
    margin-top: 12px;
  }
  .tile { display: flex; flex-direction: column; position: relative; padding: 8px 12px; overflow: hidden; }
  .tile::before {
    content: ""; position: absolute; inset: 0; opacity: 0.05;
    background: var(--primary-text-color);
  }
  .tile > div { position: relative; }
  .name, .state, .small, .value, .door span {
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .ticks { overflow: visible; }
  .tile.alert::before { background: var(--alert); opacity: 0.2; }
  .tile.missing::before { background: var(--missing); opacity: 0.25; }
  .door.missing ha-icon { color: var(--missing); }
  .tile:last-child:nth-child(odd) { grid-column: 1 / -1; }
  .alert .small, .small.alert { color: var(--alert); }
  .door { width: 100%; display: flex; align-items: center; gap: 6px; margin-top: 12px; }
  .door .now { flex: 1; font-size: 14px; color: var(--primary-text-color); }
  .door .today { text-align: right; }
  .door.alert .now { color: var(--alert); }
  .door ha-icon { flex: none; --mdc-icon-size: 16px; }
`;

const escape = (text) =>
  String(text).replace(
    /[&<>"']/g,
    (char) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char],
  );

const fill = (text, values) => text.replace(/\{(\w+)\}/g, (_match, key) => values[key]);

const language = (hass) =>
  (hass?.locale?.language ?? hass?.language ?? navigator.language).split("-")[0];

const texts = (hass) => TEXTS[language(hass)] ?? TEXTS.en;

const isNumber = (value) =>
  value !== null && value !== undefined && value !== "" && Number.isFinite(Number(value));

class FridgeHealthCard extends HTMLElement {
  static getStubConfig(hass) {
    const entity = Object.values(hass.entities).find(
      (item) => item.platform === PLATFORM && item.device_id,
    );
    return { device: entity?.device_id ?? "" };
  }

  static getConfigForm() {
    const labels = texts(document.querySelector("home-assistant")?.hass);
    return {
      schema: [
        {
          name: "device",
          required: true,
          selector: { device: { filter: { integration: PLATFORM } } },
        },
        { name: "title", selector: { text: {} } },
      ],
      computeLabel: (schema) => labels[schema.name],
    };
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.shadowRoot.addEventListener("click", (event) => this._clicked(event));
  }

  _clicked(event) {
    const entityId = event.target.closest("[data-entity]")?.dataset.entity;
    if (entityId) {
      this.dispatchEvent(
        new CustomEvent("hass-more-info", {
          bubbles: true,
          composed: true,
          detail: { entityId },
        }),
      );
    }
  }

  setConfig(config) {
    if (config.device !== undefined && typeof config.device !== "string") {
      throw new Error("device must be the ID of a device");
    }
    this._config = config;
    this._html = undefined;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return 6;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 9 };
  }

  _render() {
    if (!this._hass || !this._config) return;
    const html = this._content();
    if (html === this._html) return;
    this._html = html;
    // Keep the keyboard focus when a value changes
    const focused = this.shadowRoot.activeElement?.dataset.entity;
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>${html}`;
    if (focused) {
      this.shadowRoot.querySelector(`[data-entity="${CSS.escape(focused)}"]`)?.focus();
    }
  }

  /* What both cards show, or null if the appliance does not exist. */
  _summary() {
    const hass = this._hass;
    const text = texts(hass);
    const states = {};
    for (const item of Object.values(hass.entities)) {
      if (item.platform === PLATFORM && item.device_id === this._config.device) {
        states[item.translation_key] = hass.states[item.entity_id];
      }
    }
    const condition = states.condition;
    if (!condition) return null;

    const show = (state) => escape(hass.formatEntityState(state));
    const details = condition.attributes;
    const usable = Object.hasOwn(COLORS, condition.state);
    const alert = Object.keys(ALERTS).find((key) => states[key]?.state === "on");
    const tone = alert
      ? alert === "sensor_unreachable" && condition.state !== "warning"
        ? COLORS.notice
        : ALERT_COLOR
      : (COLORS[condition.state] ?? "var(--secondary-text-color)");
    const device = hass.devices[this._config.device];
    const name =
      this._config.title || device?.name_by_user || device?.name || "Fridge Health";

    // What is going on
    const learning = condition.state === "learning";
    let status = show(condition);
    if (learning) {
      status = isNumber(details.learning_day)
        ? fill(text.learning_day, {
            day: Number(details.learning_day),
            total: Number(details.learning_total),
          })
        : text.learning;
    } else if (condition.state === "room_out_of_range") {
      status = text.no_comparison;
    }
    if (alert) status = text.check;
    const problem = ["notice", "warning"].includes(condition.state);
    let detail = EMPTY;
    if (alert) {
      detail = text[ALERTS[alert]];
    } else if (condition.state === "room_out_of_range") {
      detail = text.room;
    } else if (problem && states.cause && states.cause.state !== "none") {
      detail = show(states.cause);
    } else if (usable && !learning && states.preliminary?.state === "on") {
      detail = text.preliminary;
    }

    // How much more or less energy than normal
    const extra = states.extra_consumption;
    const percent = usable && isNumber(extra?.state) ? Number(extra.state) : null;
    const rounded = Math.round(percent ?? 0);
    const label = !rounded ? text.same : rounded < 0 ? text.less : text.more;
    return {
      text,
      states,
      condition,
      details,
      show,
      percent,
      status,
      detail,
      name: escape(name),
      amount: percent === null ? "" : `${Math.abs(rounded)} %`,
      label,
      urgent: alert && alert !== "sensor_unreachable",
      notable: Boolean(problem || alert),
      icon: problem || alert ? "mdi:fridge-alert" : "mdi:fridge",
      style: `--tone: ${tone}; --alert: ${ALERT_COLOR}; --missing: ${COLORS.notice}`,
    };
  }

  _notFound() {
    return `<ha-card><div class="state">${texts(this._hass).missing}</div></ha-card>`;
  }

  _content() {
    const summary = this._summary();
    if (!summary) return this._notFound();
    const { text, states, condition, details, show, percent } = summary;
    const amount =
      summary.amount &&
      `<div class="extra"><b>${summary.amount}</b>
       <div class="small">${summary.label}</div></div>`;

    return `<ha-card style="${summary.style}">
      <button class="head" data-entity="${escape(condition.entity_id)}">
        <div class="icon"><ha-icon icon="${summary.icon}"></ha-icon></div>
        <div class="text">
          <div class="name">${summary.name}</div>
          <div class="state">${summary.status}</div>
          <div class="small${summary.urgent ? " alert" : ""}">${summary.detail}</div>
        </div>
        ${amount}
      </button>
      ${this._progress(condition, text) || this._scale(percent, details, text)}
      <div class="grid">${this._tiles(states, details, text, show)}</div>
      ${this._door(states, details, text, show)}
    </ha-card>`;
  }

  _progress(condition, text) {
    const { learning_day: day, learning_total: total } = condition.attributes;
    if (condition.state !== "learning" || !isNumber(day)) return "";
    // A small start shows that learning has begun
    const width = Math.max(2, (Number(day) / Number(total)) * 100);
    return `<div class="progress"><i style="width: ${width}%"></i></div>
      <div class="ticks small">${fill(text.learning_until, { total: Number(total) })}</div>`;
  }

  _scale(percent, details, text) {
    const notice = Number(details.notice_limit);
    const warning = Number(details.warning_limit);
    if (!(notice > 0 && warning > notice)) return "";
    const length = SCALE_BELOW + warning + SCALE_ABOVE;
    const position = (value) =>
      Math.min(99, Math.max(1, ((value + SCALE_BELOW) / length) * 100));
    const part = (size, color) =>
      `<i style="flex: ${size} 1 0; background: ${color}"></i>`;
    const tick = (value, label) =>
      `<span style="left: ${position(value)}%">${label}</span>`;
    return `<div class="scale">
        ${part(SCALE_BELOW + notice, COLORS.good)}
        ${part(warning - notice, COLORS.notice)}
        ${part(SCALE_ABOVE, COLORS.warning)}
        ${percent === null ? "" : `<u style="left: ${position(percent)}%"></u>`}
      </div>
      <div class="ticks small">
        ${tick(0, text.normal)}${tick(notice, `+${notice} %`)}${tick(warning, `+${warning} %`)}
      </div>`;
  }

  _missing(entityId) {
    const state = this._hass.states[entityId]?.state;
    return [undefined, "unavailable", "unknown"].includes(state);
  }

  _tiles(states, details, text, show) {
    // Yellow: the sensor behind the value is missing. Red: the value is a problem.
    const tile = (entityId, source, label, note, alert) => {
      const state = this._hass.states[entityId];
      const missing = source && this._missing(source);
      const kind = alert ? " alert" : missing ? " missing" : "";
      return `<button class="tile${kind}" data-entity="${escape(entityId)}">
        <div class="small">${label}</div>
        <div class="value">${state ? show(state) : "–"}</div>
        <div class="small">${(missing && !alert ? text.check_sensor : note) || EMPTY}</div>
      </button>`;
    };
    const compartment = (part) => {
      const source = details.sources?.[`${part}_temp`];
      const warm = states[`${part}_too_warm`]?.state === "on";
      const celsius = this._hass.states[source]?.attributes.unit_of_measurement === "°C";
      const limit =
        celsius && fill(text.limit, { value: Number(details[`${part}_limit`]) });
      return source
        ? tile(source, source, text[part], warm ? text.too_warm : limit, warm)
        : "";
    };
    const normal = states.reference_consumption;
    const compressor = { on: text.running, off: text.idle }[states.compressor?.state];
    return [
      compartment("fridge"),
      compartment("freezer"),
      states.energy_today &&
        tile(
          states.energy_today.entity_id,
          details.sources?.energy,
          text.energy,
          isNumber(normal?.state) && fill(text.energy_normal, { value: show(normal) }),
        ),
      states.runtime_today &&
        tile(
          states.runtime_today.entity_id,
          details.sources?.power,
          text.runtime,
          compressor,
        ),
    ]
      .filter(Boolean)
      .join("");
  }

  _door(states, details, text, show) {
    const ids = ["fridge_door", "freezer_door", "shared_door"]
      .map((key) => details.sources?.[key])
      .filter(Boolean);
    if (!ids.length) return "";
    const is = (value) => ids.filter((id) => this._hass.states[id]?.state === value);
    const [open] = is("on");
    const long = states.door_open_too_long?.state === "on";
    let door = text.door_unknown;
    if (long) door = text.door_long;
    else if (open) door = text.door_open;
    else if (is("off").length === ids.length) door = text.door_closed;
    const kind = long ? " alert" : door === text.door_unknown ? " missing" : "";
    const counts = ["openings_today", "fridge_openings_today", "freezer_openings_today"]
      .filter((key) => isNumber(states[key]?.state))
      .map((key) => Number(states[key].state));
    const count = counts.reduce((sum, value) => sum + value, 0);
    const openings = counts.length ? fill(text.openings, { count }) : EMPTY;
    const time = isNumber(states.open_today?.state)
      ? fill(text.open_time, { time: show(states.open_today) })
      : EMPTY;
    return `<button class="door small${kind}" data-entity="${escape(open ?? ids[0])}">
      <ha-icon icon="${open || long ? "mdi:door-open" : "mdi:door-closed"}"></ha-icon>
      <span class="now">${door}</span>
      <span class="today">${openings}<br />${time}</span>
    </button>`;
  }
}

class FridgeHealthMiniCard extends FridgeHealthCard {
  getCardSize() {
    return 1;
  }

  getGridOptions() {
    return { columns: 12, rows: 1, min_columns: 6, min_rows: 1, max_rows: 1 };
  }

  _content() {
    const summary = this._summary();
    if (!summary) return this._notFound();
    // The reason says more than "Please check"
    const reason = summary.notable && summary.detail !== EMPTY;
    const line = reason ? summary.detail : summary.status;
    return `<ha-card class="mini" style="${summary.style}">
      <button class="head" aria-haspopup="dialog">
        <div class="icon"><ha-icon icon="${summary.icon}"></ha-icon></div>
        <div class="text">
          <div class="name">${summary.name}</div>
          <div class="small${summary.urgent ? " alert" : ""}">${line}</div>
        </div>
        ${summary.amount && `<div class="extra"><b>${summary.amount}</b><div class="small">${summary.label}</div></div>`}
      </button>
    </ha-card>`;
  }

  _clicked(event) {
    if (!event.target.closest("button")) return;
    // Home Assistant manages the dialog, so that the back button closes it
    this.dispatchEvent(
      new CustomEvent("show-dialog", {
        bubbles: true,
        composed: true,
        detail: {
          dialogTag: DIALOG,
          dialogImport: () => customElements.whenDefined(DIALOG),
          dialogParams: { device: this._config.device, title: this._config.title },
        },
      }),
    );
  }
}

/* Shows the full card on top of the dashboard. */
class FridgeHealthDialog extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" }).innerHTML = `<style>
        dialog {
          box-sizing: border-box; width: min(440px, calc(100vw - 24px)); max-width: none;
          max-height: calc(100dvh - 24px); padding: 0; border: 0; overflow: auto;
          background: none; color: var(--primary-text-color);
        }
        dialog::backdrop { background: rgba(0, 0, 0, 0.6); }
        .bar { display: flex; justify-content: flex-end; padding-bottom: 8px; }
        .close {
          all: unset; box-sizing: border-box; display: flex; align-items: center;
          justify-content: center; width: 48px; height: 48px; border-radius: 50%;
          cursor: pointer; color: var(--primary-text-color);
          background: var(--ha-card-background, var(--card-background-color));
        }
        .close:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; }
      </style>
      <dialog>
        <div class="bar"><button class="close"><ha-icon icon="mdi:close"></ha-icon></button></div>
      </dialog>`;
    this._dialog = this.shadowRoot.querySelector("dialog");
    this._card = document.createElement(TYPE);
    this._dialog.append(this._card);
    this._dialog.addEventListener("click", (event) => {
      // A click on the dialog itself is one outside of the card
      const outside = event.target === this._dialog || event.target.className === "bar";
      if (outside || event.target.closest?.(".close")) this._dialog.close();
    });
    this._dialog.addEventListener("close", () => {
      this._wanted = false;
      this.dispatchEvent(
        new CustomEvent("dialog-closed", {
          bubbles: true,
          composed: true,
          detail: { dialog: DIALOG },
        }),
      );
    });
  }

  set hass(hass) {
    this._hass = hass;
    this._card.hass = hass;
  }

  showDialog(params) {
    const text = texts(this._hass);
    this.shadowRoot.querySelector(".close").setAttribute("aria-label", text.close);
    this._dialog.setAttribute("aria-label", params.title || "Fridge Health");
    this._card.setConfig(params);
    this._wanted = true;
    this._open();
  }

  // Home Assistant adds the dialog to the page after the first call of showDialog
  connectedCallback() {
    this._open();
  }

  _open() {
    if (this._wanted && this.isConnected && !this._dialog.open) this._dialog.showModal();
  }

  closeDialog() {
    this._wanted = false;
    if (this._dialog.open) this._dialog.close();
    return true;
  }
}

if (!customElements.get(TYPE)) {
  customElements.define(TYPE, FridgeHealthCard);
  customElements.define(MINI_TYPE, FridgeHealthMiniCard);
  customElements.define(DIALOG, FridgeHealthDialog);

  const text = TEXTS[navigator.language.split("-")[0]] ?? TEXTS.en;
  const cards = [
    [TYPE, "Fridge Health", text.description],
    [MINI_TYPE, "Fridge Health Mini", text.mini],
  ];
  window.customCards = window.customCards || [];
  for (const [type, name, description] of cards) {
    window.customCards.push({
      type,
      name,
      description,
      preview: true,
      documentationURL: "https://github.com/eXrshock/ha-fridge-health",
      getEntitySuggestion: (hass, entityId) => {
        const entity = hass.entities[entityId];
        return entity?.platform === PLATFORM && entity.device_id
          ? { label: name, config: { type: `custom:${type}`, device: entity.device_id } }
          : null;
      },
    });
  }
}
