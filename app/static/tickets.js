import { setupClassification } from "./classification.js";
import { setupKnowledge } from "./knowledge.js?v=7";
import { setupResponses } from "./responses.js?v=7";
import { node, priorityTag, scenarios, setupWorkspace } from "./workspace.js?v=7";

const ticketList = document.querySelector("#ticket-list");
const inboxMessage = document.querySelector("#inbox-message");
const reloadButton = document.querySelector("#reload-tickets");
const pagination = document.querySelector("#ticket-pagination");
const previousPage = document.querySelector("#previous-page");
const nextPage = document.querySelector("#next-page");
const detailHeading = document.querySelector("#ticket-heading");
const detailMessage = document.querySelector("#detail-message");
const detailContent = document.querySelector("#detail-content");
const reviewWarning = document.querySelector("#ticket-review-warning");
const statusForm = document.querySelector("#status-form");
const statusSelect = document.querySelector("#next-status");
const saveStatus = statusForm.querySelector('[type="submit"]');
const statusMessage = document.querySelector("#status-message");
const historyList = document.querySelector("#ticket-history");
const historyMessage = document.querySelector("#history-message");
const newTicketButton = document.querySelector("#new-ticket");
const dialog = document.querySelector("#new-ticket-dialog");
const newTicketForm = document.querySelector("#new-ticket-form");
const createButton = newTicketForm.querySelector('[type="submit"]');
const cancelButton = document.querySelector("#cancel-ticket");
const createMessage = document.querySelector("#create-message");
const filters = document.querySelector("#inbox-filters");

const pageSize = 10;
const ticketDates = new Intl.DateTimeFormat("en", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "UTC",
});
let activePage = 1;
let selectedTicketId = null;
let listRequest = 0;
let detailRequest = 0;
let historyRequest = 0;
let reviewRequest = 0;
const workspace = setupWorkspace({ request, readable, showMessage, onTicket: (id) => loadTicket(id) });
const classification = setupClassification({
  request, readable, showMessage,
  onResult: (id, result) => {
    if (id === selectedTicketId) workspace.setWorkflow("analysis", result);
  },
  onAnalyzed: (id) => {
    if (selectedTicketId === id) {
      loadTicketHistory(id, detailRequest);
      loadTicketReview(id, detailRequest);
    }
  },
  onApplied: (ticket) => {
    if (selectedTicketId === ticket.id) loadTicket(ticket.id);
    refreshWorkspace();
  },
});
const knowledge = setupKnowledge({ request, readable, showMessage,
  onEvidence: (id, result) => {
    if (id === selectedTicketId) workspace.setWorkflow("evidence", result);
  },
  onRetrieved: (id) => {
    if (selectedTicketId === id) loadTicketHistory(id, detailRequest);
  },
  onCorpusChanged: () => {
    workspace.refreshDashboard();
    workspace.refreshSettings();
    if (selectedTicketId !== null) loadTicket(selectedTicketId);
  },
});
const responses = setupResponses({ request, readable, showMessage,
  previewDocument: knowledge.previewDocument,
  getEvidence: knowledge.getEvidence,
  onResult: (id, result) => {
    if (id === selectedTicketId) workspace.setWorkflow("response", result);
  },
  onUpdated: (ticket) => {
    workspace.refreshDashboard();
    if (ticket.id !== selectedTicketId) return;
    loadTicketHistory(ticket.id, detailRequest);
    knowledge.selectTicket(ticket);
  },
});

function readable(value) {
  return value[0] + value.slice(1).toLowerCase().replaceAll("_", " ");
}

function showMessage(element, message, error = false) {
  element.textContent = message;
  element.dataset.error = String(error);
}

