const ICONS = {
  folder: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
  brain: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 5a5 5 0 0 0-4 8v6a1 1 0 0 0 1 1h6a1 1 0 0 0 1-1v-6a5 5 0 0 0-4-8z"/><path d="M9 13h6M8 9a3 3 0 1 1 0-6 4 4 0 0 1 4 4M16 9a3 3 0 1 0 0-6 4 4 0 0 0-4 4"/></svg>',
  send: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 2 11 13"/><path d="M22 2 15 22 11 13 2 9z"/></svg>',
  "layout-grid": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>',
  server: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="8" rx="2"/><rect x="3" y="12" width="18" height="8" rx="2"/><path d="M7 8h.01M7 16h.01"/></svg>',
  globe: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15 15 0 0 1 0 20M12 2a15 15 0 0 0 0 20"/></svg>',
  database: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 11v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/></svg>',
  cloud: '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 18H7a4 4 0 1 1 1.3-7.8A6 6 0 1 1 18 18z"/></svg>',
  sparkles: '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m12 3 1.9 4.6L18.5 9.5l-4.6 1.9L12 16l-1.9-4.6L5.5 9.5l4.6-1.9z"/><path d="M18 15.5 19 18l2.5 1-2.5 1-1 2.5-1-2.5L14.5 19l2.5-1z"/></svg>',
  shield: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3 4 7v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V7z"/></svg>',
  terminal: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m4 17 6-5-6-5M12 19h8"/></svg>',
  camera: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>',
  music: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>',
  video: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="6" width="13" height="12" rx="2"/><path d="m16 10 5-3v10l-5-3z"/></svg>',
  mail: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>',
  home: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 11 12 3l9 8"/><path d="M5 10v10h14V10"/></svg>',
  box: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 16V8l-9-5-9 5v8l9 5z"/><path d="M3.5 7.5 12 12l8.5-4.5M12 12v10"/></svg>',
  cpu: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/></svg>',
  "hard-drive": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 4h12l4 8H2zM2 12h20v8H2z"/><path d="M6 16h.01M10 16h.01"/></svg>',
  usb: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 9V7a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v2"/><path d="M4 9h16"/><path d="M6 9V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v4"/></svg>',
  bluetooth: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m7 7 10 10-5 4V3l5 4L7 17"/></svg>',
  wifi: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 12.5a11 11 0 0 1 14 0M8.5 16a6 6 0 0 1 7 0"/><circle cx="12" cy="20" r="1"/></svg>',
  tailscale: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="2.5"/><circle cx="5" cy="6" r="2"/><circle cx="19" cy="6" r="2"/><circle cx="5" cy="18" r="2"/><circle cx="19" cy="18" r="2"/><path d="m6.7 7.3 3.1 3M17.3 7.3l-3.1 3M6.7 16.7l3.1-3M17.3 16.7l-3.1-3"/></svg>',
  lock: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>',
  user: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="8" r="4"/><path d="M4 20a8 8 0 0 1 16 0"/></svg>',
  users: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="9" cy="8" r="3"/><path d="M3 20a6 6 0 0 1 12 0"/><circle cx="17" cy="9" r="2.5"/><path d="M16 20a5 5 0 0 1 5-5"/></svg>',
  "book-open": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 6c-2-2-5-3-8-3v16c3 0 6 1 8 3 2-2 5-3 8-3V3c-3 0-6 1-8 3z"/></svg>',
  newspaper: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 5h12v14H4z"/><path d="M16 8h4v11a2 2 0 0 1-2 2H6"/><path d="M7 9h6M7 13h6M7 17h4"/></svg>',
  "pen-line": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/></svg>',
  "file-text": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h8M8 9h2"/></svg>',
  link: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10 13a5 5 0 0 0 7 0l2-2a5 5 0 0 0-7-7l-1 1"/><path d="M14 11a5 5 0 0 0-7 0l-2 2a5 5 0 0 0 7 7l1-1"/></svg>',
  "external-link": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/></svg>',
  image: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.5"/><path d="m21 15-5-5-8 8"/></svg>',
  palette: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3a9 9 0 1 0 0 18h1.5a1.5 1.5 0 0 0 0-3H13a3 3 0 0 1 0-6h3a3 3 0 0 0 3-3A9 9 0 0 0 12 3z"/><circle cx="7.5" cy="10.5" r="1"/><circle cx="10" cy="7.5" r="1"/><circle cx="14" cy="7.5" r="1"/></svg>',
  briefcase: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 13h18"/></svg>',
  "graduation-cap": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m22 10-10-5L2 10l10 5 10-5z"/><path d="M6 12v5c2 1.5 4 2 6 2s4-.5 6-2v-5"/></svg>',
  "map-pin": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 21s7-5.4 7-11a7 7 0 1 0-14 0c0 5.6 7 11 7 11z"/><circle cx="12" cy="10" r="2.5"/></svg>',
  heart: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20.8 8.6a5.1 5.1 0 0 0-8.8-3.6A5.1 5.1 0 0 0 3.2 8.6c0 6 8.8 11 8.8 11s8.8-5 8.8-11z"/></svg>',
  star: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m12 3 2.7 5.5 6.1.9-4.4 4.3 1 6.1L12 17.8 6.6 19.8l1-6.1L3.2 9.4l6.1-.9z"/></svg>',
  code: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m8 8-5 4 5 4M16 8l5 4-5 4M13 5l-2 14"/></svg>',
  rss: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1.5"/></svg>',
  "share-2": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5 8.6 10.5"/></svg>',
  "message-circle": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a8.5 8.5 0 0 1-12.6 7.4L3 21l1.7-5A8.5 8.5 0 1 1 21 12z"/></svg>',
  phone: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6 19.8 19.8 0 0 1-3.1-8.6A2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.3 1.8.6 2.6a2 2 0 0 1-.5 2.1L8.1 9.5a16 16 0 0 0 6.4 6.4l1.1-1.1a2 2 0 0 1 2.1-.5c.8.3 1.7.5 2.6.6a2 2 0 0 1 1.7 2z"/></svg>',
  calendar: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 11h18"/></svg>',
  "shopping-bag": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 8h12l1 13H5z"/><path d="M9 8V7a3 3 0 0 1 6 0v1"/></svg>',
  "gamepad-2": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 10h12a4 4 0 0 1 4 4v2a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4v-2a4 4 0 0 1 4-4z"/><path d="M8 15h4M10 13v4M17 14h.01M19 16h.01"/></svg>',
  "circuit-board": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="5" width="14" height="14" rx="2"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/></svg>',
  layers: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m12 2 9 5-9 5-9-5 9-5z"/><path d="m3 12 9 5 9-5M3 17l9 5 9-5"/></svg>',
  "memory-stick": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="6" width="20" height="10" rx="2"/><path d="M6 16v3M10 16v3M14 16v3M18 16v3M7 10h2M11 10h2M15 10h2"/></svg>',
  repeat: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m17 2 4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="m7 22-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/></svg>',
  thermometer: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 4v10.54a4 4 0 1 1-4 0V4a2 2 0 0 1 4 0z"/></svg>',
  zap: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/></svg>',
  clock: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></svg>'
};

function iconMarkup(icon) {
  if (icon && icon.startsWith("custom:")) {
    const file = icon.slice(7);
    return `<img src="/icons/${encodeURIComponent(file)}" alt="">`;
  }
  return ICONS[icon] || ICONS["layout-grid"];
}

function renderStatIcons() {
  document.querySelectorAll("[data-stat-icon]").forEach((el) => {
    el.innerHTML = iconMarkup(el.dataset.statIcon);
  });
}

function formatTime(iso) {
  if (!iso) return "Never";
  const date = new Date(iso.endsWith("Z") ? iso : iso + "Z");
  if (Number.isNaN(date.getTime())) return "Unknown";
  return date.toLocaleString();
}

function setText(id, value) {
  const el = document.getElementById(id);
  if (!el) return;
  const next = value ? String(value) : "Not Available";
  if (el.textContent !== next) el.textContent = next;
}

const renderedMarkup = new Map();

function commitMarkup(element, html) {
  if (!element || renderedMarkup.get(element.id) === html) return;
  element.innerHTML = html;
  renderedMarkup.set(element.id, html);
}

function renderClock() {
  const now = new Date();
  setText("clock", now.toLocaleString());
}

function powerTone(status, voltageState) {
  if (voltageState === "low" || voltageState === "high") return "offline";
  if (status === "Low Voltage" || status === "High Voltage" || status === "Power Issue") return "offline";
  if (status === "Clean Power Delivery") return "online";
  if (status === "Past Undervoltage" || status === "Past Throttle") return "warn";
  return "unknown";
}

