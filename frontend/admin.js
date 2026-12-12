let csrfToken = "";
let lastApps = [];
let lastWebsites = [];
let lastRunCommands = [];
let lastReminders = [];
let lastTelegramRecipients = [];
let lastHealthTimeline = null;
let lastAnalyzeBackups = [];
let healthResizeBound = false;

function show(el, on) {
  el.classList.toggle("hidden", !on);
}

function setAlert(id, message) {
  const el = document.getElementById(id);
  el.textContent = message || "";
  el.classList.toggle("show", Boolean(message));
}

async function api(path, options = {}) {
  const headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
  if (csrfToken && options.method && options.method !== "GET") {
    headers["X-CSRF-Token"] = csrfToken;
  }
  const res = await fetch(path, Object.assign({}, options, { headers, credentials: "same-origin" }));
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Request failed");
  }
  if (data.csrf_token) csrfToken = data.csrf_token;
  return data;
}

async function refreshSession() {
  const data = await api("/api/auth/session");
  csrfToken = data.csrf_token || csrfToken;
  return data;
}

function fillForm(entry, kind) {
  const form = document.getElementById("app-form");
  form.id.value = entry?.id || "";
  form.kind.value = kind;
  form.name.value = entry?.name || "";
  form.description.value = entry?.description || "";
  form.url.value = entry?.url || "";
  const defaultIcon = kind === "website" ? "globe" : "layout-grid";
  form.icon.value = entry?.icon && !String(entry.icon).startsWith("custom:") ? entry.icon : defaultIcon;
  if (entry?.icon && String(entry.icon).startsWith("custom:")) {
    const option = document.createElement("option");
    option.value = entry.icon;
    option.textContent = "Custom icon";
    option.selected = true;
    form.icon.appendChild(option);
  }
  form.health_url.value = entry?.health_url || "";
  form.health_method.value = entry?.health_method || (kind === "website" ? "https" : "http");
  form.health_port.value = entry?.health_port || "";
  form.display_order.value = entry?.id
    ? (entry.display_order || 0)
    : nextDisplayOrder(kind === "website" ? lastWebsites : lastApps);
  form.monitoring_enabled.checked = entry?.monitoring_enabled !== false;
  form.visible.checked = entry?.visible !== false;
  const noun = kind === "website" ? "website" : "application";
  document.getElementById("modal-title").textContent = entry?.id ? `Edit ${noun}` : `Add ${noun}`;
  document.getElementById("url-label").firstChild.textContent = kind === "website" ? "Website URL " : "Application URL ";
  form.url.placeholder = kind === "website" ? "https://saladimu.my.id" : "http://127.0.0.1:8081";
  setAlert("form-error", "");
  updateOrderNote();
}

function currentItems(kind) {
  return kind === "website" ? lastWebsites : lastApps;
}

function nextDisplayOrder(items) {
  return (items || []).reduce((max, item) => Math.max(max, Number(item.display_order) || 0), 0) + 1;
}

function updateOrderNote() {
  const form = document.getElementById("app-form");
  const note = document.getElementById("order-note");
  if (!form || !note) return;
  const items = currentItems(form.kind.value || "application");
  const currentId = form.id.value;
  const desired = Number(form.display_order.value || 0);
  const taken = (items || [])
    .filter((item) => String(item.id) !== String(currentId))
    .map((item) => Number(item.display_order) || 0);
  if (desired > 0 && taken.includes(desired)) {
    note.textContent = `Order ${desired} is already used. Saving will insert here and shift later items down.`;
    note.classList.remove("hidden");
    return;
  }
  note.textContent = "";
  note.classList.add("hidden");
}

function renderTable(targetId, items, kind) {
  const body = document.getElementById(targetId);
  const isApp = kind === "application";
  const hasCommands = lastRunCommands.length > 0;
  const commandOptions = lastRunCommands
    .map((command) => `<option value="${command.id}">${escapeHtml(command.name)}</option>`)
    .join("");
  body.innerHTML = (items || []).map((entry) => `
    <tr class="${entry.visible ? "" : "is-hidden"}">
      <td><strong>${escapeHtml(entry.name)}</strong><br><span class="muted">${escapeHtml(entry.description || "")}</span></td>
      <td>${escapeHtml(entry.url)}</td>
      <td>${escapeHtml(entry.health_method)} ${escapeHtml(entry.health_url || "")}<br><span class="muted">${entry.monitoring_enabled ? "Monitoring on" : "Monitoring off"}</span></td>
      ${isApp ? `<td>
        <select class="run-command" data-run-select="${entry.id}" ${hasCommands ? "" : "disabled"}>
          <option value="">${hasCommands ? "Select command…" : "No saved commands"}</option>
          ${commandOptions}
        </select>
      </td>
      <td><button class="btn" data-run="${entry.id}" type="button" ${hasCommands ? "" : "disabled"}>RUN</button></td>` : ""}
      <td>
        <label class="visibility-toggle">
          <input type="checkbox" data-kind="${kind}" data-visible="${entry.id}" ${entry.visible ? "checked" : ""}>
          ${entry.visible ? "Shown" : "Hidden"}
        </label>
      </td>
      <td>${entry.display_order}</td>
      <td class="actions">
        <button class="btn secondary" data-kind="${kind}" data-edit="${entry.id}">Edit</button>
        <button class="btn danger" data-kind="${kind}" data-delete="${entry.id}">Delete</button>
      </td>
    </tr>
  `).join("") || `<tr><td colspan="${isApp ? 8 : 6}" class="muted">No ${kind === "website" ? "websites" : "applications"} yet.</td></tr>`;
}

async function loadAdminLists() {
  const [appsData, sitesData, commandsData] = await Promise.all([
    api("/api/admin/apps"),
    api("/api/admin/websites"),
    api("/api/admin/run-commands")
  ]);
  lastApps = appsData.apps || [];
  lastWebsites = sitesData.websites || [];
  lastRunCommands = commandsData.commands || [];
  renderTable("app-table", lastApps, "application");
  renderTable("website-table", lastWebsites, "website");
  renderRunCommands();
  setAlert("run-error", "");
  setAlert("run-ok", "");
}

function renderRunCommands() {
  const body = document.getElementById("run-command-table");
  body.innerHTML = lastRunCommands.map((command) => `
    <tr>
      <td><strong>${escapeHtml(command.name)}</strong></td>
      <td class="command-text">${escapeHtml(command.command)}</td>
      <td class="actions">
        <button class="btn secondary" data-edit-command="${command.id}" type="button">Edit</button>
        <button class="btn danger" data-delete-command="${command.id}" type="button">Delete</button>
      </td>
    </tr>
  `).join("") || `<tr><td colspan="3" class="muted">No saved commands yet.</td></tr>`;
}

function formatCount(value) {
  return (Number(value) || 0).toLocaleString();
}

function chartSvgNode(name, attrs = {}, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", name);
  Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
  if (text != null) node.textContent = text;
  return node;
}

function niceStep(value) {
  const safe = Math.max(Number(value) || 0, 1);
  const power = Math.pow(10, Math.floor(Math.log10(safe)));
  const fraction = safe / power;
  let nice = 10;
  if (fraction <= 1) nice = 1;
  else if (fraction <= 2) nice = 2;
  else if (fraction <= 5) nice = 5;
  return Math.max(1, nice * power);
}