async function request(url, method = "GET", data, timeout = 10000) {
  const response = await fetch(url, {
    method,
    cache: "no-store",
    signal: AbortSignal.timeout(timeout),
    headers: data ? { "Content-Type": "application/json" } : undefined,
    body: data ? JSON.stringify(data) : undefined,
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    const failure = new Error(error.issues?.[0]?.msg ?? error.detail ?? `Request failed (${response.status}).`);
    failure.status = response.status;
    throw failure;
  }
  return response.json();
}

function refreshWorkspace() {
  workspace.refreshDashboard();
  loadList();
}

function markSelectedTicket() {
  for (const button of ticketList.querySelectorAll("button")) {
    if (Number(button.dataset.ticketId) === selectedTicketId) button.setAttribute("aria-current", "true");
    else button.removeAttribute("aria-current");
  }
}

async function loadList() {
  const version = ++listRequest;
  showMessage(inboxMessage, "Loading tickets…");
  ticketList.replaceChildren();
  pagination.hidden = true;
  try {
    const params = new URLSearchParams({ page: activePage, page_size: pageSize });
    for (const [field, value] of new FormData(filters)) if (value.trim()) params.set(field, value.trim());
    const data = await request(`/api/tickets?${params}`);
    if (version !== listRequest) return;
    if (!data.items.length) {
      if (activePage > 1 && data.total) {
        activePage = Math.ceil(data.total / pageSize);
        return loadList();
      }
      showMessage(inboxMessage, ["q", "category", "priority", "status"].some((field) => params.has(field))
        ? "No tickets match these filters." : "No tickets yet. Use New Ticket to add one.");
      return;
    }
    for (const ticket of data.items) {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "ticket-link";
      button.dataset.ticketId = ticket.id;
      const subject = node("span", ticket.subject);
      const metadata = node("span", `#${ticket.id} · ${readable(ticket.status)} · ${ticket.category ? readable(ticket.category) : "Unclassified"}${ticket.is_demo ? " · Demo data" : ""}`, "ticket-meta");
      subject.append(metadata);
      button.append(subject, priorityTag(ticket.priority, readable));
      button.addEventListener("click", () => loadTicket(ticket.id, { focus: true }));
      item.append(button);
      ticketList.append(item);
    }
    markSelectedTicket();
    const pageCount = Math.ceil(data.total / data.page_size);
    showMessage(inboxMessage, `${data.total} ${data.total === 1 ? "ticket" : "tickets"}`);
    document.querySelector("#page-label").textContent = `Page ${data.page} of ${pageCount}`;
    previousPage.disabled = data.page === 1;
    nextPage.disabled = data.page === pageCount;
    pagination.hidden = pageCount <= 1;
  } catch (error) {
    if (version === listRequest) showMessage(inboxMessage, `Could not load tickets. ${error.message}`, true);
  }
}

function renderTicket(ticket) {
  document.querySelector("#ticket-subject").textContent = ticket.subject;
  document.querySelector("#ticket-reference").textContent = `#${ticket.id}${ticket.is_demo ? " · Synthetic demo data" : ""}`;
  document.querySelector("#ticket-description").textContent = ticket.description;
  document.querySelector("#ticket-status").textContent = readable(ticket.status);
  document.querySelector("#ticket-category").textContent = ticket.category ? readable(ticket.category) : "Unclassified";
  document.querySelector("#ticket-priority").textContent = ticket.priority ? readable(ticket.priority) : "Unassigned";
  document.querySelector("#ticket-created").textContent = ticketDates.format(new Date(ticket.created_at));
  classification.selectTicket(ticket);
  knowledge.selectTicket(ticket);
  responses.selectTicket(ticket);
  statusForm.hidden = ticket.allowed_statuses.length === 0;
  statusSelect.replaceChildren(new Option("Select a status", "", true, true));
  for (const status of ticket.allowed_statuses) statusSelect.add(new Option(readable(status), status));
  if (statusForm.hidden) showMessage(statusMessage, "This ticket is closed.");
  document.querySelector("#open-assistant").hidden = false;
  detailContent.hidden = false;
}

function renderHistory(events) {
  if (!events.length) {
    showMessage(historyMessage, "No history yet.");
    return;
  }
  for (const entry of events) {
    const item = document.createElement("li");
    if (entry.action === "STATUS_CHANGED") {
      item.textContent = `${readable(entry.old_value.status)} → ${readable(entry.new_value.status)}`;
    } else if (entry.action === "UPDATED") {
      item.textContent = `Updated ${Object.keys(entry.new_value).join(", ")}`;
    } else if (entry.action === "CLASSIFIED") {
      item.textContent = `Ticket analyzed · ${readable(entry.new_value.method)}`;
    } else if (entry.action === "RETRIEVED") {
      item.textContent = `Policies retrieved · ${readable(entry.new_value.method)}`;
    } else if (entry.action.startsWith("RESPONSE_")) {
      item.textContent = `${readable(entry.action)} · #${entry.new_value.response_id}`;
    } else {
      item.textContent = "Ticket created";
    }
    const metadata = document.createElement("span");
    metadata.className = "ticket-meta";
    metadata.textContent = `${ticketDates.format(new Date(entry.created_at))} UTC · ${entry.actor}`;
    item.append(metadata);
    historyList.append(item);
  }
  showMessage(historyMessage, "");
}

async function loadTicketHistory(id, detailVersion) {
  const version = ++historyRequest;
  historyList.replaceChildren();
  showMessage(historyMessage, "Loading history…");
  try {
    const data = await request(`/api/tickets/${id}/history`);
    if (detailVersion === detailRequest && version === historyRequest) renderHistory(data.items);
  } catch (error) {
    if (detailVersion === detailRequest && version === historyRequest) {
      showMessage(historyMessage, `Could not load history. ${error.message}`, true);
    }
  }
}

async function loadTicketReview(id, detailVersion) {
  const version = ++reviewRequest;
  try {
    const review = await request(`/api/tickets/${id}/response-review`);
    if (detailVersion === detailRequest && version === reviewRequest) {
      showMessage(reviewWarning, review.escalation_required ? "Specialist review required. Escalate this ticket to the appropriate specialist." : "");
    }
  } catch {
    if (detailVersion === detailRequest && version === reviewRequest && !reviewWarning.textContent) {
      showMessage(reviewWarning, "Could not check whether specialist review is required.", true);
    }
  }
}

async function loadTicket(id, { focus = false, preserveStatus = false } = {}) {
  const version = ++detailRequest;
  selectedTicketId = id;
  try { sessionStorage.setItem("resolveai.ticket", id); } catch {}
  markSelectedTicket();
  workspace.setWorkflow("reset");
  document.querySelector("#open-assistant").hidden = true;
  detailContent.hidden = true;
  showMessage(reviewWarning, "");
  if (!preserveStatus) showMessage(statusMessage, "");
  showMessage(detailMessage, "Loading ticket…");
  if (focus) detailHeading.focus();

  loadTicketHistory(id, version);
  try {
    const ticket = await request(`/api/tickets/${id}`);
    if (version !== detailRequest) return;
    renderTicket(ticket);
    loadTicketReview(id, version);
    showMessage(detailMessage, "");
  } catch (error) {
    if (version === detailRequest) showMessage(detailMessage, `Could not load ticket. ${error.message}`, true);
  }
}

statusForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (saveStatus.disabled) return;
  const id = selectedTicketId;
  saveStatus.disabled = true;
  showMessage(statusMessage, "Saving status…");
  try {
    await request(`/api/tickets/${id}/status`, "PATCH", { status: statusSelect.value });
    if (selectedTicketId === id) {
      showMessage(statusMessage, "Status saved.");
      loadTicket(id, { preserveStatus: true });
    }
    refreshWorkspace();
  } catch (error) {
    if (selectedTicketId === id) showMessage(statusMessage, error.message, true);
  } finally {
    saveStatus.disabled = false;
  }
});

