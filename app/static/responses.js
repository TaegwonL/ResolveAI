const editable = new Set(["DRAFT", "PENDING_REVIEW"]);
const methods = { DEMO: "Demo template", LLM: "LLM", SAFE_FALLBACK: "Local clarification" };

export function setupResponses({ request, readable, showMessage, previewDocument, getEvidence, onUpdated, onResult }) {
  const find = (name) => document.querySelector(`#response-${name}`);
  const form = find("generate");
  const message = find("message");
  const output = find("output");
  const selection = find("selection");
  const text = find("text");
  const save = find("save");
  const regenerate = find("regenerate");
  const review = find("review");
  const approve = find("approve");
  const reject = find("reject");
  const confirm = find("confirm");
  const escalation = find("escalation");
  const history = find("history");
  const draftButton = form.querySelector("button");
  let ticket;
  let response;
  let view = 0;
  let busy = false;

  function route(suffix = "") {
    return `/api/tickets/${ticket.id}/responses${suffix}`;
  }

  function showSources(citations) {
    const list = find("source-list");
    const inline = document.querySelector("#inline-citations");
    list.replaceChildren();
    inline.replaceChildren();
    citations.forEach((source, index) => {
      const item = document.createElement("li");
      const link = document.createElement("a");
      link.textContent = `[${index + 1}] ${source.title} · v${source.version} · ${source.section_id}`;
      link.href = `/api/knowledge/documents/${encodeURIComponent(source.document_id)}?version=${source.version}`;
      link.addEventListener("click", (event) => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        previewDocument(source.document_id, source.version, source.section_id);
      });
      const quote = document.createElement("blockquote");
      quote.textContent = source.exact_excerpt;
      item.append(link, quote);
      list.append(item);
      const citation = document.createElement("button");
      citation.type = "button";
      citation.className = "secondary citation-button";
      citation.textContent = `[${index + 1}]`;
      citation.setAttribute("aria-label", `Citation ${index + 1}, ${source.title}, ${source.section_heading}`);
      citation.addEventListener("click", () => previewDocument(source.document_id, source.version, source.section_id));
      inline.append(citation);
    });
    find("sources").hidden = !citations.length;
  }

  function updateButtons() {
    draftButton.disabled = busy;
    if (!response) return;
    const dirty = text.value !== response.response_text;
    const canEdit = editable.has(response.status);
    const blocked = response.approval_blockers.length > 0;
    save.disabled = busy || !canEdit || !dirty || !text.value.trim();
    regenerate.disabled = busy || dirty || response.status === "SUPERSEDED";
    review.disabled = busy || dirty || blocked || response.status !== "DRAFT";
    approve.disabled = busy || dirty || blocked || !confirm.checked || (response.escalation_required && !escalation.checked);
    let hint = "";
    if (response.status === "PENDING_REVIEW" && !blocked) {
      if (dirty) hint = "Save the draft changes and submit the new revision for review.";
      else if (!confirm.checked) hint = "Confirm that you reviewed the sources and policy claims.";
      else if (response.escalation_required && !escalation.checked) hint = "Acknowledge the specialist escalation before approving.";
    }
    showMessage(find("approval-hint"), hint);
    reject.disabled = busy || dirty || !find("reject-reason").value.trim();
    selection.disabled = busy || dirty;
  }

  function render(item, versions) {
    response = item;
    onResult(ticket.id, item);
    output.hidden = !item;
    if (!item) return;
    const fields = {
      status: readable(item.status), evidence: readable(item.evidence_status), citations: readable(item.citation_validity),
      grounding: readable(item.claim_grounding), generation: `${methods[item.generation_method]} · ${item.model} · ${readable(item.retrieval_method)}`,
      time: `${item.processing_time_ms.toFixed(2)} ms`,
      review: item.review_actor && item.status === "APPROVED" ? `Approved by ${item.review_actor}` : item.requires_human_review ? "Required" : "Pending operator check",
      escalation: item.escalation_required ? "Specialist escalation required" : "No escalation flagged",
    };
    for (const cell of find("fields").querySelectorAll("[data-response]")) cell.textContent = fields[cell.dataset.response];
    const missing = item.unanswered_points.length ? `Unanswered: ${item.unanswered_points.join(" · ")}` : "";
    showMessage(find("unanswered"), missing);
    showMessage(find("blockers"), item.approval_blockers.join(" "), item.approval_blockers.length > 0);
    selection.replaceChildren(...versions.map((draft) => new Option(
      `#${draft.id} · ${readable(draft.status)} · revision ${draft.revision}`, draft.id, false, draft.id === item.id,
    )));
    text.value = item.response_text;
    text.readOnly = !editable.has(item.status);
    confirm.checked = false;
    escalation.checked = false;
    find("reject-reason").value = "";
    find("review-panel").hidden = item.status !== "PENDING_REVIEW";
    find("escalation-check").hidden = !item.escalation_required;
    find("rejection").hidden = !editable.has(item.status);
    find("sources").open = false;
    history.open = false;
    showSources(item.citations);
    updateButtons();
  }

  async function list(version, selected) {
    const versions = await request(route());
    if (version !== view) return;
    render(versions.find((item) => item.id === selected) ?? versions[0], versions);
    if (!versions.length) showMessage(message, "No response drafts yet.");
  }

  async function perform(suffix, method, payload, pending, done) {
    if (busy || !ticket) return;
    const version = view;
    const currentTicket = ticket;
    busy = true;
    updateButtons();
    showMessage(message, pending);
    try {
      const result = await request(route(suffix), method, payload, 65000);
      if (version !== view) return;
      await list(version, result.id);
      if (version !== view) return;
      showMessage(message, done);
      onUpdated(currentTicket);
    } catch (error) {
      if (version === view) showMessage(message, error.message, true);
    } finally {
      if (version === view) {
        busy = false;
        updateButtons();
      }
    }
  }

  function mode(reuseEvidence = false) {
    const options = { method: find("method").value, retrieval_method: find("search-method").value };
    const evidence = reuseEvidence && getEvidence(ticket?.id, options.retrieval_method);
    if (evidence) options.retrieval_id = evidence.id;
    return options;
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (response && text.value !== response.response_text) {
      showMessage(message, "Save the current edits before creating another response.", true);
      return;
    }
    perform("", "POST", mode(true), "Generating draft…", "Draft saved.");
  });
  selection.addEventListener("change", async () => {
    const version = view;
    try { await list(version, Number(selection.value)); }
    catch (error) { if (version === view) showMessage(message, error.message, true); }
  });
  text.addEventListener("input", updateButtons);
  confirm.addEventListener("change", updateButtons);
  escalation.addEventListener("change", updateButtons);
  find("reject-reason").addEventListener("input", updateButtons);
  save.addEventListener("click", () => perform(`/${response.id}`, "PATCH",
    { expected_version: response.version, response_text: text.value }, "Saving draft…", "New revision saved. Review the sources again."));
  regenerate.addEventListener("click", () => perform(`/${response.id}/regenerate`, "POST",
    { expected_version: response.version, ...mode() }, "Regenerating draft…", "A new draft was saved. Previous revisions remain in history."));
  review.addEventListener("click", () => perform(`/${response.id}/review`, "POST",
    { expected_version: response.version }, "Submitting for review…", "Response submitted for review."));
  approve.addEventListener("click", () => perform(`/${response.id}/approve`, "POST",
    { expected_version: response.version, sources_and_claims_reviewed: confirm.checked, escalation_acknowledged: escalation.checked },
    "Recording approval…", "Response approved by Demo Operator."));
  reject.addEventListener("click", () => perform(`/${response.id}/reject`, "POST",
    { expected_version: response.version, reason: find("reject-reason").value }, "Rejecting response…", "Response rejected."));

  history.addEventListener("toggle", async () => {
    if (!history.open || !response) return;
    const version = view;
    const responseId = response.id;
    const items = find("history-items");
    const state = find("history-message");
    items.replaceChildren();
    showMessage(state, "Loading revisions…");
    try {
      const data = await request(route(`/${responseId}/history`));
      if (version !== view || response?.id !== responseId) return;
      for (const revision of data.revisions) {
        const item = document.createElement("li");
        const details = document.createElement("details");
        const title = document.createElement("summary");
        title.textContent = `Revision ${revision.revision} · ${revision.actor}`;
        const body = document.createElement("p");
        body.className = "response-revision-text";
        body.textContent = revision.snapshot.response_text;
        details.append(title, body);
        item.append(details);
        items.append(item);
      }
      for (const event of data.events) {
        const item = document.createElement("li");
        item.textContent = `${readable(event.action)} · ${event.actor}`;
        items.append(item);
      }
      showMessage(state, "");
    } catch (error) {
      if (version === view) showMessage(state, error.message, true);
    }
  });

  return {
    async selectTicket(selected) {
      const version = ++view;
      ticket = selected;
      busy = false;
      render(undefined, []);
      updateButtons();
      find("method").value = "DEMO";
      find("search-method").value = "KEYWORD";
      showMessage(message, "Loading response drafts…");
      try { await list(version); }
      catch (error) { if (version === view) showMessage(message, error.message, true); }
      if (version === view && response) showMessage(message, "");
    },
  };
}
