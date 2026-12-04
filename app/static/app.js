const state = {
  selectedDocId: null,
  documents: [],
  summarizeMode: "pdf",
};

const healthDot = document.getElementById("health-dot");
const dropzone = document.getElementById("dropzone");
const pdfFileInput = document.getElementById("pdf-file");
const addPdfBtn = document.getElementById("add-pdf-btn");
const uploadFeedback = document.getElementById("upload-feedback");
const documentsList = document.getElementById("documents-list");
const refreshDocsBtn = document.getElementById("refresh-docs-btn");
const scopeSelect = document.getElementById("scope-select");

const welcomeState = document.getElementById("welcome-state");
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

function formatDocTitle(filename) {
  return filename.replace(/\.pdf$/i, "").replace(/[_-]+/g, " ").trim() || filename;
}

function showFeedback(message, isError = false) {
  uploadFeedback.textContent = message;
  uploadFeedback.className = `feedback ${isError ? "error" : "ok"}`;
}

function setScope(docId) {
  state.selectedDocId = docId;
  scopeSelect.value = docId === null ? "" : String(docId);
  for (const li of documentsList.querySelectorAll(".doc-item")) {
    li.classList.toggle("active", Number(li.dataset.docId) === docId);
  }
}

async function checkHealth() {
  try {
    const res = await fetch("/health");
    const data = await res.json();
    if (!res.ok) throw new Error();
    if (data.database === "connected") {
      healthDot.className = "health-dot ok";
      healthDot.title = "API OK · PostgreSQL + pgvector connected";
    } else {
      healthDot.className = "health-dot warn";
      healthDot.title = `API OK · DB status: ${data.database}`;
    }
  } catch {
    healthDot.className = "health-dot err";
    healthDot.title = "API unreachable";
  }
}

function renderScopeDropdown() {
  const prev = state.selectedDocId;
  scopeSelect.innerHTML = '<option value="">All documents</option>';
  for (const doc of state.documents) {
    const opt = document.createElement("option");
    opt.value = String(doc.id);
    opt.textContent = formatDocTitle(doc.filename);
    scopeSelect.appendChild(opt);
  }
  if (prev !== null && state.documents.some((d) => d.id === prev)) {
    scopeSelect.value = String(prev);
  } else {
    state.selectedDocId = state.documents.length > 0 ? state.documents[0].id : null;
    scopeSelect.value = state.selectedDocId === null ? "" : String(state.selectedDocId);
  }
}

async function loadDocuments() {
  try {
    const res = await fetch("/documents");
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Could not fetch documents");

    state.documents = data.documents || [];
    renderScopeDropdown();
    documentsList.innerHTML = "";

    if (state.documents.length === 0) {
      documentsList.innerHTML =
        '<li class="empty-docs">No PDFs uploaded yet.</li>';
      return;
    }

    for (const doc of state.documents) {
      const li = document.createElement("li");
      li.className = "doc-item";
      li.dataset.docId = String(doc.id);

      const left = document.createElement("div");
      left.className = "doc-left";

      const icon = document.createElement("span");
      icon.className = "doc-icon";
      icon.innerHTML =
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line></svg>';

      const textWrap = document.createElement("div");
      textWrap.className = "doc-text";

      const name = document.createElement("div");
      name.className = "doc-name";
      name.textContent = formatDocTitle(doc.filename);
      name.title = doc.filename;

      const status = document.createElement("div");
      status.className = "doc-status";
      status.textContent = "Ready to ask";
      status.title = `${doc.chunk_count} indexed chunks`;

      textWrap.append(name, status);
      left.append(icon, textWrap);

      const actions = document.createElement("div");
      actions.className = "doc-actions";

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "doc-action-btn delete";
      delBtn.title = "Delete document";
      delBtn.textContent = "×";
      delBtn.addEventListener("click", async (e) => {
        e.stopPropagation();
        await deleteDocument(doc.id, doc.filename);
      });

      actions.append(delBtn);
      li.append(left, actions);
      li.addEventListener("click", () => setScope(doc.id));
      documentsList.appendChild(li);
    }

    setScope(state.selectedDocId);
  } catch (err) {
    documentsList.innerHTML = `<li class="empty-docs">${err.message}</li>`;
  }
}