const STAMP_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function formatStamp(iso) {
  if (!iso) return "";
  const date = new Date(/(Z|[+-]\d{2}:?\d{2})$/i.test(iso) ? iso : `${iso}Z`);
  if (Number.isNaN(date.getTime())) return "";
  const day = String(date.getDate()).padStart(2, "0");
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${day} ${STAMP_MONTHS[date.getMonth()]} ${hours}:${minutes}`;
}

function powerLatched(raw, status) {
  const match = /throttled=(0x[0-9a-f]+|\d+)/i.exec(raw || "");
  if (match) {
    const value = Number.parseInt(match[1], /^0x/i.test(match[1]) ? 16 : 10);
    if (Number.isFinite(value)) return value > 0 && (value & 0xf) === 0;
  }
  return status === "Past Undervoltage" || status === "Past Throttle";
}

function applyPowerDelivery(info) {
  const status = info.power || "Not Available";
  const voltageState = info.power_voltage_state || "unknown";
  const voltage = info.power_voltage && info.power_voltage !== "Not Available" ? info.power_voltage : "";
  const raw = info.power_raw || "";
  const detail = info.power_detail || "";
  const alert = info.power_alert || "";
  const warningStamp = formatStamp(info.power_last_warning || "");
  const card = document.getElementById("stat-power-card");
  const detailEl = document.getElementById("stat-power-detail");
  const alertEl = document.getElementById("stat-power-alert");
  const latchedEl = document.getElementById("stat-power-latched");
  setText("stat-power", status);
  if (latchedEl) latchedEl.hidden = !powerLatched(raw, status);
  if (detailEl) {
    if (status === "Not Available") {
      detailEl.textContent = [detail, warningStamp ? `last warning ${warningStamp}` : ""].filter(Boolean).join(" · ");
    } else {
      detailEl.textContent = [voltage, raw, detail, warningStamp ? `last warning ${warningStamp}` : ""]
        .filter(Boolean)
        .join(" · ");
    }
  }
  if (alertEl) {
    const critical = voltageState === "low" || voltageState === "high" || status === "Power Issue";
    const message = alert ? `⚠ ${alert}` : "";
    const nextClass = alert ? `stat-alert ${critical ? "critical" : "warn"}` : "stat-alert";
    if (alertEl.textContent !== message) alertEl.textContent = message;
    if (alertEl.className !== nextClass) alertEl.className = nextClass;
    alertEl.hidden = !alert;
  }
  if (card) {
    card.className = `stat power-${powerTone(status, voltageState)}`;
  }
}

function tempTone(value) {
  if (!value || value === "Not Available") return "unknown";
  const celsius = parseFloat(String(value).replace("°C", ""));
  if (Number.isNaN(celsius)) return "unknown";
  if (celsius < 60) return "online";
  if (celsius < 65) return "warn";
  return "offline";
}

function applyTemperature(info) {
  const value = info.temp || "Not Available";
  const card = document.getElementById("stat-temp-card");
  setText("stat-temp", value);
  const detailEl = document.getElementById("stat-temp-detail");
  if (detailEl) {
    detailEl.textContent = value !== "Not Available" ? (info.temp_detail || "") : "";
  }
  if (card) {
    card.className = `stat temp-${tempTone(value)}`;
  }
}

function applyFreellmUsage(usage) {
  const available = Boolean(usage && usage.available);
  const badge = document.getElementById("stat-freellm-month");
  if (badge) {
    badge.textContent = available && usage.month ? usage.month : "";
    badge.hidden = !(available && usage.month);
  }
  setText("stat-freellm", available ? `${usage.formatted} used` : "Not Available");
  const detail = document.getElementById("stat-freellm-detail");
  if (detail) {
    detail.textContent = available
      ? `${usage.tokens} tokens · ${usage.requests} reqs`
      : "Usage data unavailable.";
  }
  const card = document.getElementById("stat-freellm-card");
  if (card) {
    card.title = "FreeLLMAPI usage from instabox (rasp2)";
    card.classList.toggle("card-unknown", !available);
  }
}

function instaboxPercent(value) {
  if (value == null || value === "") return null;
  const num = Number(value);
  if (!Number.isFinite(num)) return null;
  return Math.max(0, Math.min(100, num));
}

function instaboxGb(value) {
  if (value == null || value === "") return "—";
  const num = Number(value);
  return Number.isFinite(num) ? `${num.toFixed(1)} GB` : "—";
}

function instaboxTone(percent) {
  if (percent == null) return "unknown";
  if (percent >= 90) return "offline";
  if (percent >= 75) return "warn";
  return "online";
}

function instaboxCardHtml(title, icon, percent, detail) {
  const tone = instaboxTone(percent);
  const value = percent == null ? "Not Available" : `${percent.toFixed(1)}%`;
  const state = tone === "unknown" ? "Unknown" : tone === "online" ? "Healthy" : tone === "warn" ? "Elevated" : "Critical";
  const width = percent == null ? 0 : percent;
  return `
    <article class="card instabox-card instabox-${tone}">
      <div class="card-head">
        <div class="icon-wrap">${iconMarkup(icon)}</div>
        <div class="status"><span class="dot ${tone}"></span>${state}</div>
      </div>
      <h2>${escapeHtml(title)}</h2>
      <strong class="instabox-value">${value}</strong>
      <p class="instabox-detail">${escapeHtml(detail)}</p>
      <div class="instabox-bar" role="img" aria-label="${escapeAttr(title)} usage ${value}">
        <span class="instabox-bar-fill" style="width:${width}%"></span>
      </div>
    </article>
  `;
}

function renderInstaboxStatus(status, freellm) {
  const grid = document.getElementById("instabox-grid");
  if (!grid) return;
  const available = Boolean(status && status.available);
  const data = available ? status : {};
  const cpu = instaboxPercent(data.cpu_percent);
  const memory = data.memory || null;
  const diskRoot = data.disk_root || null;
  const diskData = data.disk_data || null;
  const usageDetail = (usage, emptyText) => {
    if (!usage) return emptyText;
    return `${instaboxGb(usage.used_gb)} / ${instaboxGb(usage.total_gb)} used`;
  };
  const html = [
    instaboxCardHtml("CPU", "cpu", cpu, cpu == null ? "CPU data unavailable." : "Current processor load"),
    instaboxCardHtml("Memory", "memory-stick", instaboxPercent(memory?.percent), usageDetail(memory, "Memory data unavailable.")),
    instaboxCardHtml("Root Storage (/)", "hard-drive", instaboxPercent(diskRoot?.percent), usageDetail(diskRoot, "Root storage data unavailable.")),
    instaboxCardHtml("Data Storage (/data)", "database", instaboxPercent(diskData?.percent), usageDetail(diskData, "Data storage data unavailable.")),
    instaboxProbeCardHtml("FreeLLMAPI", "sparkles", freellm, "freellmapi-rasp2 · port 3001", {
      online: "freellmapi-rasp2 · port 3001",
      offline: "Health check failed",
    }),
  ].join("");
  commitMarkup(grid, html);
  const updated = document.getElementById("instabox-updated");
  if (updated) {
    const stamp = data.updated_at ? formatTime(data.updated_at) : "";
    updated.textContent = available
      ? (stamp ? `rasp2 metrics & FreeLLMAPI probe · updated ${stamp}` : "rasp2 metrics & FreeLLMAPI probe")
      : "rasp2 metrics unavailable.";
  }
}

function instaboxProbeCardHtml(title, icon, statusData, defaultSubtitle, subtitles = {}) {
  const available = Boolean(statusData && statusData.available);
  const online = Boolean(statusData && statusData.online);
  const latency = statusData?.latency_ms != null ? `${statusData.latency_ms} ms` : "";
  const tone = !available ? "unknown" : online ? "online" : "offline";
  const stateLabel = !available ? "Unknown" : online ? "Healthy" : "Offline";
  const detail = !available
    ? (statusData?.message || `${title} status unavailable.`)
    : online
    ? `${title} active${latency ? " · " + latency : ""}`
    : (statusData.message || `${title} offline`);
  const subtitle = !available
    ? defaultSubtitle
    : online
    ? (subtitles.online || detail)
    : (subtitles.offline || detail);

  return `
    <article class="card instabox-card instabox-${tone}">
      <div class="card-head">
        <div class="icon-wrap">${iconMarkup(icon)}</div>
        <div class="status"><span class="dot ${tone}"></span>${stateLabel}</div>
      </div>
      <h2>${escapeHtml(title)}</h2>
      <strong class="instabox-value">${online ? "Online" : stateLabel}</strong>
      <p class="instabox-detail">${escapeHtml(subtitle)}</p>
      <div class="instabox-bar" role="img" aria-label="${escapeAttr(title)} status ${stateLabel}">
        <span class="instabox-bar-fill" style="width:${online ? 100 : 0}%"></span>
      </div>
    </article>
  `;
}

function renderInstaboxRasp2ncStatus(status, nextcloud) {
  const grid = document.getElementById("instabox-rasp2nc-grid");
  if (!grid) return;
  const available = Boolean(status && status.available);
  const data = available ? status : {};
  const cpu = instaboxPercent(data.cpu_percent);
  const memory = data.memory || null;
  const diskRoot = data.disk_root || null;
  const diskData = data.disk_data || null;
  const usageDetail = (usage, emptyText) => {
    if (!usage) return emptyText;
    return `${instaboxGb(usage.used_gb)} / ${instaboxGb(usage.total_gb)} used`;
  };

  const ncAvailable = Boolean(nextcloud && nextcloud.available);
  const ncOnline = Boolean(nextcloud && nextcloud.online);

  const html = [
    instaboxCardHtml("CPU", "cpu", cpu, cpu == null ? "CPU data unavailable." : "Current processor load"),
    instaboxCardHtml("Memory", "memory-stick", instaboxPercent(memory?.percent), usageDetail(memory, "Memory data unavailable.")),
    instaboxCardHtml("Root Storage (/)", "hard-drive", instaboxPercent(diskRoot?.percent), usageDetail(diskRoot, "Root storage data unavailable.")),
    instaboxCardHtml("Data Storage (/data)", "database", instaboxPercent(diskData?.percent), usageDetail(diskData, "Data storage data unavailable.")),
    instaboxProbeCardHtml("Nextcloud", "cloud", nextcloud, "Nextcloud health probe"),
  ].join("");
  commitMarkup(grid, html);

  const updated = document.getElementById("instabox-rasp2nc-updated");
  if (updated) {
    const stamp = data.updated_at ? formatTime(data.updated_at) : "";
    updated.textContent = available
      ? (stamp ? `rasp2nc metrics & Nextcloud probe · updated ${stamp}` : "CPU, memory, storage, and Nextcloud reported by the rasp2nc node.")
      : "rasp2nc metrics unavailable.";
  }
}

const INSTABOX_REFRESH_TARGETS = {
  rasp2: { note: "instabox-refresh-note", button: "instabox-refresh-btn" },
  rasp2nc: { note: "instabox-rasp2nc-refresh-note", button: "instabox-rasp2nc-refresh-btn" },
};
let instaboxNextcloud = null;
let instaboxFreellmapi = null;
const instaboxNoteTimers = {};

function getCookie(name) {
  const match = document.cookie.match(new RegExp(`(?:^|;\\s*)${name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : "";
}

function setInstaboxNote(target, message, tone) {
  const ids = INSTABOX_REFRESH_TARGETS[target];
  const note = ids ? document.getElementById(ids.note) : null;
  if (!note) return;
  note.textContent = message || "";
  note.classList.toggle("ok", tone === "ok");
  note.classList.toggle("warn", tone === "warn");
  note.classList.toggle("error", tone === "error");
  note.hidden = !message;
  clearTimeout(instaboxNoteTimers[target]);
  if (message && (tone === "ok" || tone === "warn")) {
    instaboxNoteTimers[target] = setTimeout(
      () => setInstaboxNote(target, "", ""),
      tone === "warn" ? 10000 : 6000
    );
  }
}

function applyInstaboxRefreshAccess() {
  Object.values(INSTABOX_REFRESH_TARGETS).forEach(({ button }) => {
    const el = document.getElementById(button);
    if (el) el.classList.toggle("hidden", !adminAuthenticated);
  });
}

function renderInstaboxTarget(target, status, freellmapi) {
  if (target === "rasp2nc") {
    renderInstaboxRasp2ncStatus(status, instaboxNextcloud);
    return;
  }
  if (freellmapi !== undefined) instaboxFreellmapi = freellmapi;
  renderInstaboxStatus(status, instaboxFreellmapi);
}

async function refreshInstabox(target, button) {
  if (!INSTABOX_REFRESH_TARGETS[target] || !button) return;
  if (!adminAuthenticated) {
    setInstaboxNote(target, "Admin sign-in required to refresh.", "error");
    return;
  }
  const label = button.textContent;
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  button.textContent = "Refreshing...";
  setInstaboxNote(target, "", "");
  try {
    const headers = { "Content-Type": "application/json" };
    const csrf = getCookie("dashboard_csrf");
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    } else {
      Object.assign(headers, await csrfHeader());
    }
    const res = await fetch(`/api/admin/instabox/${target}/refresh`, {
      method: "POST",
      headers,
      credentials: "same-origin",
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      if (res.status === 401 || res.status === 403) {
        adminAuthenticated = false;
        applyInstaboxRefreshAccess();
      }
      if (res.status === 429) {
        setInstaboxNote(
          target,
          errorDetail(data.detail || data.message, "Refresh skipped: please wait before trying again."),
          "warn"
        );
        return;
      }
      throw new Error(errorDetail(data.message || data.detail, "Refresh failed."));
    }
    renderInstaboxTarget(target, data.status || { available: false }, data.freellmapi || undefined);
    const stamp = data.status && data.status.updated_at ? formatTime(data.status.updated_at) : "";
    setInstaboxNote(target, stamp ? `Refreshed · updated ${stamp}` : "Refreshed just now.", "ok");
  } catch (err) {
    const message = err instanceof TypeError
      ? "Refresh request failed. Check the dashboard connection."
      : (err.message || "Refresh failed.");
    setInstaboxNote(target, message, "error");
  } finally {
    button.disabled = false;
    button.removeAttribute("aria-busy");
    button.textContent = label;
  }
}

function bindInstaboxRefresh() {
  document.querySelectorAll("[data-instabox-target]").forEach((button) => {
    button.addEventListener("click", () => refreshInstabox(button.dataset.instaboxTarget, button));
  });
}

function applyServerInfo(info) {
  if (!info) return;
  setText("dashboard-name", info.dashboard_name);
  setText("dashboard-subtitle", info.dashboard_subtitle);
  setText("stat-hostname", info.hostname);
  setText("stat-device-model", info.device_model);
  setText("stat-os-release", info.os_pretty_name);
  setText("stat-kernel", info.kernel_arch);
  setText("stat-cpu", info.cpu);
  setText("stat-cpu-detail", info.cpu_detail);
  setText("stat-ram", info.ram);
  setText("stat-ram-detail", info.ram_detail);
  setText("stat-swap", info.swap);
  setText("stat-swap-detail", info.swap_detail);
  setText("stat-disk", info.disk);
  setText("stat-disk-detail", info.disk_detail);
  applyTemperature(info);
  applyPowerDelivery(info);
  setText("stat-uptime", info.uptime);
  document.getElementById("server-status").textContent = "Online";
  document.getElementById("server-dot").className = "dot online";
}

const THEMES = ["dark", "light", "terminal", "blueprint"];

function currentTheme() {
  return document.documentElement.getAttribute("data-theme") || "dark";
}

async function fetchTheme() {
  try {
    const res = await fetch("/api/settings");
    const data = await res.json();
    return THEMES.includes(data.ui_theme) ? data.ui_theme : "dark";
  } catch (_e) {
    return "dark";
  }
}

async function saveTheme(theme) {
  try {
    await fetch("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...await csrfHeader() },
      body: JSON.stringify({ ui_theme: theme }),
    });
  } catch (_e) {}
}