function renderHealthChart(timeline) {
  const svg = document.getElementById("health-chart");
  const wrap = document.getElementById("health-chart-wrap");
  const empty = document.getElementById("health-chart-empty");
  if (!svg || !wrap || !empty) return;
  lastHealthTimeline = timeline;
  if (!healthResizeBound) {
    healthResizeBound = true;
    let resizeTimer = 0;
    window.addEventListener("resize", () => {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(() => renderHealthChart(lastHealthTimeline), 120);
    });
  }
  const days = Array.isArray(timeline) ? timeline : [];
  const totals = days.reduce((acc, day) => {
    acc.online += Number(day.online) || 0;
    acc.offline += Number(day.offline) || 0;
    acc.unknown += Number(day.unknown) || 0;
    return acc;
  }, { online: 0, offline: 0, unknown: 0 });
  ["online", "offline", "unknown"].forEach((key) => {
    const target = document.getElementById(`hh-${key}`);
    if (target) target.textContent = formatCount(totals[key]);
  });
  svg.innerHTML = "";
  const maxTotal = days.reduce(
    (max, day) => Math.max(max, (Number(day.online) || 0) + (Number(day.offline) || 0) + (Number(day.unknown) || 0)),
    0
  );
  if (!days.length || maxTotal === 0) {
    empty.hidden = false;
    svg.setAttribute("viewBox", "0 0 720 190");
    svg.setAttribute("height", "190");
    return;
  }
  empty.hidden = true;
  const width = Math.max(280, wrap.clientWidth || 720);
  const height = width < 480 ? 170 : 200;
  const margin = { top: 12, right: 12, bottom: 26, left: 38 };
  const plotWidth = width - margin.left - margin.right;
  const plotHeight = height - margin.top - margin.bottom;
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("height", String(height));
  const step = niceStep(maxTotal / 4);
  const top = step * Math.max(1, Math.ceil(maxTotal / step));
  const yScale = (value) => margin.top + (1 - value / top) * plotHeight;
  const slot = plotWidth / days.length;
  const barWidth = Math.min(46, slot * 0.62);

  const group = chartSvgNode("g");
  for (let value = 0; value <= top; value += step) {
    const y = yScale(value);
    group.appendChild(chartSvgNode("line", {
      x1: margin.left, y1: y, x2: margin.left + plotWidth, y2: y, class: "chart-grid",
    }));
    group.appendChild(chartSvgNode("text", {
      x: margin.left - 8, y: y + 4, class: "chart-axis", "text-anchor": "end",
    }, formatCount(value)));
  }
  days.forEach((day, index) => {
    const x = margin.left + slot * index + (slot - barWidth) / 2;
    let cursor = yScale(0);
    [["online", "online"], ["offline", "offline"], ["unknown", "unknown"]].forEach(([key, cls]) => {
      const count = Number(day[key]) || 0;
      if (!count) return;
      const barHeight = (count / top) * plotHeight;
      const rect = chartSvgNode("rect", {
        x: x.toFixed(1),
        y: (cursor - barHeight).toFixed(1),
        width: barWidth.toFixed(1),
        height: barHeight.toFixed(1),
        rx: 2,
        class: `health-bar ${cls}`,
      });
      rect.appendChild(chartSvgNode("title", {}, `${day.day}: ${formatCount(count)} ${key}`));
      group.appendChild(rect);
      cursor -= barHeight;
    });
    const date = new Date(`${day.day}T00:00:00`);
    const label = Number.isNaN(date.getTime())
      ? day.day.slice(5)
      : date.toLocaleDateString([], { weekday: "short" });
    group.appendChild(chartSvgNode("text", {
      x: margin.left + slot * index + slot / 2,
      y: height - 6,
      class: "chart-axis",
      "text-anchor": "middle",
    }, label));
  });
  svg.appendChild(group);
}

function renderHealthHistoryStats(stats) {
  if (!stats) return;
  const sizeEl = document.getElementById("db-size");
  const countEl = document.getElementById("health-history-count");
  const pathEl = document.getElementById("db-backup-path");
  if (sizeEl) sizeEl.textContent = stats.db_size_formatted || "—";
  if (countEl) countEl.textContent = formatCount(stats.health_history_count);
  if (pathEl) pathEl.textContent = stats.backup_dir || "—";
  renderHealthChart(stats.health_history_timeline);
  renderBackupOptions(stats.backups);
  renderAnalyzeOptions(stats.analyze_backups);
}

function formatBackupTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString();
}

function renderBackupOptions(backups) {
  const select = document.getElementById("db-restore-select");
  if (!select) return;
  const previous = select.value;
  select.innerHTML = "";
  if (!Array.isArray(backups) || !backups.length) {
    const option = document.createElement("option");
    option.value = "";
    option.textContent = "No stored backups";
    select.appendChild(option);
    return;
  }
  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = "Select a stored backup…";
  select.appendChild(placeholder);
  backups.forEach((backup) => {
    const option = document.createElement("option");
    option.value = backup.filename;
    const created = formatBackupTime(backup.created_at);
    option.textContent = `${backup.filename} (${backup.size_formatted}${created ? `, ${created}` : ""})`;
    select.appendChild(option);
  });
  if (previous && backups.some((backup) => backup.filename === previous)) {
    select.value = previous;
  }
}

function renderAnalyzeOptions(backups) {
  const select = document.getElementById("db-analyze-select");
  if (!select) return;
  const previous = select.value === "" ? null : lastAnalyzeBackups[Number(select.value)];
  const previousKey = previous ? `${previous.directory}\u0000${previous.filename}` : "";
  lastAnalyzeBackups = Array.isArray(backups) ? backups : [];
  select.innerHTML = "";
  if (!lastAnalyzeBackups.length) {
    const option = document.createElement("option");
    option.value = "";
    option.textContent = "No analyzable backups";
    select.appendChild(option);
    return;
  }
  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = "Select a backup file…";
  select.appendChild(placeholder);
  lastAnalyzeBackups.forEach((backup, index) => {
    const option = document.createElement("option");
    option.value = String(index);
    const created = formatBackupTime(backup.created_at);
    const kind = backup.kind ? `, ${backup.kind}` : "";
    option.textContent = `${backup.filename} (${backup.size_formatted}${kind}${created ? `, ${created}` : ""})`;
    select.appendChild(option);
  });
  if (previousKey) {
    const index = lastAnalyzeBackups.findIndex(
      (backup) => `${backup.directory}\u0000${backup.filename}` === previousKey
    );
    if (index >= 0) select.value = String(index);
  }
}

function formatAnalysisDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleString();
}

function analysisBadge(value) {
  const ok = String(value || "").toLowerCase() === "ok";
  return `<span class="${ok ? "analysis-ok" : "analysis-bad"}">${escapeHtml(value || "unknown")}</span>`;
}

function renderAnalysisTables(tables) {
  if (!Array.isArray(tables) || !tables.length) {
    return `<p class="muted">No user tables found.</p>`;
  }
  const rows = tables.map((table) => `<tr>
    <td>${escapeHtml(table.name)}</td>
    <td>${table.rows == null ? "—" : formatCount(table.rows)}</td>
  </tr>`).join("");
  return `<div class="analysis-table-wrap"><table class="table analysis-table">
    <thead><tr><th>Table</th><th>Rows</th></tr></thead>
    <tbody>${rows}</tbody>
  </table></div>`;
}

function renderHealthHistorySummary(health) {
  if (!health) {
    return `<p class="muted">No health_history table in this backup.</p>`;
  }
  const statuses = health.status_counts && Object.keys(health.status_counts).length
    ? Object.entries(health.status_counts)
      .map(([status, count]) => `${escapeHtml(status)}: ${formatCount(count)}`)
      .join(", ")
    : "—";
  const latency = health.latency_ms
    ? `${health.latency_ms.average == null ? "—" : `${health.latency_ms.average} ms avg`} · ${health.latency_ms.min == null ? "—" : `${health.latency_ms.min} ms min`} · ${health.latency_ms.max == null ? "—" : `${health.latency_ms.max} ms max`}`
    : "—";
  const span = health.first_checked_at || health.last_checked_at
    ? `${formatAnalysisDate(health.first_checked_at)} → ${formatAnalysisDate(health.last_checked_at)}`
    : "—";
  return `<div class="analysis-meta">
    <span>Health rows: <strong>${formatCount(health.rows)}</strong></span>
    <span>Date span: ${escapeHtml(span)}</span>
    <span>Status: ${statuses}</span>
    <span>Latency: ${escapeHtml(latency)}</span>
  </div>`;
}

