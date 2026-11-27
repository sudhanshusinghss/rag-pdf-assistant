const state = {
  selectedDocId: null,
  selectedDocName: null,
  summarizeMode: "pdf",
};

const healthBadge = document.getElementById("health-badge");
const uploadForm = document.getElementById("upload-form");
const pdfFileInput = document.getElementById("pdf-file");
const dropzone = document.getElementById("dropzone");
const fileLabel = document.getElementById("file-label");
const uploadBtn = document.getElementById("upload-btn");
const uploadFeedback = document.getElementById("upload-feedback");
const documentsList = document.getElementById("documents-list");
const refreshDocsBtn = document.getElementById("refresh-docs-btn");
const scopeAllBtn = document.getElementById("scope-all-btn");
const activeScopeLabel = document.getElementById("active-scope-label");
const qaThread = document.getElementById("qa-thread");
const askForm = document.getElementById("ask-form");
const questionInput = document.getElementById("question-input");
const askBtn = document.getElementById("ask-btn");
const topKSelect = document.getElementById("top-k-select");

const summarizeForm = document.getElementById("summarize-form");
const sumPdfGroup = document.getElementById("sum-pdf-group");
const sumTextGroup = document.getElementById("sum-text-group");
const sumPdfFile = document.getElementById("sum-pdf-file");
const sumTextInput = document.getElementById("sum-text-input");
const sumLength = document.getElementById("sum-length");
const sumFocus = document.getElementById("sum-focus");
const summarizeBtn = document.getElementById("summarize-btn");
const summarizeResult = document.getElementById("summarize-result");

function showFeedback(el, message, isError = false) {
  el.textContent = message;
  el.className = `feedback ${isError ? "error" : "ok"}`;
}

function setScope(docId, filename) {
  state.selectedDocId = docId;
  state.selectedDocName = filename;
  scopeAllBtn.classList.toggle("active", docId === null);
  activeScopeLabel.textContent =
    docId === null ? "All indexed documents" : `${filename} (ID ${docId})`;
  renderDocSelection();
}

function renderDocSelection() {
  for (const li of documentsList.querySelectorAll(".doc-item")) {
    const id = Number(li.dataset.docId);
    li.classList.toggle("active", id === state.selectedDocId);
  }
}

async function checkHealth() {
  try {
    const res = await fetch("/health");
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Health check failed");

    if (data.database === "connected") {
      healthBadge.textContent = "API OK · DB Connected";
      healthBadge.className = "status-pill status-ok";
    } else {
      healthBadge.textContent = "API OK · DB Unavailable";
      healthBadge.className = "status-pill status-warn";
    }
  } catch {
    healthBadge.textContent = "API Offline";
    healthBadge.className = "status-pill status-error";
  }
}

async function loadDocuments() {
  try {
    const res = await fetch("/documents");
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Could not fetch documents");

    documentsList.innerHTML = "";
    if (!data.documents || data.documents.length === 0) {
      documentsList.innerHTML =
        '<li class="empty-state">No PDFs indexed yet. Upload one above.</li>';
      return;
    }

    for (const doc of data.documents) {
      const li = document.createElement("li");
      li.className = "doc-item";
      li.dataset.docId = String(doc.id);

      const meta = document.createElement("div");
      meta.className = "doc-meta";

      const name = document.createElement("div");
      name.className = "doc-name";
      name.textContent = doc.filename;

      const sub = document.createElement("div");
      sub.className = "doc-sub";
      sub.textContent = `ID ${doc.id} · ${doc.chunk_count} chunks`;

      meta.append(name, sub);

      const actions = document.createElement("div");
      actions.className = "doc-actions";

      const infoBtn = document.createElement("button");
      infoBtn.type = "button";
      infoBtn.className = "btn-mini";
      infoBtn.textContent = "Pages";
      infoBtn.addEventListener("click", async (e) => {
        e.stopPropagation();
        await inspectDocument(doc.id);
      });

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn-mini danger";
      delBtn.textContent = "Delete";
      delBtn.addEventListener("click", async (e) => {
        e.stopPropagation();
        await deleteDocument(doc.id, doc.filename);
      });

      actions.append(infoBtn, delBtn);
      li.append(meta, actions);
      li.addEventListener("click", () => setScope(doc.id, doc.filename));
      documentsList.appendChild(li);
    }
    renderDocSelection();
  } catch (err) {
    documentsList.innerHTML = `<li class="empty-state">${err.message}</li>`;
  }
}

async function inspectDocument(docId) {
  try {
    const res = await fetch(`/documents/${docId}`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Failed to load details");
    const pagesText = data.pages.length ? data.pages.join(", ") : "none";
    showFeedback(
      uploadFeedback,
      `${data.filename} (ID ${data.id}): ${data.chunk_count} chunks across pages [${pagesText}].`
    );
  } catch (err) {
    showFeedback(uploadFeedback, err.message, true);
  }
}

async function deleteDocument(docId, filename) {
  try {
    const res = await fetch(`/documents/${docId}`, { method: "DELETE" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Delete failed");
    if (state.selectedDocId === docId) setScope(null, null);
    showFeedback(uploadFeedback, `Deleted ${filename}.`);
    await loadDocuments();
  } catch (err) {
    showFeedback(uploadFeedback, err.message, true);
  }
}

pdfFileInput.addEventListener("change", () => {
  const file = pdfFileInput.files[0];
  fileLabel.textContent = file ? file.name : "Choose a PDF file";
});

dropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropzone.classList.add("dragover");
});

dropzone.addEventListener("dragleave", () => {
  dropzone.classList.remove("dragover");
});

dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropzone.classList.remove("dragover");
  if (e.dataTransfer.files.length > 0) {
    pdfFileInput.files = e.dataTransfer.files;
    fileLabel.textContent = e.dataTransfer.files[0].name;
  }
});

uploadForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const file = pdfFileInput.files[0];
  if (!file) return;

  uploadBtn.disabled = true;
  uploadBtn.textContent = "Indexing PDF...";
  uploadFeedback.className = "feedback hidden";

  try {
    const formData = new FormData();
    formData.append("file", file);
    const res = await fetch("/documents/upload", {
      method: "POST",
      body: formData,
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Upload failed");

    showFeedback(
      uploadFeedback,
      `Indexed "${data.document.filename}" (${data.pages_processed} pages, ${data.chunks_created} chunks).`
    );
    uploadForm.reset();
    fileLabel.textContent = "Choose a PDF file";
    await loadDocuments();
    setScope(data.document.id, data.document.filename);
  } catch (err) {
    showFeedback(uploadFeedback, err.message, true);
  } finally {
    uploadBtn.disabled = false;
    uploadBtn.textContent = "Upload & Index";
  }
});

scopeAllBtn.addEventListener("click", () => setScope(null, null));
refreshDocsBtn.addEventListener("click", loadDocuments);

askForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const question = questionInput.value.trim();
  if (!question) return;

  const welcome = qaThread.querySelector(".welcome-card");
  if (welcome) welcome.remove();

  const entry = document.createElement("div");
  entry.className = "qa-entry";

  const qBubble = document.createElement("div");
  qBubble.className = "qa-question";
  qBubble.textContent = question;

  const aBubble = document.createElement("div");
  aBubble.className = "qa-answer";
  aBubble.textContent = "Searching documents and generating answer...";

  entry.append(qBubble, aBubble);
  qaThread.appendChild(entry);
  qaThread.scrollTop = qaThread.scrollHeight;

  questionInput.value = "";
  askBtn.disabled = true;

  try {
    const payload = {
      question,
      top_k: Number(topKSelect.value),
    };
    if (state.selectedDocId !== null) {
      payload.document_id = state.selectedDocId;
    }

    const res = await fetch("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Question failed");

    aBubble.textContent = data.answer;

    if (data.sources && data.sources.length > 0) {
      const grid = document.createElement("div");
      grid.className = "sources-grid";
      for (const src of data.sources) {
        const card = document.createElement("div");
        card.className = "source-card";

        const head = document.createElement("div");
        head.className = "source-head";
        head.textContent = `${src.filename} · Page ${src.page_number} (${Math.round(
          src.score * 100
        )}%)`;

        const excerpt = document.createElement("div");
        excerpt.className = "source-excerpt";
        excerpt.textContent = src.excerpt;

        card.append(head, excerpt);
        grid.appendChild(card);
      }
      aBubble.appendChild(grid);
    }
  } catch (err) {
    aBubble.classList.add("error");
    aBubble.textContent = `Error: ${err.message}`;
  } finally {
    askBtn.disabled = false;
    qaThread.scrollTop = qaThread.scrollHeight;
  }
});

for (const tab of document.querySelectorAll(".tab")) {
  tab.addEventListener("click", () => {
    const target = tab.dataset.tab;
    for (const btn of document.querySelectorAll(".tab")) {
      btn.classList.toggle("active", btn === tab);
    }
    for (const panel of document.querySelectorAll(".tab-content")) {
      panel.classList.toggle("active", panel.id === `tab-${target}`);
    }
  });
}

for (const modeBtn of document.querySelectorAll(".mode-btn")) {
  modeBtn.addEventListener("click", () => {
    state.summarizeMode = modeBtn.dataset.mode;
    for (const btn of document.querySelectorAll(".mode-btn")) {
      btn.classList.toggle("active", btn === modeBtn);
    }
    sumPdfGroup.classList.toggle("hidden", state.summarizeMode !== "pdf");
    sumTextGroup.classList.toggle("hidden", state.summarizeMode !== "text");
  });
}

summarizeForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  summarizeBtn.disabled = true;
  summarizeBtn.textContent = "Generating...";
  summarizeResult.className = "summary-result hidden";

  try {
    let res;
    if (state.summarizeMode === "pdf") {
      const file = sumPdfFile.files[0];
      if (!file) throw new Error("Please select a PDF file to summarize.");
      const formData = new FormData();
      formData.append("file", file);
      formData.append("length", sumLength.value);
      if (sumFocus.value.trim()) formData.append("focus", sumFocus.value.trim());
      res = await fetch("/summarize/pdf", { method: "POST", body: formData });
    } else {
      const text = sumTextInput.value.trim();
      if (!text) throw new Error("Please enter text to summarize.");
      res = await fetch("/summarize/text", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text,
          length: sumLength.value,
          focus: sumFocus.value.trim() || null,
        }),
      });
    }

    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Summarization failed");

    const meta = data.filename
      ? `File: ${data.filename} (${data.pages} pages) · Model: ${data.model}\n\n`
      : `Model: ${data.model}\n\n`;
    summarizeResult.textContent = `${meta}${data.summary}`;
    summarizeResult.className = "summary-result";
  } catch (err) {
    summarizeResult.textContent = `Error: ${err.message}`;
    summarizeResult.className = "summary-result error";
  } finally {
    summarizeBtn.disabled = false;
    summarizeBtn.textContent = "Generate Summary";
  }
});

checkHealth();
loadDocuments();