function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) {
    const colors = { dark: "#0b1220", light: "#eef3fb", terminal: "#1d2021", blueprint: "#090d16" };
    meta.setAttribute("content", colors[theme] || "#0b1220");
  }
}

async function initTheme() {
  const theme = await fetchTheme();
  applyTheme(theme);
}

function applySummary(summary) {
  const data = summary || {};
  setText("sum-online", String(data.online || 0));
  setText("sum-offline", String(data.offline || 0));
  setText("sum-unknown", String(data.unknown || 0));
  setText("sum-uptime", data.uptime_24h != null ? `${data.uptime_24h}%` : "Not Available");
  setText("sum-alerts", data.alerts_enabled ? "On" : "Off");
}

function sparklineSvg(points) {
  const values = (points || []).slice(-36);
  if (!values.length) {
    return `<svg class="sparkline" viewBox="0 0 100 28" preserveAspectRatio="none"><path d="M0 14 H100" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.35"/></svg>`;
  }
  const width = 100;
  const step = values.length > 1 ? width / (values.length - 1) : width;
  const coords = values.map((value, index) => {
    const x = Math.round(index * step);
    if (value === 1) return `${x},6`;
    if (value === 0) return `${x},22`;
    return `${x},14`;
  });
  return `<svg class="sparkline" viewBox="0 0 100 28" preserveAspectRatio="none"><polyline points="${coords.join(" ")}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
}

function latencyBar(ms) {
  if (ms == null) return "";
  const pct = Math.max(8, Math.min(100, Math.round(ms / 12)));
  return `<div class="latency-bar"><span style="width:${pct}%"></span></div>`;
}

const CARD_METRICS = [
  { key: "cpu", spark: "spark-cpu", label: "CPU" },
  { key: "ram", spark: "spark-ram", label: "RAM" },
  { key: "swap", spark: "spark-swap", label: "Swap" },
  { key: "disk", spark: "spark-disk", label: "Disk" },
  { key: "temp", spark: "spark-temp", label: "Temperature" },
];

let cardMetrics = null;
let cardResizeBound = false;

function sparkNode(name, attrs = {}) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", name);
  Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
  return node;
}

function metricPoints(key) {
  return (cardMetrics?.points || [])
    .filter((point) => !Number.isNaN(Date.parse(point.t)) && point[key] != null)
    .map((point) => ({ time: Date.parse(point.t), value: Number(point[key]) }))
    .filter((point) => Number.isFinite(point.value));
}

function renderStatSpark(metric) {
  const host = document.getElementById(metric.spark);
  if (!host) return;
  const points = metricPoints(metric.key);
  if (points.length < 2) {
    host.innerHTML = `<span class="stat-spark-empty">${points.length ? "Collecting trend…" : "No trend data yet"}</span>`;
    return;
  }
  const width = 160;
  const height = 40;
  const pad = 3;
  const values = points.map((point) => point.value);
  let min = Math.min(...values);
  let max = Math.max(...values);
  if (min === max) {
    min -= 1;
    max += 1;
  }
  const start = Date.parse(cardMetrics?.start) || points[0].time;
  const end = Date.parse(cardMetrics?.end) || points[points.length - 1].time;
  const span = Math.max(end - start, 1);
  const x = (time) => pad + ((time - start) / span) * (width - pad * 2);
  const y = (value) => height - pad - ((value - min) / (max - min)) * (height - pad * 2);
  const line = points
    .map((point, index) => `${index === 0 ? "M" : "L"}${x(point.time).toFixed(1)} ${y(point.value).toFixed(1)}`)
    .join(" ");
  const firstX = x(points[0].time).toFixed(1);
  const lastX = x(points[points.length - 1].time).toFixed(1);
  const baseline = (height - pad).toFixed(1);
  const area = `${line} L${lastX} ${baseline} L${firstX} ${baseline} Z`;
  const svg = sparkNode("svg", {
    viewBox: `0 0 ${width} ${height}`,
    preserveAspectRatio: "none",
    role: "img",
    "aria-label": `${metric.label} over the last 24 hours`,
  });
  svg.appendChild(sparkNode("path", { d: area, class: "stat-spark-area" }));
  svg.appendChild(sparkNode("path", { d: line, class: "stat-spark-line" }));
  const latest = points[points.length - 1];
  svg.appendChild(sparkNode("circle", {
    cx: x(latest.time).toFixed(1),
    cy: y(latest.value).toFixed(1),
    r: "2.4",
    class: "stat-spark-dot",
  }));
  host.innerHTML = "";
  host.appendChild(svg);
}

function applyMetrics(metrics) {
  cardMetrics = metrics || null;
  CARD_METRICS.forEach(renderStatSpark);
  if (!cardResizeBound) {
    cardResizeBound = true;
    let resizeTimer = 0;
    window.addEventListener("resize", () => {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(() => CARD_METRICS.forEach(renderStatSpark), 120);
    });
  }
}

function renderCards(targetId, items, statuses, emptyText, buttonLabel) {
  const statusMap = new Map((statuses || []).map((item) => [item.id, item]));
  const grid = document.getElementById(targetId);
  if (!grid) return;
  const html = (items || []).map((app) => {
    const status = statusMap.get(app.id) || app;
    const state = status.status || "unknown";
    const latency = status.latency_ms != null ? `${status.latency_ms} ms` : "Latency N/A";
    const uptime = status.uptime_24h != null ? `${status.uptime_24h}% 24h` : "Uptime N/A";
    const avg = status.avg_latency_ms != null ? `avg ${status.avg_latency_ms} ms` : "";
    return `
      <article class="card card-${state}">
        <div class="card-head">
          <div class="icon-wrap">${iconMarkup(app.icon)}</div>
          <div class="status"><span class="dot ${state}"></span>${state}</div>
        </div>
        <h2>${escapeHtml(app.name)}</h2>
        <p>${escapeHtml(app.description || "")}</p>
        <div class="uptime-row">
          ${sparklineSvg(status.sparkline)}
          <div class="uptime-meta">${uptime}${avg ? `<br>${avg}` : ""}</div>
        </div>
        ${latencyBar(status.latency_ms)}
        <div class="card-foot">
          <div class="latency">${latency}<br>Checked ${formatTime(status.last_checked)}</div>
          <a class="btn" href="${escapeAttr(app.url)}" target="_blank" rel="noopener noreferrer">${buttonLabel}</a>
        </div>
      </article>
    `;
  }).join("") || `<p class='muted'>${emptyText}</p>`;
  commitMarkup(grid, html);
}

function usbButtonId(device) {
  return `unmount-${String(device || "").replace(/[^A-Za-z0-9_-]/g, "-")}`;
}

const USB_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const GMT7_OFFSET_MS = 7 * 60 * 60 * 1000;

function formatUsbActivity(iso) {
  if (!iso) return "";
  const hasZone = /(Z|[+-]\d{2}:?\d{2})$/i.test(iso);
  const date = new Date(hasZone ? iso : `${iso}Z`);
  if (Number.isNaN(date.getTime())) return "";
  const shifted = new Date(date.getTime() + GMT7_OFFSET_MS);
  const day = String(shifted.getUTCDate()).padStart(2, "0");
  const month = USB_MONTHS[shifted.getUTCMonth()];
  const hours = String(shifted.getUTCHours()).padStart(2, "0");
  const minutes = String(shifted.getUTCMinutes()).padStart(2, "0");
  return `${day}-${month} ${hours}:${minutes}`;
}

function activityLine(lastActivity, label) {
  const stamp = formatUsbActivity(lastActivity) || "—";
  return `<p class="usb-activity">
        <span class="usb-folder">${escapeHtml(label || "—")}</span>
        <span class="usb-activity-time">last activity: ${escapeHtml(stamp)}</span>
      </p>`;
}

function emptyUsbCard(lastActivity) {
  return `
    <article class="card card-unknown usb-card usb-empty usb-unmounted">
      <div class="card-head usb-head">
        <div class="icon-wrap">${iconMarkup("usb")}</div>
        <h2>USB Drive</h2>
        <div class="status"><span class="dot unknown"></span>Unmounted</div>
      </div>
      ${activityLine(lastActivity, "/mnt/usb")}
      <div class="usb-meta">
        <span>Label: —</span>
        <span>Firmware: —</span>
        <span>Used / Size: —</span>
        <span>Avail: —</span>
        <span>Use%: —</span>
      </div>
      <div class="card-foot">
        <div class="latency">/mnt/usb</div>
        <button class="btn usb-mount" type="button" id="usb-mount-btn">Mount</button>
      </div>
    </article>
  `;
}

let bluetoothState = null;
let bluetoothLastActivity = "";
let wifiState = null;
let wifiLastActivity = "";
let wifiSelectedSsid = "";
let wifiBusy = false;
let tailscaleState = null;
let tailscaleLastActivity = "";
let adminAuthenticated = false;

function statusClasses(available, powered) {
  return {
    statusLabel: !available ? "Unavailable" : powered ? "On" : "Off",
    dotClass: !available ? "unknown" : powered ? "online" : "offline",
    themeClass: !available ? "bt-unavailable" : powered ? "bt-on" : "bt-off",
    cardClass: !available ? "card-unknown" : powered ? "card-online" : "card-offline",
  };
}

function bluetoothCardHtml() {
  const info = bluetoothState || {};
  const available = Boolean(info.available);
  const powered = Boolean(info.powered);
  const devices = Array.isArray(info.devices) ? info.devices : [];
  const { statusLabel, dotClass, themeClass, cardClass } = statusClasses(available, powered);
  const adapterLabel = info.name || info.adapter || "Bluetooth";
  let devicesMarkup;
  if (!available) {
    devicesMarkup = `<p class="bt-note">${escapeHtml(info.message || "Bluetooth hardware was not detected on this host.")}</p>`;
  } else if (!powered) {
    devicesMarkup = `<p class="bt-note">Bluetooth is off. Turn it on to connect devices.</p>`;
  } else if (devices.length === 0) {
    devicesMarkup = `<p class="bt-note">No devices connected.</p>`;
  } else {
    devicesMarkup = devices.map((device) => `
      <div class="bt-device">
        <span class="dot online"></span>
        <span class="bt-device-name">${escapeHtml(device.name || device.mac || "Unknown device")}</span>
        <span class="bt-device-mac">${escapeHtml(device.mac || "")}</span>
      </div>
    `).join("");
  }
  const countLabel = !available
    ? "No adapter"
    : `${devices.length} device${devices.length === 1 ? "" : "s"} connected`;
  return `
    <article class="card usb-card bt-card ${cardClass} ${themeClass}">
      <div class="card-head usb-head">
        <div class="icon-wrap">${iconMarkup("bluetooth")}</div>
        <h2>Bluetooth</h2>
        <div class="status bt-status ${dotClass}"><span class="dot ${dotClass}"></span>${statusLabel}</div>
      </div>
      ${activityLine(bluetoothLastActivity, adapterLabel)}
      <div class="bt-meta">
        <span>Name: ${escapeHtml(info.name || "—")}</span>
        <span>Address: ${escapeHtml(info.adapter || "—")}</span>
      </div>
      <div class="bt-devices">${devicesMarkup}</div>
      <p class="bt-error" id="bt-error"></p>
      <div class="card-foot bt-foot">
        <div class="latency">${escapeHtml(countLabel)}</div>
        <label class="bt-switch${available ? "" : " disabled"}">
          <input type="checkbox" class="bt-toggle-input" role="switch" aria-label="Toggle Bluetooth" ${powered ? "checked" : ""} ${available ? "" : "disabled"}>
          <span class="bt-switch-track"><span class="bt-switch-thumb"></span></span>
          <span class="bt-switch-text">${statusLabel}</span>
        </label>
      </div>
    </article>
  `;
}

function wifiSignalLabel(signal) {
  const value = String(signal || "").trim();
  if (!value) return "—";
  if (/^\d+$/.test(value)) return `${Math.min(100, Number(value))}%`;
  const dbm = value.match(/(-?\d+)\s*dBm/i);
  if (dbm) {
    const percent = Math.max(0, Math.min(100, 2 * (Number(dbm[1]) + 100)));
    return `${percent}%`;
  }
  return value;
}

function wifiConnectionName(info) {
  const connection = String(info?.connection || "").trim();
  if (connection && connection !== "--") return connection;
  return String(info?.ssid || "").trim();
}

function wifiNetworks() {
  const networks = wifiState?.networks;
  return Array.isArray(networks) ? networks.filter((item) => item && item.ssid) : [];
}

function wifiOptionLabel(network) {
  const signal = Math.max(0, Math.min(100, Number(network.signal) || 0));
  const state = network.active ? " (Connected)" : network.saved ? " (Saved)" : "";
  return `${network.ssid}${state} · ${signal}%`;
}

function wifiControlsVisible() {
  const info = wifiState || {};
  // Keep the controls reachable while the radio is off or soft-blocked so
  // Connect/Rescan can run the rfkill recovery path.
  return Boolean(adminAuthenticated && info.available);
}

function wifiDropdownValue(networks) {
  if (wifiSelectedSsid && networks.some((item) => item.ssid === wifiSelectedSsid)) {
    return wifiSelectedSsid;
  }
  const active = networks.find((item) => item.active);
  return active ? active.ssid : (networks[0]?.ssid || "");
}

function wifiControlsHtml() {
  const networks = wifiNetworks();
  const selected = wifiDropdownValue(networks);
  const options = networks.length
    ? networks.map((network) => `<option value="${escapeAttr(network.ssid)}"${network.ssid === selected ? " selected" : ""}>${escapeHtml(wifiOptionLabel(network))}</option>`).join("")
    : '<option value="">No networks found</option>';
  const hiddenClass = wifiControlsVisible() ? "" : " hidden";
  const connectDisabled = !networks.length || wifiBusy ? " disabled" : "";
  const rescanDisabled = wifiBusy ? " disabled" : "";
  return `
      <div class="wifi-select-wrap${hiddenClass}" id="wifi-select-wrap">
        <label class="wifi-select-label" for="wifi-ssid-select">Network</label>
        <div class="wifi-select-row">
          <select class="wifi-select" id="wifi-ssid-select" aria-label="Wi-Fi network"${networks.length ? "" : " disabled"}>${options}</select>
          <div class="wifi-actions">
            <button class="btn wifi-connect-btn" type="button" id="wifi-connect-btn"${connectDisabled}>Connect</button>
            <button class="btn secondary wifi-rescan-btn" type="button" id="wifi-rescan-btn"${rescanDisabled}>Rescan</button>
          </div>
        </div>
      </div>
  `;
}

function wifiCardHtml() {
  const info = wifiState || {};
  const available = Boolean(info.available);
  const powered = Boolean(info.powered);
  const { statusLabel, dotClass, themeClass, cardClass } = statusClasses(available, powered);
  const ssid = info.ssid || "";
  const connection = wifiConnectionName(info);
  const signal = wifiSignalLabel(info.signal);
  const ip = info.ip || "";
  const note = !available
    ? info.message || "Wi-Fi hardware was not detected on this host."
    : !powered
      ? "Wi-Fi is off. Turn it on to connect."
      : ssid
        ? ""
        : "Not connected to a wireless network.";
  const countLabel = !available
    ? "No adapter"
    : powered
      ? ssid
        ? `Connected to ${connection || ssid}`
        : "Not connected"
      : "Radio off";
  return `
    <article class="card usb-card wifi-card ${cardClass} ${themeClass}" id="wifi-card">
      <div class="card-head usb-head">
        <div class="icon-wrap">${iconMarkup("wifi")}</div>
        <h2>Wireless LAN</h2>
        <div class="status bt-status wifi-status ${dotClass}"><span class="dot ${dotClass}"></span>${statusLabel}</div>
      </div>
      ${activityLine(wifiLastActivity, connection || ssid || info.interface || "Wi-Fi")}
      <div class="wifi-summary" id="wifi-summary">
        <div class="wifi-summary-item">
          <span class="wifi-summary-label">Connection</span>
          <span class="wifi-summary-value" id="wifi-connection-name">${escapeHtml(connection || "—")}</span>
        </div>
        <div class="wifi-summary-item">
          <span class="wifi-summary-label">Interface</span>
          <span class="wifi-summary-value" id="wifi-interface">${escapeHtml(info.interface || "—")}</span>
        </div>
        <div class="wifi-summary-item">
          <span class="wifi-summary-label">IP address</span>
          <span class="wifi-summary-value" id="wifi-ip-address">${escapeHtml(ip || "—")}</span>
        </div>
        <div class="wifi-summary-item">
          <span class="wifi-summary-label">Signal</span>
          <span class="wifi-summary-value" id="wifi-signal">${escapeHtml(signal)}</span>
        </div>
      </div>
      ${note ? `<p class="bt-note">${escapeHtml(note)}</p>` : ""}
      <p class="bt-error" id="wifi-error"></p>
      ${wifiControlsHtml()}
      <div class="card-foot bt-foot">
        <div class="latency">${escapeHtml(countLabel)}</div>
        <label class="bt-switch${available ? "" : " disabled"}">
          <input type="checkbox" class="wifi-toggle-input" role="switch" aria-label="Toggle Wi-Fi" ${powered ? "checked" : ""} ${available ? "" : "disabled"}>
          <span class="bt-switch-track"><span class="bt-switch-thumb"></span></span>
          <span class="bt-switch-text">${statusLabel}</span>
        </label>
      </div>
    </article>
  `;
}

function renderWifiCard() {
  const card = document.querySelector("#usb-grid .wifi-card");
  if (!card) return;
  card.outerHTML = wifiCardHtml();
}

function renderTailscaleCard() {
  const card = document.getElementById("tailscale-card");
  if (!card) return;
  card.outerHTML = tailscaleCardHtml();
}

function tailscaleCardHtml() {
  const info = tailscaleState || {};
  const available = Boolean(info.available);
  const active = Boolean(info.active);
  const statusLabel = !available ? "Unavailable" : active ? "Active" : "Inactive";
  const dotClass = !available ? "unknown" : active ? "online" : "offline";
  const themeClass = !available ? "bt-unavailable" : active ? "bt-on" : "bt-off";
  const cardClass = !available ? "card-unknown" : active ? "card-online" : "card-offline";
  const hostname = info.hostname || "";
  const ip = info.ip || "";
  const peersOnline = Number.isFinite(Number(info.peers_online)) ? Number(info.peers_online) : 0;
  const peersTotal = Number.isFinite(Number(info.peers_total)) ? Number(info.peers_total) : 0;
  const peersLabel = info.summary || (peersTotal ? `${peersOnline} of ${peersTotal} online` : "—");
  const hostLabel = [hostname, ip].filter(Boolean).join(" · ") || "Tailscale";
  const note = !available
    ? info.message || "Tailscale is not installed on this host."
    : !active
      ? info.message || "Tailscale is inactive."
      : "";
  const toggleClass = `bt-switch tailscale-switch${available ? "" : " disabled"}${adminAuthenticated ? "" : " hidden"}`;
  const switchLabel = !available ? "Unavailable" : active ? "Active" : "Inactive";
  return `
    <article class="card usb-card wifi-card tailscale-card ${cardClass} ${themeClass}" id="tailscale-card">
      <div class="card-head usb-head">
        <div class="icon-wrap">${iconMarkup("tailscale")}</div>
        <h2>Tailscale</h2>
        <div class="status bt-status tailscale-status ${dotClass}"><span class="dot ${dotClass}"></span>${statusLabel}</div>
      </div>
      ${activityLine(tailscaleLastActivity, hostLabel)}
      <div class="wifi-summary tailscale-summary">
        <div class="wifi-summary-item">
          <span class="wifi-summary-label">Host</span>
          <span class="wifi-summary-value">${escapeHtml(hostname || "—")}</span>
        </div>
        <div class="wifi-summary-item">
          <span class="wifi-summary-label">IP address</span>
          <span class="wifi-summary-value">${escapeHtml(ip || "—")}</span>
        </div>
        <div class="wifi-summary-item">
          <span class="wifi-summary-label">Peers</span>
          <span class="wifi-summary-value">${escapeHtml(peersLabel)}</span>
        </div>
      </div>
      ${note ? `<p class="bt-note">${escapeHtml(note)}</p>` : ""}
      <p class="bt-error" id="tailscale-error"></p>
      <div class="card-foot bt-foot">
        <div class="latency">${escapeHtml(info.summary || statusLabel)}</div>
        <label class="${toggleClass}" id="tailscale-control">
          <input type="checkbox" class="tailscale-toggle-input" id="tailscale-toggle-input" role="switch" aria-label="Toggle Tailscale" ${active ? "checked" : ""} ${available ? "" : "disabled"}>
          <span class="bt-switch-track"><span class="bt-switch-thumb"></span></span>
          <span class="bt-switch-text">${switchLabel}</span>
        </label>
      </div>
    </article>
  `;
}

function syncTailscaleControls() {
  const control = document.getElementById("tailscale-control");
  if (!control) return;
  control.classList.toggle("hidden", !adminAuthenticated);
}

function syncWifiControls() {
  const wrap = document.getElementById("wifi-select-wrap");
  if (!wrap) return;
  wrap.classList.toggle("hidden", !wifiControlsVisible());
}

async function syncAdminSession() {
  adminAuthenticated = await checkAdminSession();
  syncWifiControls();
  syncTailscaleControls();
  applyInstaboxRefreshAccess();
}

function setWifiBusy(busy) {
  wifiBusy = busy;
  document.querySelectorAll("#wifi-connect-btn, #wifi-rescan-btn").forEach((button) => {
    button.disabled = busy;
  });
}

function setWifiError(message) {
  const target = document.getElementById("wifi-error");
  if (!target) return;
  target.textContent = message || "";
  target.classList.toggle("show", Boolean(message));
}

async function postWifiAction(url, body) {
  const headers = Object.assign({ "Content-Type": "application/json" }, await csrfHeader());
  const res = await fetch(url, {
    method: "POST",
    headers,
    credentials: "same-origin",
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(errorDetail(data.detail, "Wi-Fi request failed"));
  }
  return data;
}

async function connectWifi() {
  if (wifiBusy) return;
  const select = document.getElementById("wifi-ssid-select");
  const ssid = (select?.value || wifiSelectedSsid || "").trim();
  if (!ssid) return;
  const network = wifiNetworks().find((item) => item.ssid === ssid);
  let password = null;
  if (!network || (!network.saved && !network.active)) {
    const answer = window.prompt(`Enter the password for ${ssid}`, "");
    if (answer === null) return;
    password = answer;
  }
  setWifiBusy(true);
  setWifiError("");
  let errorMessage = "";
  try {
    const payload = { ssid };
    if (password !== null) payload.password = password;
    const data = await postWifiAction("/api/admin/wifi/connect", payload);
    if (data.wifi) wifiState = data.wifi;
    wifiSelectedSsid = ssid;
  } catch (err) {
    errorMessage = err.message || "Wi-Fi connection failed";
  }
  setWifiBusy(false);
  renderWifiCard();
  if (errorMessage) setWifiError(errorMessage);
  else loadDashboard(false);
}

async function rescanWifi() {
  if (wifiBusy) return;
  setWifiBusy(true);
  setWifiError("");
  let errorMessage = "";
  try {
    const data = await postWifiAction("/api/admin/wifi/rescan");
    if (data.wifi) wifiState = data.wifi;
  } catch (err) {
    errorMessage = err.message || "Wi-Fi rescan failed";
  }
  setWifiBusy(false);
  renderWifiCard();
  if (errorMessage) setWifiError(errorMessage);
  else loadDashboard(false);
}

function renderUsbDrives(drives, lastActivity) {
  const grid = document.getElementById("usb-grid");
  const toolbar = document.getElementById("usb-toolbar");
  if (!grid) return;
  if (toolbar) toolbar.style.display = "";
  if (!drives || drives.length === 0) {
    commitMarkup(grid, emptyUsbCard(lastActivity) + bluetoothCardHtml() + wifiCardHtml() + tailscaleCardHtml());
    return;
  }
  const html = drives.map((drive) => `
    <article class="card card-online usb-card">
      <div class="card-head usb-head">
        <div class="icon-wrap">${iconMarkup("usb")}</div>
        <h2>USB Drive</h2>
        <div class="status"><span class="dot online"></span>Mounted</div>
      </div>
      ${activityLine(lastActivity, drive.mountpoint)}
      <div class="usb-meta">
        <span>Label: ${escapeHtml(drive.label)}</span>
        <span>Firmware: ${escapeHtml(drive.firmware)}</span>
        <span>Used / Size: ${escapeHtml(drive.used)} / ${escapeHtml(drive.size)}</span>
        <span>Avail: ${escapeHtml(drive.avail || "—")}</span>
        <span>Use%: ${escapeHtml(drive.use_pct)}</span>
      </div>
      <div class="card-foot">
        <div class="latency">${escapeHtml(drive.fstype)} · ${escapeHtml(drive.device)}</div>
        <button class="btn danger usb-unmount" type="button" id="${usbButtonId(drive.device)}" data-device="${escapeAttr(drive.device)}" data-mountpoint="${escapeAttr(drive.mountpoint)}">Unmount</button>
      </div>
    </article>
  `).join("") + bluetoothCardHtml() + wifiCardHtml() + tailscaleCardHtml();
  commitMarkup(grid, html);
}

async function csrfHeader() {
  try {
    const res = await fetch("/api/auth/session", { cache: "no-store", credentials: "same-origin" });
    if (!res.ok) return {};
    const data = await res.json();
    if (!data.authenticated || !data.csrf_token) {
      adminAuthenticated = false;
      return {};
    }
    adminAuthenticated = true;
    return { "X-CSRF-Token": data.csrf_token };
  } catch (_err) {
    return {};
  }
}

function errorDetail(value, fallback = "USB operation failed") {
  if (!value) return fallback;
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.map((item) => item.msg || item).join("; ");
  if (typeof value === "object" && value.message) return String(value.message);
  return String(value);
}

function closeConfirm() {
  const overlay = document.getElementById("confirm-overlay");
  const error = document.getElementById("confirm-error");
  if (overlay) overlay.classList.add("hidden");
  if (error) {
    error.textContent = "";
    error.classList.remove("show");
  }
}

function showConfirmError(message) {
  const error = document.getElementById("confirm-error");
  if (!error) return;
  error.textContent = message;
  error.classList.add("show");
}

let confirmBusy = false;

function setConfirmAction(action, title, message, okLabel, danger) {
  const overlay = document.getElementById("confirm-overlay");
  const heading = document.getElementById("confirm-title");
  const text = document.getElementById("confirm-message");
  const ok = document.getElementById("confirm-ok");
  if (!overlay || !heading || !text || !ok) return;
  overlay.setAttribute("data-action", action);
  heading.textContent = title;
  text.textContent = message;
  ok.textContent = okLabel;
  ok.classList.toggle("danger", Boolean(danger));
  ok.disabled = false;
  overlay.classList.remove("hidden");
}

function confirmUnmount(device, mountpoint) {
  const overlay = document.getElementById("confirm-overlay");
  if (!overlay) return;
  overlay.setAttribute("data-device", device);
  overlay.setAttribute("data-mountpoint", mountpoint);
  setConfirmAction("unmount", "Unmount USB Drive", `Unmount ${device} from ${mountpoint}?`, "Unmount", true);
}

function confirmMount() {
  setConfirmAction("mount", "Mount USB Drive", "Mount USB drive at /mnt/usb?", "Mount", false);
}

function bindConfirmModal() {
  const overlay = document.getElementById("confirm-overlay");
  const ok = document.getElementById("confirm-ok");
  const cancel = document.getElementById("confirm-cancel");
  if (!overlay || !ok || !cancel) return;
  cancel.addEventListener("click", (event) => {
    event.preventDefault();
    if (!confirmBusy) closeConfirm();
  });
  overlay.addEventListener("click", (event) => {
    if (event.target === overlay && !confirmBusy) closeConfirm();
  });
  ok.addEventListener("click", async (event) => {
    event.preventDefault();
    if (confirmBusy) return;
    const action = overlay.getAttribute("data-action") || "unmount";
    const device = overlay.getAttribute("data-device") || "";
    const mountpoint = overlay.getAttribute("data-mountpoint") || "";
    confirmBusy = true;
    ok.disabled = true;
    try {
      if (action === "mount") {
        await mountDrive();
      } else {
        await unmountDrive(device, mountpoint);
      }
      closeConfirm();
    } catch (err) {
      showConfirmError(err.message || (action === "mount" ? "Mount failed" : "Unmount failed"));
    } finally {
      confirmBusy = false;
      ok.disabled = false;
    }
  });
}

function bindUsbGrid() {
  const grid = document.getElementById("usb-grid");
  if (!grid || grid.dataset.bound === "1") return;
  grid.dataset.bound = "1";
  grid.addEventListener("click", (event) => {
    const connectBtn = event.target.closest(".wifi-connect-btn");
    if (connectBtn) {
      event.preventDefault();
      event.stopPropagation();
      connectWifi();
      return;
    }
    const rescanBtn = event.target.closest(".wifi-rescan-btn");
    if (rescanBtn) {
      event.preventDefault();
      event.stopPropagation();
      rescanWifi();
      return;
    }
    const mountBtn = event.target.closest(".usb-mount");
    if (mountBtn) {
      event.preventDefault();
      event.stopPropagation();
      confirmMount();
      return;
    }
    const btn = event.target.closest(".usb-unmount");
    if (!btn) return;
    event.preventDefault();
    event.stopPropagation();
    confirmUnmount(btn.getAttribute("data-device") || "", btn.getAttribute("data-mountpoint") || "");
  });
  grid.addEventListener("change", (event) => {
    const select = event.target.closest("#wifi-ssid-select");
    if (select) {
      wifiSelectedSsid = select.value;
      return;
    }
    const bluetooth = event.target.closest(".bt-toggle-input");
    if (bluetooth) {
      setBluetoothPower(bluetooth.checked, bluetooth);
      return;
    }
    const wifi = event.target.closest(".wifi-toggle-input");
    if (wifi) {
      setWifiPower(wifi.checked, wifi);
      return;
    }
    const tailscale = event.target.closest(".tailscale-toggle-input");
    if (tailscale) setTailscaleActive(tailscale.checked, tailscale);
  });
}

async function unmountDrive(device, mountpoint) {
  const headers = Object.assign({ "Content-Type": "application/json" }, await csrfHeader());
  const res = await fetch("/api/usb/unmount", {
    method: "POST",
    headers,
    body: JSON.stringify({ device, mountpoint }),
    credentials: "same-origin",
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(errorDetail(data.detail, "Unmount failed"));
  }
  renderUsbDrives([], data.last_activity || "");
  await loadDashboard(true);
}

async function mountDrive() {
  const headers = Object.assign({ "Content-Type": "application/json" }, await csrfHeader());
  const res = await fetch("/api/usb/mount", {
    method: "POST",
    headers,
    credentials: "same-origin",
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(errorDetail(data.detail, "Mount failed"));
  }
  await loadDashboard(true);
}

async function setFeaturePower(url, enabled, input, errorId, fallback, body) {
  const error = document.getElementById(errorId);
  if (error) {
    error.textContent = "";
    error.classList.remove("show");
  }
  const switchEl = input ? input.closest(".bt-switch") : null;
  const switchText = switchEl ? switchEl.querySelector(".bt-switch-text") : null;
  const previousText = switchText ? switchText.textContent : "";
  if (input) {
    input.disabled = true;
    input.setAttribute("aria-busy", "true");
  }
  if (switchEl) switchEl.classList.add("busy");
  if (switchText) switchText.textContent = "Working…";
  try {
    const headers = Object.assign({ "Content-Type": "application/json" }, await csrfHeader());
    const res = await fetch(url, {
      method: "POST",
      headers,
      body: JSON.stringify(body || { enabled }),
      credentials: "same-origin",
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(errorDetail(data.detail, fallback));
    }
    if (url === "/api/bluetooth/power" && data.last_activity) {
      bluetoothLastActivity = data.last_activity;
    } else if (url === "/api/wifi/power" && data.last_activity) {
      wifiLastActivity = data.last_activity;
    } else if (url === "/api/admin/tailscale/toggle") {
      applyTailscaleToggleResponse(data);
      return;
    }
    await loadDashboard(true);
  } catch (err) {
    if (input) {
      input.checked = !enabled;
      input.disabled = false;
      input.removeAttribute("aria-busy");
    }
    if (switchEl) switchEl.classList.remove("busy");
    if (switchText) switchText.textContent = previousText;
    const target = document.getElementById(errorId);
    if (target) {
      target.textContent = err.message || fallback;
      target.classList.add("show");
    }
  }
}

function setBluetoothPower(enabled, input) {
  return setFeaturePower("/api/bluetooth/power", enabled, input, "bt-error", "Bluetooth update failed");
}

function setWifiPower(enabled, input) {
  return setFeaturePower("/api/wifi/power", enabled, input, "wifi-error", "Wi-Fi update failed");
}

function setTailscaleActive(active, input) {
  if (!active) {
    openTailscalePasswordModal(input);
    return Promise.resolve();
  }
  return setFeaturePower(
    "/api/admin/tailscale/toggle",
    true,
    input,
    "tailscale-error",
    "Tailscale update failed",
    { state: "on" }
  );
}

let tailscalePasswordBusy = false;
let tailscalePendingInput = null;

function setTailscaleCardError(message) {
  const error = document.getElementById("tailscale-error");
  if (!error) return;
  error.textContent = message || "";
  error.classList.toggle("show", Boolean(message));
}

function setTailscalePasswordError(message) {
  const error = document.getElementById("tailscale-password-error");
  if (!error) return;
  error.textContent = message || "";
  error.classList.toggle("show", Boolean(message));
}

function clearTailscalePasswordError() {
  setTailscalePasswordError("");
}

function setTailscalePasswordBusy(busy) {
  tailscalePasswordBusy = busy;
  const confirm = document.getElementById("tailscale-password-confirm");
  const cancel = document.getElementById("tailscale-password-cancel");
  const input = document.getElementById("tailscale-password-input");
  if (confirm) {
    confirm.disabled = busy;
    confirm.textContent = busy ? "Turning off…" : "Turn Off";
  }
  if (cancel) cancel.disabled = busy;
  if (input) input.disabled = busy;
}

function openTailscalePasswordModal(input) {
  const overlay = document.getElementById("tailscale-password-overlay");
  const password = document.getElementById("tailscale-password-input");
  if (!overlay || !password) {
    if (input) input.checked = true;
    setTailscaleCardError("Password confirmation is unavailable. Tailscale remains active.");
    return;
  }
  tailscalePendingInput = input || null;
  clearTailscalePasswordError();
  setTailscaleCardError("");
  password.value = "";
  setTailscalePasswordBusy(false);
  overlay.classList.remove("hidden");
  requestAnimationFrame(() => password.focus());
}

function revertTailscaleSwitch() {
  if (tailscalePendingInput) tailscalePendingInput.checked = true;
}

function closeTailscalePasswordModal() {
  const overlay = document.getElementById("tailscale-password-overlay");
  const password = document.getElementById("tailscale-password-input");
  if (overlay) overlay.classList.add("hidden");
  if (password) password.value = "";
  clearTailscalePasswordError();
  setTailscalePasswordBusy(false);
  tailscalePendingInput = null;
}

function cancelTailscalePassword() {
  if (tailscalePasswordBusy) return;
  revertTailscaleSwitch();
  closeTailscalePasswordModal();
  setTailscaleCardError("Tailscale remains active. Turning it off was cancelled.");
}

function applyTailscaleToggleResponse(data) {
  if (data && data.tailscale) tailscaleState = data.tailscale;
  if (data && data.last_activity) tailscaleLastActivity = data.last_activity;
  renderTailscaleCard();
}

async function turnTailscaleOff(password) {
  const headers = Object.assign({ "Content-Type": "application/json" }, await csrfHeader());
  const res = await fetch("/api/admin/tailscale/toggle", {
    method: "POST",
    headers,
    body: JSON.stringify({ state: "off", password }),
    credentials: "same-origin",
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(errorDetail(data.detail, "Tailscale could not be turned off."));
  }
  applyTailscaleToggleResponse(data);
}

async function submitTailscalePassword() {
  if (tailscalePasswordBusy) return;
  const passwordEl = document.getElementById("tailscale-password-input");
  const password = passwordEl ? passwordEl.value : "";
  if (!password.trim()) {
    setTailscalePasswordError("Admin password is required.");
    if (passwordEl) passwordEl.focus();
    return;
  }
  clearTailscalePasswordError();
  setTailscalePasswordBusy(true);
  try {
    await turnTailscaleOff(password);
    closeTailscalePasswordModal();
  } catch (err) {
    const message = err.message || "Tailscale could not be turned off.";
    revertTailscaleSwitch();
    setTailscalePasswordError(message);
    setTailscaleCardError(message);
    if (passwordEl) {
      passwordEl.focus();
      passwordEl.select();
    }
  } finally {
    setTailscalePasswordBusy(false);
  }
}

function bindTailscalePasswordModal() {
  const overlay = document.getElementById("tailscale-password-overlay");
  const confirm = document.getElementById("tailscale-password-confirm");
  const cancel = document.getElementById("tailscale-password-cancel");
  const password = document.getElementById("tailscale-password-input");
  if (!overlay || !confirm || !cancel || !password) return;
  cancel.addEventListener("click", (event) => {
    event.preventDefault();
    cancelTailscalePassword();
  });
  overlay.addEventListener("click", (event) => {
    if (event.target === overlay) cancelTailscalePassword();
  });
  confirm.addEventListener("click", (event) => {
    event.preventDefault();
    submitTailscalePassword();
  });
  password.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      submitTailscalePassword();
    } else if (event.key === "Escape") {
      event.preventDefault();
      cancelTailscalePassword();
    }
  });
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function escapeAttr(value) {
  return escapeHtml(value).replace(/'/g, "&#39;");
}

let pendingRetry = 0;
let dashboardInFlight = false;
let dashboardAuthenticated = false;

function showUserGate(showGate) {
  const gate = document.getElementById("user-login-gate");
  const app = document.getElementById("dashboard-app");
  if (gate) gate.classList.toggle("hidden", !showGate);
  if (app) app.classList.toggle("hidden", showGate);
}

function applyUserIdentity(user) {
  const username = user && user.username ? String(user.username) : "";
  const greeting = document.getElementById("user-greeting");
  const logoutBtn = document.getElementById("user-logout-btn");
  if (greeting) {
    greeting.textContent = username ? `Welcome, ${username}` : "Welcome";
    greeting.classList.toggle("hidden", !username);
  }
  if (logoutBtn) logoutBtn.classList.toggle("hidden", !dashboardAuthenticated);
}

async function fetchUserSession() {
  try {
    const res = await fetch("/api/user/session", { cache: "no-store", credentials: "same-origin" });
    if (!res.ok) return { authenticated: false };
    return await res.json();
  } catch (_err) {
    return { authenticated: false };
  }
}

async function enterDashboard(user) {
  dashboardAuthenticated = true;
  showUserGate(false);
  applyUserIdentity(user || {});
  await syncAdminSession();
  await loadDashboard(false);
}

async function initAccess() {
  const session = await fetchUserSession();
  if (session.authenticated) {
    await enterDashboard(session.user || {});
    return;
  }
  dashboardAuthenticated = false;
  applyUserIdentity(null);
  showUserGate(true);
}

function bindUserLogin() {
  const form = document.getElementById("user-login-form");
  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const errorEl = document.getElementById("user-login-error");
      if (errorEl) {
        errorEl.textContent = "";
        errorEl.classList.remove("show");
      }
      const button = form.querySelector("button[type='submit']");
      if (button) button.disabled = true;
      try {
        const res = await fetch("/api/user/login", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "same-origin",
          body: JSON.stringify({ email: form.email.value, pin: form.pin.value })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.detail || "Sign in failed.");
        form.reset();
        await enterDashboard(data.user || {});
      } catch (err) {
        if (errorEl) {
          errorEl.textContent = err.message || "Sign in failed.";
          errorEl.classList.add("show");
        }
      } finally {
        if (button) button.disabled = false;
      }
    });
  }
  const logoutBtn = document.getElementById("user-logout-btn");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", async () => {
      try {
        await fetch("/api/user/logout", { method: "POST", credentials: "same-origin" });
      } catch (_err) {}
      window.location.reload();
    });
  }
}

async function loadDashboard(refresh = false) {
  if (!dashboardAuthenticated) return;
  if (dashboardInFlight) return;
  if (!refresh && document.hidden) return;
  dashboardInFlight = true;
  try {
    if (refresh) {
      await Promise.all([
        fetch("/api/status?refresh=true", { cache: "no-store" }),
        fetch("/api/websites/status?refresh=true", { cache: "no-store" })
      ]);
    }
    const res = await fetch(`/api/dashboard${refresh ? "?refresh=true" : ""}`, { cache: "no-store" });
    if (res.status === 401) {
      dashboardAuthenticated = false;
      applyUserIdentity(null);
      showUserGate(true);
      return;
    }
    if (!res.ok) throw new Error("offline");
    const data = await res.json();
    applyServerInfo(data.server);
    applySummary(data.summary);
    applyMetrics(data.metrics);
    applyFreellmUsage(data.freellm_usage);
    instaboxFreellmapi = data.freellmapi || null;
    renderInstaboxStatus(data.instabox, instaboxFreellmapi);
    instaboxNextcloud = data.nextcloud || null;
    renderInstaboxRasp2ncStatus(data.instabox_rasp2nc, data.nextcloud);
    renderCards("app-grid", data.apps || [], data.statuses || [], "No applications registered yet.", "Open Application");
    renderCards("website-grid", data.websites || [], data.website_statuses || [], "No personal websites registered yet.", "Open Website");
    bluetoothState = data.server?.bluetooth || null;
    bluetoothLastActivity = data.server?.bluetooth_last_activity || "";
    wifiState = data.server?.wifi || null;
    wifiLastActivity = data.server?.wifi_last_activity || "";
    tailscaleState = data.server?.tailscale || data.tailscale || null;
    tailscaleLastActivity = data.server?.tailscale_last_activity || "";
    renderUsbDrives(data.server?.usb_drives || [], data.server?.usb_last_activity || "");
    const waiting = [...(data.statuses || []), ...(data.website_statuses || [])]
      .some((item) => item.status === "unknown" && item.message === "Waiting for first check");
    if (waiting) {
      clearTimeout(pendingRetry);
      pendingRetry = setTimeout(() => loadDashboard(false), 1200);
    }
  } catch (_err) {
    document.getElementById("server-status").textContent = "Offline";
    document.getElementById("server-dot").className = "dot offline";
  } finally {
    dashboardInFlight = false;
  }
}

async function checkAdminSession() {
  try {
    const res = await fetch("/api/auth/session", { cache: "no-store", credentials: "same-origin" });
    if (!res.ok) return false;
    const data = await res.json();
    return data.authenticated === true;
  } catch (_err) {
    return false;
  }
}

document.getElementById("refresh-btn").addEventListener("click", () => {
  loadDashboard(true);
});

let deferredPrompt = null;
const installBtn = document.getElementById("install-btn");
window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  deferredPrompt = event;
  installBtn.classList.remove("hidden");
});
installBtn.addEventListener("click", async () => {
  if (!deferredPrompt) return;
  deferredPrompt.prompt();
  await deferredPrompt.userChoice;
  deferredPrompt = null;
  installBtn.classList.add("hidden");
});

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").catch(() => {});
}

bindUsbGrid();
bindConfirmModal();
bindTailscalePasswordModal();
bindInstaboxRefresh();
renderStatIcons();
renderClock();
setInterval(() => {
  if (!document.hidden) renderClock();
}, 1000);
initTheme();
bindUserLogin();
initAccess();
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && dashboardAuthenticated) {
    syncAdminSession();
    loadDashboard(false);
  }
});
setInterval(() => {
  if (!document.hidden && dashboardAuthenticated) loadDashboard(false);
}, 30000);