function analysisSummaryInline(analysis) {
  if (!analysis) return "—";
  if (analysis.kind === "sqlite") {
    const health = analysis.health_history
      ? `${formatCount(analysis.health_history.rows)} health rows`
      : "no health history";
    return `Integrity ${analysis.integrity} · ${formatCount(analysis.table_count)} tables · ${health}`;
  }
  if (analysis.kind === "sql") {
    const sql = analysis.sql || {};
    return `${formatCount(sql.statements)} statements · ${formatCount(sql.inserts)} inserts`;
  }
  return analysis.note || "Nested archive";
}

function renderNestedAnalysisDetails(members) {
  const analyzed = (members || []).filter((member) => member.analysis);
  if (!analyzed.length) return "";
  return analyzed.map((member) => {
    const analysis = member.analysis;
    let body = "";
    if (analysis.kind === "sqlite") {
      body = `<div class="analysis-meta">
        <span>Integrity: ${analysisBadge(analysis.integrity)}</span>
        <span>Database size: <strong>${escapeHtml(analysis.db_size_formatted || "—")}</strong></span>
      </div>`;
      body += renderHealthHistorySummary(analysis.health_history);
      body += renderAnalysisTables(analysis.tables);
    } else if (analysis.kind === "sql") {
      const sql = analysis.sql || {};
      const insertTables = sql.insert_tables && Object.keys(sql.insert_tables).length
        ? Object.entries(sql.insert_tables)
          .map(([name, count]) => `${escapeHtml(name)}: ${formatCount(count)}`)
          .join(", ")
        : "—";
      body = `<div class="analysis-meta">
        <span>Statements: <strong>${formatCount(sql.statements)}</strong></span>
        <span>Inserts: <strong>${formatCount(sql.inserts)}</strong></span>
        <span>Insert rows by table: ${insertTables}</span>
      </div>`;
    } else {
      body = `<p class="muted">${escapeHtml(analysis.note || "")}</p>`;
    }
    return `<div class="analysis-nested"><strong>${escapeHtml(member.name)}</strong>${body}</div>`;
  }).join("");
}

function renderAnalyzeResult(data) {
  const container = document.getElementById("db-analyze-result");
  if (!container) return;
  const kindLabels = { sqlite: "SQLite database", sql: "SQL dump", tar: "tar.gz archive" };
  const kind = kindLabels[data.kind] || data.kind || "backup";
  let html = `<div class="analysis-head">
    <strong>${escapeHtml(data.filename || "backup")}</strong>
    <span class="analysis-kind">${escapeHtml(kind)}</span>
  </div>`;
  html += `<div class="analysis-meta">
    <span>Archive size: ${escapeHtml(data.archive_size_formatted || "—")}</span>
    <span>Analyzed: ${escapeHtml(formatAnalysisDate(data.analyzed_at))}</span>
  </div>`;
  if (data.kind === "sqlite") {
    html += `<div class="analysis-meta">
      <span>Database size: <strong>${escapeHtml(data.db_size_formatted || "—")}</strong></span>
      <span>Integrity: ${analysisBadge(data.integrity)}</span>
      <span>Tables: <strong>${formatCount(data.table_count)}</strong></span>
      <span>Dashboard DB: <strong>${data.is_dashboard_database ? "yes" : "no"}</strong></span>
    </div>`;
    html += `<h4 class="analysis-subhead">health_history</h4>`;
    html += renderHealthHistorySummary(data.health_history);
    html += `<h4 class="analysis-subhead">Tables</h4>`;
    html += renderAnalysisTables(data.tables);
  } else if (data.kind === "sql") {
    const sql = data.sql || {};
    const created = Array.isArray(sql.created_tables) && sql.created_tables.length
      ? sql.created_tables.map((name) => escapeHtml(name)).join(", ")
      : "—";
    html += `<div class="analysis-meta">
      <span>Statements: <strong>${formatCount(sql.statements)}</strong></span>
      <span>Inserts: <strong>${formatCount(sql.inserts)}</strong></span>
      <span>Created tables: ${created}</span>
    </div>`;
    if (sql.insert_tables && Object.keys(sql.insert_tables).length) {
      const rows = Object.entries(sql.insert_tables)
        .map(([name, count]) => `<tr><td>${escapeHtml(name)}</td><td>${formatCount(count)}</td></tr>`)
        .join("");
      html += `<div class="analysis-table-wrap"><table class="table analysis-table">
        <thead><tr><th>Table</th><th>Insert statements</th></tr></thead>
        <tbody>${rows}</tbody>
      </table></div>`;
    } else {
      html += `<p class="muted">No INSERT statements found.</p>`;
    }
    if (sql.truncated) {
      html += `<p class="analysis-note">Scan stopped at the size limit; counts are partial.</p>`;
    }
  } else if (data.kind === "tar") {
    const members = Array.isArray(data.members) ? data.members : [];
    html += `<div class="analysis-meta">
      <span>Members: <strong>${formatCount(data.member_count)}</strong></span>
      <span>Analyzed files: <strong>${formatCount(members.filter((member) => member.analysis).length)}</strong></span>
    </div>`;
    const rows = members.map((member) => {
      let result = "—";
      if (member.error) {
        result = `<span class="analysis-bad">${escapeHtml(member.error)}</span>`;
      } else if (member.analysis) {
        result = escapeHtml(analysisSummaryInline(member.analysis));
      } else if (member.safe === false) {
        result = `<span class="analysis-bad">Unsafe path; skipped</span>`;
      }
      return `<tr>
        <td class="analysis-member">${escapeHtml(member.name)}</td>
        <td>${escapeHtml(member.size_formatted || "—")}</td>
        <td>${escapeHtml(member.kind || "other")}</td>
        <td>${result}</td>
      </tr>`;
    }).join("");
    html += rows
      ? `<div class="analysis-table-wrap"><table class="table analysis-table">
          <thead><tr><th>Member</th><th>Size</th><th>Type</th><th>Result</th></tr></thead>
          <tbody>${rows}</tbody>
        </table></div>`
      : `<p class="muted">Archive has no members.</p>`;
    if (data.members_truncated) {
      html += `<p class="analysis-note">Only the first ${formatCount(members.length)} members are shown.</p>`;
    }
    html += renderNestedAnalysisDetails(members);
  }
  container.innerHTML = html;
  container.classList.remove("hidden");
}

function backupFilenameFromResponse(res) {
  const header = res.headers.get("Content-Disposition") || "";
  const match = /filename="?([^";]+)"?/i.exec(header);
  if (match) {
    try {
      return decodeURIComponent(match[1]);
    } catch (_err) {
      return match[1];
    }
  }
  const stamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-");
  return `dashboard-${stamp}.db.gz`;
}

