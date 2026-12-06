const categories = ["BILLING", "ACCOUNT", "SHIPPING", "PRODUCT", "TECHNICAL_SUPPORT", "OTHER"];
const date = new Intl.DateTimeFormat("en", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

export const scenarios = {
  refund: {
    subject: "Incorrect product and refund request",
    description: "I received the wrong stock physical product and would like a refund. It was delivered four days ago. What is the return window for stock physical products?",
  },
  security: {
    subject: "Suspected unauthorized account access",
    description: "I saw an unfamiliar sign-in and my recovery email was changed without permission. Please help me secure my account.",
  },
  unknown: {
    subject: "Pet insurance coverage",
    description: "Does Harbor Finch offer pet insurance or cover routine veterinary expenses?",
  },
};

export function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

export function priorityTag(value, readable) {
  const style = value === "URGENT" ? "tag-error" : value === "HIGH" ? "tag-warn" : "";
  return node("span", value ? readable(value) : "Unassigned", `tag ${style}`);
}

function table(title, rows, subtitle) {
  const panel = node("section", undefined, "panel");
  panel.append(node("h3", title));
  if (subtitle) panel.append(node("p", subtitle, "ticket-meta"));
  const grid = node("table", undefined, "data-table");
  grid.setAttribute("aria-label", title);
  const body = node("tbody");
  for (const [label, value, scale] of rows) {
    const tr = node("tr");
    const th = node("th", label);
    th.scope = "row";
    tr.append(th);
    if (scale !== undefined) {
      const cell = node("td", undefined, "progress-cell");
      const bar = node("progress");
      bar.value = value;
      bar.max = scale || 1;
      bar.setAttribute("aria-hidden", "true");
      cell.append(bar);
      tr.append(cell);
    }
    tr.append(node("td", value));
    body.append(tr);
  }
  grid.append(body);
  panel.append(grid);
  return panel;
}

export function setupWorkspace({ request, readable, showMessage, onTicket }) {
  const find = (id) => document.getElementById(id);
  const views = [...document.querySelectorAll("[data-view]")];
  const links = [...document.querySelectorAll("[data-view-link]")];
  const detail = find("ticket-detail");
  const progress = find("workflow-progress");
  let currentView;
  let dashboardRequest = 0;
  let settingsRequest = 0;
  let evaluationLoaded = false;
  let workflow = {};

  for (const select of document.querySelectorAll("[data-category-options]")) {
    for (const category of categories) select.add(new Option(readable(category), category));
  }

  const changeView = (focus = false) => {
    const selected = views.find((view) => `#${view.id}` === location.hash) ?? views[0];
    if (selected.id === currentView) return;
    const initialView = currentView === undefined;
    currentView = selected.id;
    const placement = currentView === "support-inbox" ? "inbox" : "assistant";
    detail.dataset.placement = placement;
    find(`${placement}-context`).append(detail);
    for (const view of views) view.hidden = view !== selected;
    for (const link of links) {
      if (link.dataset.viewLink === selected.id) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
    const heading = selected.querySelector("h1");
    document.title = `${heading.textContent} | ResolveAI`;
    find("top-path").textContent = heading.textContent;
    if (focus) {
      heading.focus({ preventScroll: true });
      scrollTo(0, 0);
    }
    if (currentView === "analytics") loadEvaluation();
    if (["overview", "analytics"].includes(currentView)) refreshDashboard();
    if (initialView || ["overview", "settings"].includes(currentView)) refreshSettings();
  };

  window.addEventListener("hashchange", () => changeView(true));

  function ticketRow(id, subject, subtitle, trailing) {
    const li = node("li");
    const link = node("a", undefined, "queue-line");
    link.href = "#ai-assistant";
    const summary = node("span");
    summary.append(node("strong", subject), node("span", subtitle, "ticket-meta"));
    link.append(summary);
    if (trailing) link.append(trailing);
    link.addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      onTicket(id);
    });
    li.append(link);
    return li;
  }

  function renderQueue(target, tickets, empty) {
    target.replaceChildren(...tickets.map((ticket) => ticketRow(ticket.id, ticket.subject,
      `#${ticket.id} · ${readable(ticket.status)}${ticket.is_demo ? " · Demo data" : ""}`,
      priorityTag(ticket.priority, readable))));
    if (!tickets.length) target.append(node("li", empty, "empty"));
  }

  function renderDashboard(data) {
    const metrics = {
      total: data.tickets.total, open: data.tickets.by_status.OPEN, review: data.awaiting_review,
      high: data.high_priority, approved: data.responses.by_status.APPROVED, policies: data.active_documents,
    };
    for (const cell of document.querySelectorAll("[data-metric]")) cell.textContent = metrics[cell.dataset.metric];
    find("summary-demo").textContent = `${data.tickets.demo_total} synthetic demo tickets`;
    renderQueue(find("priority-inbox"), data.priority_inbox, "No active high or urgent tickets.");
    const activity = find("recent-activity");
    activity.replaceChildren(...data.recent_activity.map((entry) => {
      const time = node("time", date.format(new Date(entry.created_at)));
      time.dateTime = entry.created_at;
      return ticketRow(entry.ticket_id, entry.subject, readable(entry.action), time);
    }));
    if (!data.recent_activity.length) activity.append(node("li", "No support activity recorded yet.", "empty"));

    const distribution = (values) => {
      const total = Object.values(values).reduce((sum, value) => sum + value, 0);
      return Object.entries(values).map(([label, count]) => [readable(label), count, total]);
    };
    const review = node("section", undefined, "panel");
    review.append(node("h3", "Review queue"));
    const queue = node("ul", undefined, "workspace-list");
    renderQueue(queue, data.review_queue, "No tickets awaiting review.");
    review.append(queue);
    find("operations-metrics").replaceChildren(
      table("Tickets by category", distribution(data.by_category)),
      table("Tickets by priority", distribution(data.by_priority)),
      table("Tickets by status", distribution(data.tickets.by_status)),
      table("Response approvals", Object.entries(data.responses.by_status).map(([state, count]) => [readable(state), count])),
      table("Recorded processing latency", Object.entries(data.recorded_latency).map(([operation, timing]) =>
        [readable(operation), timing.samples ? `${timing.mean_ms.toFixed(2)} ms · ${timing.samples} runs` : "Not available"]),
      "Mean of stored runs"),
      review,
    );
  }

  async function refreshDashboard() {
    const version = ++dashboardRequest;
    try {
      const data = await request("/api/workspace/dashboard");
      if (version !== dashboardRequest) return;
      renderDashboard(data);
      showMessage(find("summary-message"), "");
      showMessage(find("operations-message"), "");
    } catch {
      if (version !== dashboardRequest) return;
      for (const metric of document.querySelectorAll("[data-metric]")) metric.textContent = "—";
      find("summary-demo").textContent = "Not available";
      find("operations-metrics").replaceChildren();
      for (const id of ["priority-inbox", "recent-activity"]) find(id).replaceChildren(node("li", "Not available", "empty"));
      for (const id of ["summary-message", "operations-message"]) {
        showMessage(find(id), "Could not load workspace statistics. Refresh the page to try again.", true);
      }
    }
  }

  async function loadEvaluation() {
    if (evaluationLoaded) return;
    try {
      const result = await request("/static/evaluation-summary.json");
      const names = {
        classification: "Classification baseline",
        retrieval: "Policy retrieval",
        responses: "Demo responses",
        live_classification: "Live LLM classification",
        live_llm_only: "LLM Only",
        live_llm_keyword: "LLM + Keyword",
        live_llm_semantic: "LLM + Semantic",
      };
      find("evaluation-metrics").replaceChildren(...Object.entries(names).map(([key, title]) =>
        table(title, Object.entries(result[key].metrics), `${result[key].method} · ${result[key].holdout_size} synthetic cases`)));
      showMessage(find("evaluation-message"), "");
      evaluationLoaded = true;
    } catch {
      showMessage(find("evaluation-message"), "Published benchmarks are unavailable.", true);
    }
  }

  async function refreshSettings() {
    const version = ++settingsRequest;
    const [config, policy] = await Promise.allSettled([request("/api/workspace/settings"), request("/api/knowledge/status")]);
    if (version !== settingsRequest) return;
    const value = config.status === "fulfilled" ? config.value : null;
    const kb = policy.status === "fulfilled" ? policy.value : null;
    const live = value ? (value.live_configured ? "Configured" : value.key_present ? "Disabled or incomplete" : "Not Configured") : "Unavailable";
    const semantic = kb ? (kb.embedding_available && kb.chroma_available ? "Available" : "Unavailable") : "Unavailable";
    find("overview-live").textContent = live;
    find("overview-live").className = `tag ${value?.live_configured ? "tag-info" : "tag-warn"}`;
    find("overview-semantic").textContent = semantic;
    find("overview-semantic").className = `tag ${semantic === "Available" ? "tag-good" : "tag-warn"}`;
    for (const option of document.querySelectorAll('option[value="LLM"]')) {
      option.disabled = !value?.live_configured;
      option.textContent = value?.live_configured ? "Configured LLM" : `Live LLM (${live})`;
      if (option.disabled && option.selected) option.parentElement.selectedIndex = 0;
    }
    const fields = {
      "Application version": value?.version, "Operating mode": value && "Demo Mode",
      "Default classification": value?.classification, "Default retrieval": value?.retrieval,
      "Default generation": value?.generation, "Live LLM": live, "API credential": value && (value.key_present ? "Present" : "Not configured"),
      "Configured model": value && (value.model ?? "Not configured"),
      "Knowledge base": kb && `${kb.active_documents} current · ${kb.indexed_documents} indexed`,
    };
    find("settings-fields").replaceChildren(...Object.entries(fields).map(([key, value]) => {
      const row = node("div");
      row.append(node("dt", key), node("dd", value ?? "Not available"));
      return row;
    }));
    showMessage(find("settings-message"), value ? "" : "Could not load application settings.", !value);
  }

  function setWorkflow(kind, value) {
    if (kind === "reset") workflow = {};
    else workflow[kind] = value;
    const { analysis, evidence, response } = workflow;
    const responseStage = response?.is_stale ? "stale" : response ? "complete" : "idle";
    const stages = [
      ["Received", "complete"],
      ["Classified", analysis?.is_stale ? "stale" : analysis ? "complete" : "idle"],
      ["Evidence retrieved", evidence?.is_stale ? "stale" : evidence ? (evidence.insufficient_evidence ? "insufficient" : "complete") : "idle"],
      ["Draft generated", responseStage],
      ["Pending review", response?.is_stale && ["PENDING_REVIEW", "APPROVED"].includes(response.status) ? "stale" :
        response?.status === "PENDING_REVIEW" ? "active" : response?.status === "APPROVED" ? "complete" : "idle"],
      ["Approved", response?.status === "APPROVED" ? responseStage : response?.status === "REJECTED" ? "rejected" : "idle"],
    ];
    const labels = { idle: "Not started", complete: "Complete", stale: "Refresh required",
      active: "In review", insufficient: "Insufficient evidence", rejected: "Response rejected" };
    const current = stages.findIndex(([, state]) => state === "stale" || state === "active" || state === "insufficient" || state === "rejected");
    const active = current >= 0 ? current : stages.findIndex(([, state]) => state === "idle");
    progress.replaceChildren(...stages.map(([name, state], index) => {
      const item = node("li");
      item.dataset.state = state;
      if (index === active) item.setAttribute("aria-current", "step");
      item.append(node("strong", name), node("span", labels[state]));
      return item;
    }));
  }

  return { start: changeView, refreshDashboard, refreshSettings, setWorkflow };
}
