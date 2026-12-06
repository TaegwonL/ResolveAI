const maximumDocumentBytes = 65536;
const stamp = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" });

function sourceUrl(id, version) {
  return `/api/knowledge/documents/${encodeURIComponent(id)}?version=${encodeURIComponent(version)}`;
}

export function setupKnowledge({ request, readable, showMessage, onRetrieved, onEvidence, onCorpusChanged }) {
  const list = document.querySelector("#knowledge-documents");
  const listMessage = document.querySelector("#knowledge-documents-message");
  const filters = document.querySelector("#knowledge-filters");
  const indexStatus = document.querySelector("#knowledge-status");
  const upload = document.querySelector("#knowledge-upload");
  const uploadMessage = document.querySelector("#knowledge-upload-message");
  const searchForm = document.querySelector("#knowledge-search");
  const searchMessage = document.querySelector("#knowledge-search-message");
  const searchResults = document.querySelector("#knowledge-search-results");
  const ticketForm = document.querySelector("#ticket-policy-form");
  const ticketMessage = document.querySelector("#ticket-policy-message");
  const ticketResults = document.querySelector("#ticket-policy-results");
  const preview = document.querySelector("#knowledge-preview");
  const previewTitle = document.querySelector("#knowledge-preview-title");
  const previewMessage = document.querySelector("#knowledge-preview-message");
  const previewSections = document.querySelector("#knowledge-preview-sections");
  let documentsVersion = 0;
  let ticketsVersion = 0;
  let selectedTicket;
  let savedEvidence;
  let previewVersion = 0;
  let documents = [];
  let documentAction = false;

  async function showPreview(url, sectionId) {
    const version = ++previewVersion;
    previewTitle.textContent = "Policy document";
    previewSections.replaceChildren();
    showMessage(previewMessage, "Loading policy…");
    if (!preview.open) preview.showModal();
    try {
      const documentData = await request(url);
      if (version !== previewVersion || !preview.open) return;
      previewTitle.textContent = documentData.title;
      const effective = documentData.is_current ? "Current" : "Not current";
      showMessage(previewMessage, `Version ${documentData.version} · ${effective} · Effective ${documentData.effective_date}`);
      let selectedSection;
      for (const section of documentData.sections) {
        const item = document.createElement("section");
        item.className = "source-section";
        const title = document.createElement("h3");
        title.textContent = `${section.heading} · ${section.section_id}`;
        const text = document.createElement("p");
        text.textContent = section.text;
        item.append(title, text);
        previewSections.append(item);
        if (section.section_id === sectionId) {
          item.classList.add("focus-source");
          selectedSection = item;
        }
      }
      if (selectedSection) selectedSection.scrollIntoView({ block: "nearest" });
    } catch (error) {
      if (version === previewVersion) showMessage(previewMessage, `Could not open the policy. ${error.message}`, true);
    }
  }

  function sourceLink(title, id, version, sectionId) {
    const link = document.createElement("a");
    const url = sourceUrl(id, version);
    link.href = url;
    link.textContent = title;
    link.addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      showPreview(url, sectionId);
    });
    return link;
  }

  function renderEvidence(data, listElement, message) {
    listElement.replaceChildren();
    const notices = [];
    if (data.results.length) notices.push(`${data.results.length} retrieval ${data.results.length === 1 ? "candidate" : "candidates"}. Check relevance before relying on the source.`);
    if (data.is_stale) notices.push("Saved evidence is outdated. Search again for current policies.");
    if (data.insufficient_evidence) notices.push("Insufficient Evidence. No policy excerpts met the search criteria.");
    if (data.requires_human_review) notices.push("Human review required.");
    if (!notices.length) notices.push(`${data.results.length} ${data.results.length === 1 ? "source" : "sources"} found.`);
    showMessage(message, notices.join(" "));
    message.dataset.warning = String(Boolean(data.is_stale || data.insufficient_evidence));

    for (const result of data.results) {
      const row = document.createElement("li");
      const title = `${result.title} · v${result.version}`;
      const metadata = document.createElement("span");
      metadata.className = "ticket-meta";
      metadata.textContent = `${result.section_heading} · ${readable(result.method)} · ${data.is_stale ? "Stale source" : "Current at retrieval"}`;
      const excerpt = document.createElement("blockquote");
      excerpt.textContent = result.excerpt;
      row.append(sourceLink(title, result.document_id, result.version, result.section_id), metadata, excerpt);
      listElement.append(row);
    }
  }

  async function loadIndexStatus() {
    try {
      const state = await request("/api/knowledge/status");
      if (!state.chroma_available || !state.embedding_available) {
        showMessage(indexStatus, "Keyword search is available. Local semantic search is unavailable.");
      } else {
        const summary = `${state.indexed_documents}/${state.active_documents} current documents indexed · ${state.indexed_chunks} semantic chunks`;
        showMessage(indexStatus, state.out_of_sync.length ? `${summary}. Reindex out-of-sync documents.` : summary);
      }
    } catch (error) {
      showMessage(indexStatus, `Could not check the search index. ${error.message}`, true);
    }
  }

  async function loadDocuments() {
    const version = ++documentsVersion;
    showMessage(listMessage, "Loading documents…");
    try {
      const docs = await request("/api/knowledge/documents");
      if (documentsVersion !== version) return;
      documents = docs;
      renderDocuments();
    } catch (error) {
      if (documentsVersion === version) showMessage(listMessage, `Could not load documents. ${error.message}`, true);
    }
  }

  function renderDocuments() {
    const { q, category, status } = Object.fromEntries(new FormData(filters));
    const query = q.trim().toLowerCase();
    const filtered = documents.filter((doc) => {
      const state = doc.is_current ? "CURRENT" : doc.status === "INACTIVE" ? "INACTIVE" : "ARCHIVED";
      return (!category || doc.category === category) && (!status || state === status)
        && (!query || `${doc.title} ${doc.document_id}`.toLowerCase().includes(query));
    });
    list.replaceChildren();
    showMessage(listMessage, filtered.length ? `${filtered.length} policy versions` :
      documents.length ? "No documents match these filters." : "No documents registered yet.");
    for (const doc of filtered) {
      const row = document.createElement("li");
      row.className = "knowledge-document-row";
      const link = sourceLink(`${doc.title} · v${doc.version}`, doc.document_id, doc.version);
      const metadata = document.createElement("span");
      metadata.className = "ticket-meta";
      const status = doc.is_current ? "Current" : doc.status === "INACTIVE" ? "Inactive" : "Not current";
      metadata.textContent = `${readable(doc.category)} · ${status} · Index ${readable(doc.index_status).toLowerCase()} · ${doc.chunk_count} chunks`;
      const updated = document.createElement("time");
      updated.dateTime = doc.created_at;
      updated.className = "ticket-meta";
      updated.textContent = `Content updated ${stamp.format(new Date(doc.created_at))} UTC`;
      row.append(link, metadata, updated);
      const actions = document.createElement("div");
      actions.className = "document-actions";
      if (doc.status === "ACTIVE") {
        const label = doc.index_status === "INDEXED" ? "Reindex" : "Index";
        actions.append(actionButton(label, doc, "index", "POST", undefined, "Policy index updated."));
        if (doc.is_current) actions.append(actionButton("Deactivate", doc, "status", "PATCH",
          { status: "INACTIVE" }, "Policy deactivated. Recheck open drafts."));
      } else if (doc.status === "INACTIVE") {
        actions.append(actionButton("Activate", doc, "status", "PATCH", { status: "ACTIVE" }, "Policy status updated."));
      }
      row.append(actions);
      list.append(row);
    }
  }

  function actionButton(label, doc, action, method, payload, success) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "secondary";
    button.textContent = label;
    button.setAttribute("aria-label", `${label} ${doc.title} version ${doc.version}`);
    button.addEventListener("click", async () => {
      if (documentAction) return;
      documentAction = true;
      button.disabled = true;
      showMessage(listMessage, `Updating ${doc.title}…`);
      try {
        await request(`/api/knowledge/documents/${encodeURIComponent(doc.document_id)}/${action}?version=${doc.version}`, method, payload, 60000);
        await loadDocuments();
        showMessage(listMessage, success);
        loadIndexStatus();
        if (action === "status") onCorpusChanged();
      } catch (error) {
        if (action === "index") await loadDocuments();
        showMessage(listMessage, error.message, true);
      } finally {
        documentAction = false;
        button.disabled = false;
      }
    });
    return button;
  }
  filters.addEventListener("input", renderDocuments);
  filters.addEventListener("submit", (event) => event.preventDefault());

  upload.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = upload.querySelector("button[type=submit]");
    const file = document.querySelector("#knowledge-file").files[0];
    if (button.disabled || !file) return;
    if (file.size > maximumDocumentBytes) {
      showMessage(uploadMessage, "Document exceeds 64 KiB.", true);
      return;
    }
    button.disabled = true;
    showMessage(uploadMessage, "Registering document…");
    try {
      const fields = Object.fromEntries(new FormData(upload));
      const content = new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer());
      const newDoc = await request("/api/knowledge/documents", "POST", {
        ...fields, version: Number(fields.version), filename: file.name, content,
      });
      upload.reset();
      document.querySelector("#knowledge-date").valueAsDate = new Date();
      showMessage(uploadMessage, `${newDoc.title} registered.`);
      loadDocuments();
      loadIndexStatus();
      onCorpusChanged();
    } catch (error) {
      showMessage(uploadMessage, `Could not register the document. ${error.message}`, true);
    } finally {
      button.disabled = false;
    }
  });

  searchForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = searchForm.querySelector("button");
    if (button.disabled) return;
    button.disabled = true;
    searchResults.replaceChildren();
    showMessage(searchMessage, "Searching policies…");
    try {
      const data = await request("/api/knowledge/search", "POST", Object.fromEntries(new FormData(searchForm)), 25000);
      renderEvidence(data, searchResults, searchMessage);
    } catch (error) {
      showMessage(searchMessage, `Search failed. ${error.message}`, true);
    } finally {
      button.disabled = false;
    }
  });

  ticketForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = ticketForm.querySelector("button");
    if (!selectedTicket || button.disabled) return;
    const version = ++ticketsVersion;
    const ticket = selectedTicket;
    savedEvidence = undefined;
    button.disabled = true;
    ticketResults.replaceChildren();
    ticketMessage.dataset.warning = "false";
    showMessage(ticketMessage, "Finding relevant policies…");
    try {
      const method = document.querySelector("#ticket-policy-method").value;
      const data = await request(`/api/tickets/${ticket.id}/retrieve`, "POST", { method }, 25000);
      if (ticketsVersion !== version) return;
      savedEvidence = data;
      renderEvidence(data, ticketResults, ticketMessage);
      onEvidence(ticket.id, data);
      onRetrieved(ticket.id);
    } catch (error) {
      if (ticketsVersion === version) showMessage(ticketMessage, `Search failed. ${error.message}`, true);
    } finally {
      if (ticketsVersion === version) button.disabled = false;
    }
  });

  document.querySelector("#knowledge-date").valueAsDate = new Date();
  loadDocuments();
  loadIndexStatus();

  return {
    previewDocument(id, version, sectionId) { return showPreview(sourceUrl(id, version), sectionId); },
    getEvidence(ticketId, method) {
      return selectedTicket?.id === ticketId && savedEvidence?.method === method && !savedEvidence.is_stale
        ? savedEvidence : undefined;
    },
    async selectTicket(ticket) {
      selectedTicket = ticket;
      savedEvidence = undefined;
      const version = ++ticketsVersion;
      ticketForm.querySelector("button").disabled = false;
      ticketResults.replaceChildren();
      ticketMessage.dataset.warning = "false";
      showMessage(ticketMessage, "Checking for saved evidence…");
      try {
        const data = await request(`/api/tickets/${ticket.id}/retrieval`);
        if (ticketsVersion === version) {
          savedEvidence = data;
          renderEvidence(data, ticketResults, ticketMessage);
          onEvidence(ticket.id, data);
        }
      } catch (error) {
        if (ticketsVersion === version) {
          showMessage(ticketMessage, error.status === 404 ? "No policy search saved yet." : error.message, error.status !== 404);
        }
      }
    },
  };
}