async function loadHealthHistoryStats() {
  const data = await api("/api/admin/health-history/stats");
  renderHealthHistoryStats(data);
  return data;
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function openModal(entry, kind) {
  fillForm(entry, kind);
  show(document.getElementById("modal"), true);
}

function closeModal() {
  show(document.getElementById("modal"), false);
}

function sectionStateKey(name) {
  return `admin-section-${name}`;
}

function setSectionCollapsed(section, collapsed) {
  section.classList.toggle("is-collapsed", collapsed);
  const toggle = section.querySelector(".section-toggle");
  if (toggle) toggle.setAttribute("aria-expanded", collapsed ? "false" : "true");
  const name = section.getAttribute("data-section");
  if (name) localStorage.setItem(sectionStateKey(name), collapsed ? "1" : "0");
}

function initCollapsibleSections() {
  document.querySelectorAll(".admin-section[data-section]").forEach((section) => {
    const name = section.getAttribute("data-section");
    const stored = localStorage.getItem(sectionStateKey(name));
    setSectionCollapsed(section, stored === "1");
    const toggle = section.querySelector(".section-toggle");
    if (!toggle || toggle.dataset.bound === "1") return;
    toggle.dataset.bound = "1";
    toggle.addEventListener("click", () => {
      setSectionCollapsed(section, !section.classList.contains("is-collapsed"));
    });
  });
}

async function loadAlertSettings() {
  const data = await api("/api/admin/alerts");
  const form = document.getElementById("alert-form");
  form.alert_enabled.checked = Boolean(data.alert_enabled);
  form.telegram_bot_token.value = "";
  form.telegram_bot_token.placeholder = data.telegram_configured ? "Saved. Leave blank to keep." : "Leave blank to keep current";
  form.telegram_chat_id.value = data.telegram_chat_id || "";
  form.webhook_url.value = data.webhook_url || "";
  form.fail_threshold.value = data.fail_threshold || 2;
  form.timezone.value = data.timezone || "UTC";
  form.quiet_start.value = data.quiet_start || "";
  form.quiet_end.value = data.quiet_end || "";
  const reminderTimezone = document.getElementById("reminder-timezone");
  if (reminderTimezone) {
    const telegram = data.telegram_configured ? "Telegram is configured." : "Telegram is not configured yet.";
    reminderTimezone.textContent = `Reminders use ${data.timezone || "UTC"} time. ${telegram}`;
  }
  setAlert("alert-error", "");
  setAlert("alert-ok", "");
}

async function enterAdmin(username) {
  document.getElementById("admin-user").textContent = username;
  show(document.getElementById("login-panel"), false);
  show(document.getElementById("admin-panel"), true);
  // Clear all section states to start with all sections collapsed
  document.querySelectorAll(".admin-section[data-section]").forEach((section) => {
    const name = section.getAttribute("data-section");
    if (name) {
      localStorage.removeItem(sectionStateKey(name));
      setSectionCollapsed(section, true);
    }
  });
  // Now initialize with the cleared state
  initCollapsibleSections();
  await loadAdminLists();
  await loadAlertSettings();
  await loadHealthcheckHosts();
  await loadReminders();
  await loadTelegramRecipients();
  await loadHealthHistoryStats();
}

document.getElementById("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  try {
    const data = await api("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({
        username: form.username.value,
        password: form.password.value
      })
    });
    await enterAdmin(data.username);
  } catch (err) {
    setAlert("login-error", err.message);
  }
});

document.getElementById("logout-btn").addEventListener("click", async () => {
  await api("/api/auth/logout", { method: "POST" });
  window.location.reload();
});

document.getElementById("add-btn").addEventListener("click", () => openModal(null, "application"));
document.getElementById("add-website-btn").addEventListener("click", () => openModal(null, "website"));
document.getElementById("cancel-btn").addEventListener("click", closeModal);
document.querySelector("input[name='display_order']").addEventListener("input", updateOrderNote);

async function runCommand(appId, select) {
  const commandId = Number(select?.value || 0);
  const command = lastRunCommands.find((item) => Number(item.id) === commandId);
  setAlert("run-error", "");
  setAlert("run-ok", "");
  if (!command) {
    setAlert("run-error", "Select a command to run.");
    if (select) select.focus();
    return;
  }
  if (!window.confirm(`Run "${command.name}" on the server?\n\n${command.command}`)) return;
  const button = document.querySelector(`button[data-run="${appId}"]`);
  const original = button ? button.textContent : "";
  if (button) {
    button.disabled = true;
    button.textContent = "RUNNING…";
  }
  try {
    const data = await api(`/api/admin/apps/${appId}/run`, {
      method: "POST",
      body: JSON.stringify({ command_id: command.id })
    });
    const output = (data.output || "").trim();
    if (data.ok) {
      setAlert("run-ok", output || "Command finished successfully.");
    } else {
      setAlert("run-error", output || `Command failed with exit code ${data.returncode}.`);
    }
  } catch (err) {
    setAlert("run-error", err.message);
  } finally {
    if (button) {
      button.disabled = false;
      button.textContent = original;
    }
  }
}

async function handleTableClick(event) {
  const runId = event.target.getAttribute("data-run");
  if (runId) {
    await runCommand(runId, document.querySelector(`[data-run-select="${runId}"]`));
    return;
  }
  const kind = event.target.getAttribute("data-kind");
  const editId = event.target.getAttribute("data-edit");
  const deleteId = event.target.getAttribute("data-delete");
  const visibleId = event.target.getAttribute("data-visible");
  if (!kind) return;
  const endpoint = kind === "website" ? "websites" : "apps";
  if (visibleId) {
    await api(`/api/admin/${endpoint}/${visibleId}/visibility`, {
      method: "PUT",
      body: JSON.stringify({ visible: event.target.checked })
    });
    await loadAdminLists();
    return;
  }
  if (editId) {
    const data = await api(`/api/admin/${endpoint}`);
    const items = data.apps || data.websites || [];
    const entry = items.find((item) => String(item.id) === editId);
    openModal(entry, kind);
  }
  if (deleteId) {
    const noun = kind === "website" ? "website" : "application";
    if (!window.confirm(`Delete this ${noun}?`)) return;
    await api(`/api/admin/${endpoint}/${deleteId}`, { method: "DELETE" });
    await loadAdminLists();
  }
}

document.getElementById("app-table").addEventListener("click", handleTableClick);
document.getElementById("website-table").addEventListener("click", handleTableClick);

document.getElementById("app-table").addEventListener("keydown", (event) => {
  if (event.key !== "Enter") return;
  const select = event.target.closest("[data-run-select]");
  if (!select) return;
  event.preventDefault();
  runCommand(select.getAttribute("data-run-select"), select);
});

document.getElementById("icon-file").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  const body = new FormData();
  body.append("file", file);
  const res = await fetch("/api/admin/icons", {
    method: "POST",
    headers: { "X-CSRF-Token": csrfToken },
    body,
    credentials: "same-origin"
  });
  const data = await res.json();
  if (!res.ok) {
    setAlert("form-error", data.detail || "Icon upload failed");
    return;
  }
  const select = document.querySelector("select[name='icon']");
  let option = Array.from(select.options).find((item) => item.value === data.icon);
  if (!option) {
    option = document.createElement("option");
    option.value = data.icon;
    option.textContent = "Custom icon";
    select.appendChild(option);
  }
  option.selected = true;
});

document.getElementById("app-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const kind = form.kind.value || "application";
  const endpoint = kind === "website" ? "websites" : "apps";
  const payload = {
    name: form.name.value,
    description: form.description.value,
    url: form.url.value,
    icon: form.icon.value,
    health_url: form.health_url.value,
    health_method: form.health_method.value,
    health_port: form.health_port.value ? Number(form.health_port.value) : null,
    monitoring_enabled: form.monitoring_enabled.checked,
    visible: form.visible.checked,
    display_order: Number(form.display_order.value || 0),
    kind
  };
  try {
    if (form.id.value) {
      await api(`/api/admin/${endpoint}/${form.id.value}`, { method: "PUT", body: JSON.stringify(payload) });
    } else {
      await api(`/api/admin/${endpoint}`, { method: "POST", body: JSON.stringify(payload) });
    }
    closeModal();
    await loadAdminLists();
  } catch (err) {
    setAlert("form-error", err.message);
  }
});

document.getElementById("alert-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  try {
    await api("/api/admin/alerts", {
      method: "PUT",
      body: JSON.stringify({
        alert_enabled: form.alert_enabled.checked,
        telegram_bot_token: form.telegram_bot_token.value || null,
        telegram_chat_id: form.telegram_chat_id.value,
        webhook_url: form.webhook_url.value,
        fail_threshold: Number(form.fail_threshold.value || 2),
        quiet_start: form.quiet_start.value,
        quiet_end: form.quiet_end.value,
        timezone: form.timezone.value || "UTC"
      })
    });
    await loadAlertSettings();
    setAlert("alert-ok", "Alert settings saved.");
  } catch (err) {
    setAlert("alert-error", err.message);
  }
});

function resetHostForm() {
  const form = document.getElementById("host-form");
  form.host.value = "";
  form.previous.value = "";
  document.getElementById("host-submit").textContent = "Add Host";
  document.getElementById("host-cancel").classList.add("hidden");
}

function editHost(host) {
  const form = document.getElementById("host-form");
  form.host.value = host;
  form.previous.value = host;
  document.getElementById("host-submit").textContent = "Save Host";
  document.getElementById("host-cancel").classList.remove("hidden");
  setAlert("host-error", "");
  setAlert("host-ok", "");
  form.host.focus();
}