function openTicketForm(scenario) {
  newTicketForm.reset();
  showMessage(createMessage, "");
  if (scenario) {
    newTicketForm.elements.subject.value = scenario.subject;
    newTicketForm.elements.description.value = scenario.description;
  }
  dialog.showModal();
}
newTicketButton.addEventListener("click", () => openTicketForm());
for (const button of document.querySelectorAll("[data-scenario]")) {
  button.addEventListener("click", () => openTicketForm(scenarios[button.dataset.scenario]));
}
cancelButton.addEventListener("click", () => dialog.close());
dialog.addEventListener("cancel", (event) => { if (createButton.disabled) event.preventDefault(); });

newTicketForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (createButton.disabled) return;
  createButton.disabled = true;
  cancelButton.disabled = true;
  showMessage(createMessage, "Creating ticket…");
  try {
    const ticket = await request("/api/tickets", "POST", Object.fromEntries(new FormData(newTicketForm)));
    dialog.close();
    activePage = 1;
    location.hash = "ai-assistant";
    loadTicket(ticket.id, { focus: true });
    refreshWorkspace();
  } catch (error) {
    showMessage(createMessage, error.message, true);
  } finally {
    createButton.disabled = false;
    cancelButton.disabled = false;
  }
});

reloadButton.addEventListener("click", () => {
  refreshWorkspace();
  if (selectedTicketId !== null) loadTicket(selectedTicketId);
});
previousPage.addEventListener("click", () => { activePage -= 1; loadList(); });
nextPage.addEventListener("click", () => { activePage += 1; loadList(); });
filters.addEventListener("submit", (event) => { event.preventDefault(); activePage = 1; loadList(); });
filters.addEventListener("reset", () => { activePage = 1; queueMicrotask(loadList); });

newTicketButton.hidden = false;
reloadButton.hidden = false;
workspace.start();
loadList();
try {
  const stored = Number(sessionStorage.getItem("resolveai.ticket"));
  if (Number.isSafeInteger(stored) && stored > 0) loadTicket(stored);
} catch {}

