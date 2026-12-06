const categoryOptions = ["BILLING", "ACCOUNT", "SHIPPING", "PRODUCT", "TECHNICAL_SUPPORT", "OTHER"];
const priorityOptions = ["LOW", "MEDIUM", "HIGH", "CRITICAL"];
const dateFormat = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "medium", timeZone: "UTC" });
const actionLabels = {
  ROUTE_TO_SUPPORT: "Route to the appropriate support queue.",
  REQUEST_DETAILS: "Ask the customer for more details.",
  REVIEW_TICKET: "Have a support specialist review the ticket.",
  ESCALATE_NOW: "Escalate immediately to the appropriate specialist.",
};

function methodLabel(run) {
  return run.classification_method === "RULE_BASED" ? "Rule-based (Demo)" : `LLM · ${run.provider} / ${run.model}`;
}

function setChoices(select, choices, value, readable) {
  select.replaceChildren(...choices.map((choice) => new Option(readable(choice), choice, false, choice === value)));
}

export function setupClassification({ request, readable, showMessage, onAnalyzed, onApplied, onResult }) {
  const form = document.querySelector("#analysis-form");
  const method = document.querySelector("#analysis-method");
  const analyze = form.querySelector("button");
  const message = document.querySelector("#analysis-message");
  const resultPanel = document.querySelector("#analysis-result");
  const applyForm = document.querySelector("#apply-analysis");
  const applyMessage = document.querySelector("#apply-analysis-message");
  const applyButton = applyForm.querySelector("button");
  const category = document.querySelector("#confirmed-category");
  const priority = document.querySelector("#confirmed-priority");
  const historyPanel = document.querySelector("#analysis-history");
  const historyCount = document.querySelector("#analysis-count");
  const historyItems = document.querySelector("#analysis-runs");
  const older = document.querySelector("#older-analyses");
  let currentTicket;
  let latest;
  let selected = 0;
  let page = 1;

  function renderResult(run) {
    latest = run;
    onResult(currentTicket.id, run);
    const values = {
      category: readable(run.category), priority: readable(run.priority), sentiment: readable(run.sentiment),
      review: run.requires_human_review ? "Yes" : "No", method: methodLabel(run),
      time: `${run.processing_time_ms.toFixed(2)} ms`, rationale: run.rationale,
      action: actionLabels[run.suggested_action],
    };
    for (const field of resultPanel.querySelectorAll("[data-result]")) {
      field.textContent = values[field.dataset.result];
    }
    const confirmedPriority = currentTicket.priority === "URGENT" ? "CRITICAL" : currentTicket.priority;
    setChoices(category, categoryOptions, currentTicket.category ?? run.category, readable);
    setChoices(priority, priorityOptions, confirmedPriority ?? run.priority, readable);
    applyForm.hidden = run.is_stale;
    resultPanel.hidden = false;
    if (run.is_stale) showMessage(applyMessage, "Ticket text changed. Run a new analysis before applying.");
  }

  async function loadHistory(id, next, version) {
    older.disabled = true;
    try {
      const data = await request(`/api/tickets/${id}/classification/history?page=${next}`);
      if (selected !== version) return;
      if (next === 1) {
        historyItems.replaceChildren();
        historyPanel.hidden = data.total === 0;
        if (data.items.length) renderResult(data.items[0]);
        showMessage(message, data.total ? "" : "This ticket has no analysis yet.");
      }
      for (const run of data.items) {
        const row = document.createElement("li");
        row.textContent = `#${run.id} · ${readable(run.category)} · ${readable(run.priority)}${run.is_stale ? " · Outdated" : ""}`;
        const meta = document.createElement("span");
        meta.className = "ticket-meta";
        meta.textContent = `${methodLabel(run)} · ${dateFormat.format(new Date(run.classified_at))} UTC`;
        row.append(meta);
        historyItems.append(row);
      }
      page = next;
      historyCount.textContent = `(${data.total})`;
      older.hidden = data.total <= next * data.page_size;
    } catch (error) {
      if (selected === version) showMessage(message, `Could not load analysis history. ${error.message}`, true);
    } finally {
      if (selected === version) older.disabled = false;
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (analyze.disabled) return;
    const version = ++selected;
    const id = currentTicket.id;
    analyze.disabled = true;
    applyButton.disabled = true;
    older.disabled = true;
    showMessage(message, "Analyzing ticket…");
    showMessage(applyMessage, "");
    try {
      const run = await request(`/api/tickets/${id}/classify`, "POST", { method: method.value }, 25000);
      if (selected !== version) return;
      renderResult(run);
      onAnalyzed(id);
      await loadHistory(id, 1, version);
      if (selected === version) showMessage(message, "Ticket analysis saved.");
    } catch (error) {
      if (selected === version) showMessage(message, `Could not analyze ticket. ${error.message}`, true);
    } finally {
      if (selected === version) {
        analyze.disabled = false;
        applyButton.disabled = false;
        older.disabled = false;
      }
    }
  });

  applyForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (applyButton.disabled || !latest || latest.is_stale) return;
    const version = selected;
    const ticket = currentTicket;
    const data = { expected: { category: ticket.category, priority: ticket.priority } };
    const confirmedPriority = ticket.priority === "URGENT" ? "CRITICAL" : ticket.priority;
    if (category.value !== ticket.category) data.category = category.value;
    if (priority.value !== confirmedPriority) data.priority = priority.value;
    applyButton.disabled = true;
    analyze.disabled = true;
    showMessage(applyMessage, "Applying classification…");
    try {
      const updated = await request(`/api/tickets/${ticket.id}/classification/${latest.id}/apply`, "POST", data);
      if (selected !== version) return;
      showMessage(applyMessage, "Classification applied.");
      onApplied(updated);
    } catch (error) {
      if (selected === version) showMessage(applyMessage, error.message, true);
    } finally {
      if (selected === version) {
        applyButton.disabled = false;
        analyze.disabled = false;
      }
    }
  });

  older.addEventListener("click", () => loadHistory(currentTicket.id, page + 1, selected));

  return {
    selectTicket(ticket) {
      currentTicket = ticket;
      latest = undefined;
      page = 1;
      const version = ++selected;
      resultPanel.hidden = true;
      historyPanel.hidden = true;
      historyPanel.open = false;
      analyze.disabled = false;
      applyButton.disabled = false;
      method.value = "RULE_BASED";
      showMessage(message, "Loading analysis history…");
      showMessage(applyMessage, "");
      loadHistory(ticket.id, 1, version);
    },
  };
}