async function loadHealthcheckHosts() {
  const data = await api("/api/admin/healthcheck-hosts");
  const extraHosts = data.extra_hosts || [];
  const hosts = data.hosts || [];
  const envLabel = (data.env_hosts || []).join(", ") || "none";
  document.getElementById("env-hosts").textContent = `From .env: ${envLabel}`;
  const body = document.getElementById("host-table");
  body.innerHTML = hosts.map((host) => {
    const extra = extraHosts.includes(host);
    return `
      <tr>
        <td>${escapeHtml(host)}</td>
        <td>${extra ? "Admin" : ".env"}</td>
        <td class="actions">
          ${extra ? `<button class="btn secondary" data-edit-host="${escapeHtml(host)}" type="button">Edit</button>
          <button class="btn danger" data-remove-host="${escapeHtml(host)}" type="button">Delete</button>` : `<span class="muted">Locked</span>`}
        </td>
      </tr>
    `;
  }).join("") || `<tr><td colspan="3" class="muted">No hosts yet.</td></tr>`;
  setAlert("host-error", "");
}

document.getElementById("host-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const previous = form.previous.value;
  try {
    await api("/api/admin/healthcheck-hosts", {
      method: previous ? "PUT" : "POST",
      body: JSON.stringify({ host: form.host.value, previous: previous || null })
    });
    resetHostForm();
    await loadHealthcheckHosts();
    setAlert("host-ok", previous ? "Host updated." : "Host added. You can save the application now.");
  } catch (err) {
    setAlert("host-error", err.message);
    setAlert("host-ok", "");
  }
});

document.getElementById("host-cancel").addEventListener("click", () => {
  resetHostForm();
  setAlert("host-error", "");
  setAlert("host-ok", "");
});

document.getElementById("host-table").addEventListener("click", async (event) => {
  const editHostName = event.target.getAttribute("data-edit-host");
  if (editHostName) {
    editHost(editHostName);
    return;
  }
  const host = event.target.getAttribute("data-remove-host");
  if (!host) return;
  if (!window.confirm(`Delete host ${host}?`)) return;
  try {
    await api(`/api/admin/healthcheck-hosts?host=${encodeURIComponent(host)}`, { method: "DELETE" });
    if (document.getElementById("host-form").previous.value === host) resetHostForm();
    await loadHealthcheckHosts();
    setAlert("host-ok", "Host deleted.");
  } catch (err) {
    setAlert("host-error", err.message);
  }
});

function resetRunCommandForm() {
  const form = document.getElementById("run-command-form");
  form.id.value = "";
  form.name.value = "";
  form.command.value = "";
  document.getElementById("run-command-submit").textContent = "Add Command";
  document.getElementById("run-command-cancel").classList.add("hidden");
}

function editRunCommand(command) {
  const form = document.getElementById("run-command-form");
  form.id.value = command.id;
  form.name.value = command.name;
  form.command.value = command.command;
  document.getElementById("run-command-submit").textContent = "Save Command";
  document.getElementById("run-command-cancel").classList.remove("hidden");
  setAlert("run-command-error", "");
  setAlert("run-command-ok", "");
  form.name.focus();
}

document.getElementById("run-command-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const editing = Boolean(form.id.value);
  try {
    await api(editing ? `/api/admin/run-commands/${form.id.value}` : "/api/admin/run-commands", {
      method: editing ? "PUT" : "POST",
      body: JSON.stringify({ name: form.name.value, command: form.command.value })
    });
    resetRunCommandForm();
    await loadAdminLists();
    setAlert("run-command-error", "");
    setAlert("run-command-ok", editing ? "Command updated." : "Command added.");
  } catch (err) {
    setAlert("run-command-error", err.message);
    setAlert("run-command-ok", "");
  }
});

document.getElementById("run-command-cancel").addEventListener("click", () => {
  resetRunCommandForm();
  setAlert("run-command-error", "");
  setAlert("run-command-ok", "");
});

document.getElementById("run-command-table").addEventListener("click", async (event) => {
  const editId = event.target.getAttribute("data-edit-command");
  if (editId) {
    const command = lastRunCommands.find((item) => String(item.id) === editId);
    if (command) editRunCommand(command);
    return;
  }
  const deleteId = event.target.getAttribute("data-delete-command");
  if (!deleteId) return;
  const command = lastRunCommands.find((item) => String(item.id) === deleteId);
  if (!window.confirm(`Delete command "${command ? command.name : ""}"?`)) return;
  try {
    await api(`/api/admin/run-commands/${deleteId}`, { method: "DELETE" });
    if (document.getElementById("run-command-form").id.value === deleteId) resetRunCommandForm();
    await loadAdminLists();
    setAlert("run-command-error", "");
    setAlert("run-command-ok", "Command deleted.");
  } catch (err) {
    setAlert("run-command-error", err.message);
    setAlert("run-command-ok", "");
  }
});

document.getElementById("alert-test-btn").addEventListener("click", async () => {
  try {
    await api("/api/admin/alerts/test", { method: "POST", body: JSON.stringify({}) });
    setAlert("alert-ok", "Test alert sent.");
    setAlert("alert-error", "");
  } catch (err) {
    setAlert("alert-error", err.message);
    setAlert("alert-ok", "");
  }
});

function normalizeReminderDateInput(value) {
  const digits = String(value || "").replace(/\D/g, "").slice(0, 6);
  const parts = [digits.slice(0, 2)];
  if (digits.length > 2) parts.push(digits.slice(2, 4));
  if (digits.length > 4) parts.push(digits.slice(4, 6));
  return parts.filter(Boolean).join("-");
}

function parseReminderDate(value) {
  const text = normalizeReminderDateInput(value);
  const match = text.match(/^(\d{2})-(\d{2})-(\d{2})$/);
  if (!match) return "";
  const day = Number(match[1]);
  const month = Number(match[2]);
  const shortYear = Number(match[3]);
  const year = shortYear <= 68 ? 2000 + shortYear : 1900 + shortYear;
  const date = new Date(year, month - 1, day);
  if (
    date.getFullYear() !== year ||
    date.getMonth() !== month - 1 ||
    date.getDate() !== day
  ) {
    return "";
  }
  return text;
}

function updateReminderDatePreview() {
  const input = document.getElementById("reminder-date-input");
  const preview = document.getElementById("reminder-date-preview");
  if (!input || !preview) return "";
  const normalized = normalizeReminderDateInput(input.value);
  if (input.value !== normalized) input.value = normalized;
  if (!normalized) {
    preview.textContent = "Enter the date as DD-MM-YY.";
    preview.classList.remove("date-error");
    return "";
  }
  const formatted = parseReminderDate(normalized);
  if (!formatted) {
    preview.textContent = "Use a valid date in DD-MM-YY format.";
    preview.classList.add("date-error");
    return "";
  }
  preview.textContent = `Selected: ${formatted} (DD-MM-YY)`;
  preview.classList.remove("date-error");
  return formatted;
}

function reminderRecipientCustomInput() {
  return document.querySelector('#reminder-form input[name="recipient"]');
}

function syncReminderRecipientCustom() {
  const select = document.getElementById("reminder-recipient-select");
  const wrap = document.getElementById("reminder-recipient-custom-wrap");
  if (!select || !wrap) return;
  const isCustom = select.value === "__custom__";
  wrap.classList.toggle("hidden", !isCustom);
  const input = reminderRecipientCustomInput();
  if (input) input.required = isCustom;
}

function currentReminderRecipientValue() {
  const select = document.getElementById("reminder-recipient-select");
  if (!select) return "";
  if (select.value === "__custom__") {
    const input = reminderRecipientCustomInput();
    return input ? input.value.trim() : "";
  }
  return select.value;
}