async function uploadPdfFile(file) {
  if (!file) return;
  addPdfBtn.disabled = true;
  addPdfBtn.textContent = "Indexing...";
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
      `Indexed "${formatDocTitle(data.document.filename)}" (${data.pages_processed} pages).`
    );
    state.selectedDocId = data.document.id;
    await loadDocuments();
  } catch (err) {
    showFeedback(err.message, true);
  } finally {
    pdfFileInput.value = "";
    addPdfBtn.disabled = false;
    addPdfBtn.textContent = "Add a PDF";
  }
}

async function deleteDocument(docId, filename) {
  try {
    const res = await fetch(`/documents/${docId}`, { method: "DELETE" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Delete failed");
    if (state.selectedDocId === docId) state.selectedDocId = null;
    showFeedback(`Removed "${formatDocTitle(filename)}".`);
    await loadDocuments();
  } catch (err) {
    showFeedback(err.message, true);
  }
}

addPdfBtn.addEventListener("click", () => pdfFileInput.click());
pdfFileInput.addEventListener("change", () => {
  if (pdfFileInput.files.length > 0) {
    uploadPdfFile(pdfFileInput.files[0]);
  }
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
    uploadPdfFile(e.dataTransfer.files[0]);
  }
});

scopeSelect.addEventListener("change", () => {
  const val = scopeSelect.value;
  setScope(val ? Number(val) : null);
});

refreshDocsBtn.addEventListener("click", loadDocuments);

async function submitQuestion(rawQuestion) {
  const question = rawQuestion.trim();
  if (!question) return;

  welcomeState.classList.add("hidden");
  qaThread.classList.remove("hidden");

  const entry = document.createElement("div");
  entry.className = "qa-entry";

  const qBubble = document.createElement("div");
  qBubble.className = "qa-question";
  qBubble.textContent = question;

  const aBubble = document.createElement("div");
  aBubble.className = "qa-answer loading";
  aBubble.textContent = "Searching documents and generating answer...";

  entry.append(qBubble, aBubble);
  qaThread.appendChild(entry);
  qaThread.scrollIntoView({ block: "end", behavior: "smooth" });

  questionInput.value = "";
  questionInput.style.height = "auto";
  askBtn.disabled = true;

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 45000);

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
      signal: controller.signal,
    });

    let data = {};
    try {
      data = await res.json();
    } catch {
      throw new Error(`Unexpected server response (HTTP ${res.status}).`);
    }
    if (!res.ok) throw new Error(data.detail || "Question failed");

    aBubble.classList.remove("loading");
    aBubble.textContent = data.answer;

    if (data.sources && data.sources.length > 0) {
      const sec = document.createElement("div");
      sec.className = "sources-section";

      const title = document.createElement("div");
      title.className = "sources-title";
      title.textContent = "Sources";

      const grid = document.createElement("div");
      grid.className = "sources-grid";
      for (const src of data.sources) {
        const card = document.createElement("div");
        card.className = "source-card";

        const head = document.createElement("div");
        head.className = "source-head";
        head.textContent = `${formatDocTitle(src.filename)} · Page ${src.page_number}`;

        const excerpt = document.createElement("div");
        excerpt.className = "source-excerpt";
        excerpt.textContent = src.excerpt;

        card.append(head, excerpt);
        grid.appendChild(card);
      }
      sec.append(title, grid);
      aBubble.appendChild(sec);
    }
  } catch (err) {
    aBubble.classList.remove("loading");
    aBubble.classList.add("error");
    const msg =
      err.name === "AbortError"
        ? "Request timed out after 45s. Please try again."
        : err.message;
    aBubble.textContent = `Error: ${msg}`;
  } finally {
    clearTimeout(timeoutId);
    askBtn.disabled = false;
    entry.scrollIntoView({ block: "end", behavior: "smooth" });
  }
}

askForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  await submitQuestion(questionInput.value);
});

questionInput.addEventListener("keydown", async (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    if (!askBtn.disabled && questionInput.value.trim()) {
      await submitQuestion(questionInput.value);
    }
  }
});

questionInput.addEventListener("input", () => {
  questionInput.style.height = "auto";
  questionInput.style.height = `${Math.min(questionInput.scrollHeight, 140)}px`;
});

for (const pill of document.querySelectorAll(".pill-btn")) {
  pill.addEventListener("click", () => {
    submitQuestion(pill.dataset.prompt || pill.textContent);
  });
}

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
      ? `${formatDocTitle(data.filename)} (${data.pages} pages)\n\n`
      : "";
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