function setReminderRecipient(value) {
  const select = document.getElementById("reminder-recipient-select");
  if (!select) return;
  const text = (value || "").trim();
  const match = lastTelegramRecipients.find(
    (recipient) => recipient.username.toLowerCase() === text.toLowerCase()
  );
  const input = reminderRecipientCustomInput();
  if (!text) {
    select.value = "";
    if (input) input.value = "";
  } else if (match) {
    select.value = match.username;
    if (input) input.value = "";
  } else {
    select.value = "__custom__";
    if (input) input.value = text;
  }
  syncReminderRecipientCustom();
}

function populateReminderRecipientOptions() {
  const select = document.getElementById("reminder-recipient-select");
  if (!select) return;
  const previous = currentReminderRecipientValue();
  const options = ['<option value="">Default (alert chat ID)</option>'];
  lastTelegramRecipients.forEach((recipient) => {
    options.push(
      `<option value="${escapeHtml(recipient.username)}">${escapeHtml(recipient.username)} (${escapeHtml(recipient.chat_id)})</option>`
    );
  });
  options.push('<option value="__custom__">Custom / numeric chat ID…</option>');
  select.innerHTML = options.join("");
  setReminderRecipient(previous);
}

function renderReminders() {
  const body = document.getElementById("reminder-table");
  if (!body) return;
  body.innerHTML = lastReminders.map((reminder) => `
    <tr class="${reminder.active ? "" : "is-hidden"}">
      <td>
        <strong>${escapeHtml(reminder.message)}</strong><br>
        <span class="muted">${reminder.last_sent_slot ? `Last sent ${escapeHtml(reminder.last_sent_slot)}` : "Not sent yet"}</span>
      </td>
      <td>${reminder.recipient ? escapeHtml(reminder.recipient) : '<span class="muted">Default</span>'}</td>
      <td>${escapeHtml(reminder.target_date)} ${escapeHtml(reminder.target_time)}</td>
      <td>${reminder.recurring ? "Daily" : "Once"}</td>
      <td>
        <label class="visibility-toggle">
          <input type="checkbox" data-reminder-active="${reminder.id}" ${reminder.active ? "checked" : ""}>
          ${reminder.active ? "On" : "Off"}
        </label>
      </td>
      <td class="actions">
        <button class="btn secondary" data-edit-reminder="${reminder.id}" type="button">Edit</button>
        <button class="btn danger" data-delete-reminder="${reminder.id}" type="button">Delete</button>
      </td>
    </tr>
  `).join("") || `<tr><td colspan="6" class="muted">No reminders yet.</td></tr>`;
}

async function loadReminders() {
  const data = await api("/api/admin/reminders");
  lastReminders = data.reminders || [];
  renderReminders();
  setAlert("reminder-error", "");
}

function resetReminderForm() {
  const form = document.getElementById("reminder-form");
  form.id.value = "";
  form.message.value = "";
  setReminderRecipient("");
  form.target_time.value = "";
  form.recurring.checked = false;
  form.active.checked = true;
  document.getElementById("reminder-date-input").value = "";
  updateReminderDatePreview();
  document.getElementById("reminder-submit").textContent = "Add Reminder";
  document.getElementById("reminder-cancel").classList.add("hidden");
}

function editReminder(reminder) {
  const form = document.getElementById("reminder-form");
  form.id.value = reminder.id;
  form.message.value = reminder.message;
  setReminderRecipient(reminder.recipient || "");
  form.target_time.value = reminder.target_time;
  form.recurring.checked = Boolean(reminder.recurring);
  form.active.checked = Boolean(reminder.active);
  document.getElementById("reminder-date-input").value = reminder.target_date;
  updateReminderDatePreview();
  document.getElementById("reminder-submit").textContent = "Save Reminder";
  document.getElementById("reminder-cancel").classList.remove("hidden");
  setAlert("reminder-error", "");
  setAlert("reminder-ok", "");
  form.message.focus();
}

document.getElementById("reminder-date-input").addEventListener("input", updateReminderDatePreview);
document
  .getElementById("reminder-recipient-select")
  .addEventListener("change", syncReminderRecipientCustom);

document.getElementById("reminder-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const targetDate = updateReminderDatePreview();
  if (!targetDate) {
    setAlert("reminder-error", "Enter a valid target date in DD-MM-YY format.");
    setAlert("reminder-ok", "");
    document.getElementById("reminder-date-input").focus();
    return;
  }
  const editing = Boolean(form.id.value);
  const payload = {
    message: form.message.value,
    target_date: targetDate,
    target_time: form.target_time.value.slice(0, 5),
    recipient: currentReminderRecipientValue(),
    recurring: form.recurring.checked,
    active: form.active.checked
  };
  try {
    await api(editing ? `/api/admin/reminders/${form.id.value}` : "/api/admin/reminders", {
      method: editing ? "PUT" : "POST",
      body: JSON.stringify(payload)
    });
    resetReminderForm();
    await loadReminders();
    setAlert("reminder-error", "");
    setAlert("reminder-ok", editing ? "Reminder updated." : "Reminder added.");
  } catch (err) {
    setAlert("reminder-error", err.message);
    setAlert("reminder-ok", "");
  }
});

document.getElementById("reminder-cancel").addEventListener("click", () => {
  resetReminderForm();
  setAlert("reminder-error", "");
  setAlert("reminder-ok", "");
});

document.getElementById("reminder-table").addEventListener("click", async (event) => {
  const editId = event.target.getAttribute("data-edit-reminder");
  if (editId) {
    const reminder = lastReminders.find((item) => String(item.id) === editId);
    if (reminder) editReminder(reminder);
    return;
  }
  const deleteId = event.target.getAttribute("data-delete-reminder");
  if (!deleteId) return;
  if (!window.confirm("Delete this reminder?")) return;
  try {
    await api(`/api/admin/reminders/${deleteId}`, { method: "DELETE" });
    if (document.getElementById("reminder-form").id.value === deleteId) resetReminderForm();
    await loadReminders();
    setAlert("reminder-error", "");
    setAlert("reminder-ok", "Reminder deleted.");
  } catch (err) {
    setAlert("reminder-error", err.message);
    setAlert("reminder-ok", "");
  }
});

document.getElementById("reminder-table").addEventListener("change", async (event) => {
  const activeId = event.target.getAttribute("data-reminder-active");
  if (!activeId) return;
  const desired = event.target.checked;
  try {
    await api(`/api/admin/reminders/${activeId}/toggle`, {
      method: "PATCH",
      body: JSON.stringify({ active: desired })
    });
    await loadReminders();
    setAlert("reminder-error", "");
    setAlert("reminder-ok", desired ? "Reminder enabled." : "Reminder disabled.");
  } catch (err) {
    setAlert("reminder-ok", "");
    try {
      await loadReminders();
    } catch (_reloadErr) {}
    setAlert("reminder-error", err.message);
  }
});

function renderTelegramRecipients() {
  const body = document.getElementById("telegram-user-table");
  if (!body) return;
  body.innerHTML = lastTelegramRecipients.map((recipient) => `
    <tr>
      <td>${escapeHtml(recipient.username)}</td>
      <td>${escapeHtml(recipient.chat_id)}</td>
      <td class="actions">
        <button class="btn secondary" type="button" data-use-telegram-user="${escapeHtml(recipient.username)}">Use</button>
        <button class="btn secondary" type="button" data-edit-telegram-user="${recipient.id}">Edit</button>
        <button class="btn danger" type="button" data-delete-telegram-user="${recipient.id}">Delete</button>
      </td>
    </tr>
  `).join("") || `<tr><td colspan="3" class="muted">No mappings yet.</td></tr>`;
}

function resetTelegramRecipientForm() {
  const form = document.getElementById("telegram-user-form");
  form.id.value = "";
  form.username.value = "";
  form.chat_id.value = "";
  document.getElementById("telegram-user-submit").textContent = "Save mapping";
  document.getElementById("telegram-user-cancel").classList.add("hidden");
}

function editTelegramRecipient(recipient) {
  const form = document.getElementById("telegram-user-form");
  form.id.value = recipient.id;
  form.username.value = recipient.username;
  form.chat_id.value = recipient.chat_id;
  document.getElementById("telegram-user-submit").textContent = "Update mapping";
  document.getElementById("telegram-user-cancel").classList.remove("hidden");
  setAlert("telegram-user-error", "");
  setAlert("telegram-user-ok", "");
  form.username.focus();
}

function applyTelegramRecipients(recipients) {
  if (Array.isArray(recipients)) lastTelegramRecipients = recipients;
  renderTelegramRecipients();
  populateReminderRecipientOptions();
}

async function loadTelegramRecipients() {
  const data = await api("/api/admin/telegram-recipients");
  lastTelegramRecipients = data.recipients || [];
  applyTelegramRecipients(lastTelegramRecipients);
  setAlert("telegram-user-error", "");
}

function clearTelegramLookup() {
  const table = document.getElementById("telegram-lookup-table");
  const results = document.getElementById("telegram-lookup-results");
  const empty = document.getElementById("telegram-lookup-empty");
  if (table) table.innerHTML = "";
  if (results) results.classList.add("hidden");
  if (empty) empty.classList.add("hidden");
}

function renderTelegramLookup(entries) {
  const table = document.getElementById("telegram-lookup-table");
  const results = document.getElementById("telegram-lookup-results");
  const empty = document.getElementById("telegram-lookup-empty");
  if (!table || !results || !empty) return;
  const items = Array.isArray(entries) ? entries : [];
  if (!items.length) {
    table.innerHTML = "";
    results.classList.add("hidden");
    empty.classList.remove("hidden");
    return;
  }
  empty.classList.add("hidden");
  results.classList.remove("hidden");
  table.innerHTML = items.map((entry) => `
    <tr>
      <td><code>${escapeHtml(entry.chat_id || "")}</code></td>
      <td>${entry.username ? escapeHtml(entry.username) : '<span class="muted">Not logged</span>'}</td>
      <td>${entry.timestamp ? escapeHtml(entry.timestamp) : '<span class="muted">&mdash;</span>'}</td>
      <td class="actions">
        <button class="btn secondary" type="button"
          data-apply-chat-id="${escapeHtml(entry.chat_id || "")}"
          data-apply-username="${escapeHtml(entry.username || "")}">Apply</button>
      </td>
    </tr>
  `).join("");
}

async function lookupTelegramChatIds() {
  const button = document.getElementById("telegram-lookup");
  const status = document.getElementById("telegram-lookup-status");
  if (!button || !status) return;
  button.disabled = true;
  button.textContent = "Looking up…";
  status.textContent = "Reading the telegram-bot journal…";
  setAlert("telegram-lookup-error", "");
  setAlert("telegram-lookup-ok", "");
  try {
    const data = await api("/api/admin/telegram-recipients/lookup");
    const entries = Array.isArray(data.entries) ? data.entries : [];
    if (!data.ok) {
      clearTelegramLookup();
      status.textContent = "";
      setAlert("telegram-lookup-error", data.message || "Could not read telegram-bot logs.");
      return;
    }
    renderTelegramLookup(entries);
    if (!entries.length) {
      status.textContent = "";
    } else {
      status.textContent = `Found ${entries.length} recent chat ID${entries.length === 1 ? "" : "s"}.`;
    }
  } catch (err) {
    clearTelegramLookup();
    status.textContent = "";
    setAlert("telegram-lookup-error", err.message);
  } finally {
    button.disabled = false;
    button.textContent = "Lookup recent chat IDs";
  }
}

function applyTelegramLookupEntry(chatId, username) {
  const form = document.getElementById("telegram-user-form");
  if (!form) return;
  const existing = username
    ? lastTelegramRecipients.find(
        (item) => item.username.toLowerCase() === username.toLowerCase()
      )
    : null;
  if (existing) {
    editTelegramRecipient(existing);
  } else {
    resetTelegramRecipientForm();
    form.username.value = username;
  }
  form.chat_id.value = chatId;
  setAlert("telegram-user-error", "");
  setAlert("telegram-user-ok", "Lookup entry loaded into the mapping form.");
  form.username.focus();
}

document.getElementById("telegram-lookup").addEventListener("click", lookupTelegramChatIds);

document.getElementById("telegram-lookup-table").addEventListener("click", (event) => {
  const button = event.target.closest("[data-apply-chat-id]");
  if (!button) return;
  applyTelegramLookupEntry(
    button.getAttribute("data-apply-chat-id") || "",
    button.getAttribute("data-apply-username") || ""
  );
});

document.getElementById("telegram-user-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const editingId = form.id.value;
  const editing = lastTelegramRecipients.find((item) => String(item.id) === editingId);
  const oldUsername = editing ? editing.username : "";
  const newUsername = form.username.value.trim();
  try {
    const data = await api(
      editingId ? `/api/admin/telegram-recipients/${editingId}` : "/api/admin/telegram-recipients",
      {
        method: editingId ? "PUT" : "POST",
        body: JSON.stringify({
          username: form.username.value,
          chat_id: form.chat_id.value
        })
      }
    );
    resetTelegramRecipientForm();
    applyTelegramRecipients(data.recipients);
    if (oldUsername && currentReminderRecipientValue() === oldUsername) {
      setReminderRecipient(newUsername);
    }
    setAlert("telegram-user-error", "");
    setAlert("telegram-user-ok", editingId ? "Mapping updated." : "Mapping saved.");
  } catch (err) {
    setAlert("telegram-user-ok", "");
    setAlert("telegram-user-error", err.message);
  }
});

document.getElementById("telegram-user-cancel").addEventListener("click", () => {
  resetTelegramRecipientForm();
  setAlert("telegram-user-error", "");
  setAlert("telegram-user-ok", "");
});

document.getElementById("telegram-user-table").addEventListener("click", async (event) => {
  const useName = event.target.getAttribute("data-use-telegram-user");
  if (useName) {
    setReminderRecipient(useName);
    return;
  }
  const editId = event.target.getAttribute("data-edit-telegram-user");
  if (editId) {
    const recipient = lastTelegramRecipients.find((item) => String(item.id) === editId);
    if (recipient) editTelegramRecipient(recipient);
    return;
  }
  const deleteId = event.target.getAttribute("data-delete-telegram-user");
  if (!deleteId) return;
  if (!window.confirm("Delete this Telegram user mapping?")) return;
  try {
    const data = await api(`/api/admin/telegram-recipients/${deleteId}`, { method: "DELETE" });
    if (document.getElementById("telegram-user-form").id.value === deleteId) {
      resetTelegramRecipientForm();
    }
    applyTelegramRecipients(data.recipients);
    setAlert("telegram-user-error", "");
    setAlert("telegram-user-ok", "Mapping deleted.");
  } catch (err) {
    setAlert("telegram-user-ok", "");
    setAlert("telegram-user-error", err.message);
  }
});

function syncHealthHistoryMode() {
  const modeSelect = document.getElementById("health-history-mode");
  const daysWrap = document.getElementById("health-history-days-wrap");
  if (!modeSelect || !daysWrap) return;
  daysWrap.classList.toggle("hidden", modeSelect.value !== "older_than_days");
}

document.getElementById("health-history-mode").addEventListener("change", syncHealthHistoryMode);
syncHealthHistoryMode();

document.getElementById("db-refresh-btn").addEventListener("click", async () => {
  const button = document.getElementById("db-refresh-btn");
  button.disabled = true;
  try {
    await loadHealthHistoryStats();
    setAlert("health-history-error", "");
    setAlert("health-history-ok", "Database statistics refreshed.");
  } catch (err) {
    setAlert("health-history-ok", "");
    setAlert("health-history-error", err.message);
  } finally {
    button.disabled = false;
  }
});

document.getElementById("health-history-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const mode = document.getElementById("health-history-mode").value;
  const days = Number(document.getElementById("health-history-days").value || 0);
  if (mode === "older_than_days" && (!Number.isInteger(days) || days < 1)) {
    setAlert("health-history-ok", "");
    setAlert("health-history-error", "Enter a valid number of days (1 or more).");
    return;
  }
  const scope = mode === "all"
    ? "ALL health history records"
    : `health history records older than ${days} day${days === 1 ? "" : "s"}`;
  if (!window.confirm(`Purge ${scope}? This cannot be undone.`)) return;
  const button = document.getElementById("health-history-purge");
  const original = button.textContent;
  button.disabled = true;
  button.textContent = "Purging…";
  setAlert("health-history-error", "");
  setAlert("health-history-ok", "");
  try {
    const data = await api("/api/admin/health-history/purge", {
      method: "POST",
      body: JSON.stringify({
        mode,
        days: mode === "older_than_days" ? days : null,
        vacuum: form.vacuum.checked
      })
    });
    renderHealthHistoryStats(data);
    const deleted = Number(data.deleted) || 0;
    setAlert(
      "health-history-ok",
      `Purged ${formatCount(deleted)} record${deleted === 1 ? "" : "s"}. ${formatCount(data.health_history_count)} remain.`
    );
  } catch (err) {
    setAlert("health-history-error", err.message);
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
});

document.getElementById("db-backup-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = document.getElementById("db-backup-btn");
  const save = document.getElementById("db-backup-save").checked;
  const original = button.textContent;
  button.disabled = true;
  button.textContent = "Preparing backup…";
  setAlert("db-backup-error", "");
  setAlert("db-backup-ok", "");
  try {
    const headers = {};
    if (csrfToken) headers["X-CSRF-Token"] = csrfToken;
    const res = await fetch(`/api/admin/database/backup${save ? "?save=true" : ""}`, {
      method: "POST",
      headers,
      credentials: "same-origin"
    });
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw new Error(data.detail || "Backup failed");
    }
    const blob = await res.blob();
    const filename = backupFilenameFromResponse(res);
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    if (save) await loadHealthHistoryStats();
    setAlert(
      "db-backup-ok",
      save
        ? `Backup downloaded and saved on the server as ${filename}.`
        : `Backup downloaded as ${filename}.`
    );
  } catch (err) {
    setAlert("db-backup-error", err.message);
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
});

document.getElementById("db-restore-file").addEventListener("change", () => {
  const fileInput = document.getElementById("db-restore-file");
  const select = document.getElementById("db-restore-select");
  if (fileInput.files && fileInput.files.length) select.value = "";
});

document.getElementById("db-restore-select").addEventListener("change", () => {
  const fileInput = document.getElementById("db-restore-file");
  const select = document.getElementById("db-restore-select");
  if (select.value) fileInput.value = "";
});

document.getElementById("db-restore-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const fileInput = document.getElementById("db-restore-file");
  const select = document.getElementById("db-restore-select");
  const passwordInput = document.getElementById("db-restore-password");
  const file = fileInput.files && fileInput.files[0] ? fileInput.files[0] : null;
  const selected = select.value;
  const password = passwordInput.value;
  if (!file && !selected) {
    setAlert("db-restore-ok", "");
    setAlert("db-restore-error", "Choose a .gz file to upload or a stored server backup.");
    return;
  }
  if (file && !file.name.toLowerCase().endsWith(".gz")) {
    setAlert("db-restore-ok", "");
    setAlert("db-restore-error", "Backup must be a .gz file.");
    return;
  }
  if (!password.trim()) {
    setAlert("db-restore-ok", "");
    setAlert("db-restore-error", "Enter your admin password to restore a backup.");
    passwordInput.focus();
    return;
  }
  const label = file ? file.name : selected;
  if (!window.confirm(`Restore "${label}"?\n\nThis overwrites the current dashboard.db. Your admin password will be verified and a safety backup will be created first.`)) return;
  const button = document.getElementById("db-restore-btn");
  const original = button.textContent;
  button.disabled = true;
  button.textContent = "Restoring…";
  setAlert("db-restore-error", "");
  setAlert("db-restore-ok", "");
  try {
    const body = new FormData();
    if (file) body.append("file", file);
    else body.append("filename", selected);
    body.append("password", password);
    const headers = {};
    if (csrfToken) headers["X-CSRF-Token"] = csrfToken;
    const res = await fetch("/api/admin/database/restore", {
      method: "POST",
      headers,
      credentials: "same-origin",
      body
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || "Restore failed");
    renderHealthHistoryStats(data);
    fileInput.value = "";
    select.value = "";
    passwordInput.value = "";
    await loadAdminLists();
    await loadHealthHistoryStats();
    setAlert(
      "db-restore-ok",
      `Restored ${label}. Database is ${data.db_size_formatted} with ${formatCount(data.health_history_count)} health records. Safety backup: ${data.safety_backup}.`
    );
  } catch (err) {
    setAlert("db-restore-error", err.message);
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
});

document.getElementById("db-analyze-file").addEventListener("change", () => {
  const fileInput = document.getElementById("db-analyze-file");
  const select = document.getElementById("db-analyze-select");
  if (fileInput.files && fileInput.files.length) select.value = "";
});

document.getElementById("db-analyze-select").addEventListener("change", () => {
  const fileInput = document.getElementById("db-analyze-file");
  const select = document.getElementById("db-analyze-select");
  if (select.value) fileInput.value = "";
});

document.getElementById("db-analyze-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const fileInput = document.getElementById("db-analyze-file");
  const select = document.getElementById("db-analyze-select");
  const file = fileInput.files && fileInput.files[0] ? fileInput.files[0] : null;
  const selected = select.value;
  const container = document.getElementById("db-analyze-result");
  if (!file && !selected) {
    setAlert("db-analyze-ok", "");
    setAlert("db-analyze-error", "Choose a stored backup file or upload one to analyze.");
    return;
  }
  const body = new FormData();
  if (file) {
    body.append("file", file);
  } else {
    const backup = lastAnalyzeBackups[Number(selected)];
    if (!backup) {
      setAlert("db-analyze-ok", "");
      setAlert("db-analyze-error", "The selected backup is no longer available. Refresh and try again.");
      return;
    }
    body.append("filename", backup.filename);
    if (backup.directory) body.append("directory", backup.directory);
  }
  const button = document.getElementById("db-analyze-btn");
  const original = button.textContent;
  button.disabled = true;
  button.textContent = "Analyzing…";
  setAlert("db-analyze-error", "");
  setAlert("db-analyze-ok", "");
  if (container) container.classList.add("hidden");
  try {
    const headers = {};
    if (csrfToken) headers["X-CSRF-Token"] = csrfToken;
    const res = await fetch("/api/admin/database/analyze", {
      method: "POST",
      headers,
      credentials: "same-origin",
      body
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || "Analysis failed");
    renderAnalyzeResult(data);
    setAlert("db-analyze-ok", `Analyzed ${data.filename}.`);
  } catch (err) {
    setAlert("db-analyze-error", err.message);
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
});

refreshSession().then((session) => {
  if (session.authenticated) enterAdmin(session.username);
}).catch(() => {});

const THEME_ICONS = {
  dark: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  light: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 14.3A8.5 8.5 0 1 1 9.7 3 7 7 0 0 0 21 14.3z"/></svg>'
};

function applyTheme(theme, toggle) {
  const next = theme === "light" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", next === "light" ? "#eef3fb" : "#0b1220");
  try {
    localStorage.setItem("theme", next);
  } catch (_err) {}
  if (toggle) {
    toggle.innerHTML = THEME_ICONS[next];
    toggle.setAttribute("aria-label", next === "dark" ? "Switch to light theme" : "Switch to dark theme");
    toggle.setAttribute("title", next === "dark" ? "Switch to light theme" : "Switch to dark theme");
  }
}

const adminThemeToggle = document.getElementById("theme-toggle");
if (adminThemeToggle) {
  let saved = "";
  try {
    saved = localStorage.getItem("theme") || "";
  } catch (_err) {
    saved = "";
  }
  const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  applyTheme(saved || (prefersDark ? "dark" : "light"), adminThemeToggle);
  adminThemeToggle.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    const current = document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark";
    applyTheme(current === "dark" ? "light" : "dark", adminThemeToggle);
  });
}
