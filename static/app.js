const dropzone = document.getElementById("dropzone");
const fileInput = document.getElementById("fileInput");
const fileNameEl = document.getElementById("fileName");
const processButton = document.getElementById("processButton");
const loadingEl = document.getElementById("loading");
const errorBox = document.getElementById("errorBox");
const resultsEl = document.getElementById("results");
const warningBox = document.getElementById("warningBox");
const fieldsTable = document.getElementById("fieldsTable");
const itemsBody = document.getElementById("itemsBody");
const rawTextEl = document.getElementById("rawText");

let selectedFile = null;

function setSelectedFile(file) {
  selectedFile = file;
  fileNameEl.textContent = file ? file.name : "";
  processButton.disabled = !file;
}

fileInput.addEventListener("change", (event) => {
  if (event.target.files && event.target.files[0]) {
    setSelectedFile(event.target.files[0]);
  }
});

["dragover", "dragenter"].forEach((eventName) => {
  dropzone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropzone.classList.add("dragover");
  });
});

["dragleave", "drop"].forEach((eventName) => {
  dropzone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropzone.classList.remove("dragover");
  });
});

dropzone.addEventListener("drop", (event) => {
  if (event.dataTransfer.files && event.dataTransfer.files[0]) {
    setSelectedFile(event.dataTransfer.files[0]);
  }
});

function showError(message) {
  errorBox.textContent = message;
  errorBox.classList.remove("hidden");
}

function hideError() {
  errorBox.classList.add("hidden");
  errorBox.textContent = "";
}

function fieldRow(label, value) {
  const tr = document.createElement("tr");
  const th = document.createElement("th");
  th.textContent = label;
  const td = document.createElement("td");
  td.textContent = value === null || value === undefined || value === "" ? "–" : value;
  tr.appendChild(th);
  tr.appendChild(td);
  return tr;
}

function formatAmount(value) {
  if (value === null || value === undefined) {
    return "–";
  }
  return value.toLocaleString("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " €";
}

function renderResults(data) {
  resultsEl.classList.remove("hidden");
  rawTextEl.textContent = data.raw_text || "";

  fieldsTable.innerHTML = "";
  itemsBody.innerHTML = "";
  warningBox.classList.add("hidden");

  if (data.warning) {
    warningBox.textContent = data.warning;
    warningBox.classList.remove("hidden");
  }

  const structured = data.structured;
  if (!structured) {
    return;
  }

  fieldsTable.appendChild(fieldRow("Absender", structured.absender));
  fieldsTable.appendChild(fieldRow("Empfänger", structured.empfaenger));
  fieldsTable.appendChild(fieldRow("Nummer", structured.nummer));
  fieldsTable.appendChild(fieldRow("Datum", structured.datum));
  fieldsTable.appendChild(fieldRow("Nettobetrag", formatAmount(structured.nettobetrag)));
  fieldsTable.appendChild(fieldRow("MwSt.", formatAmount(structured.mwst)));
  fieldsTable.appendChild(fieldRow("Gesamtbetrag", formatAmount(structured.gesamtbetrag)));
  fieldsTable.appendChild(fieldRow("IBAN", structured.iban));

  (structured.positionen || []).forEach((position) => {
    const tr = document.createElement("tr");

    const tdName = document.createElement("td");
    tdName.textContent = position.bezeichnung || "";

    const tdQty = document.createElement("td");
    tdQty.textContent = position.menge === null || position.menge === undefined ? "–" : position.menge;

    const tdPrice = document.createElement("td");
    tdPrice.textContent = formatAmount(position.einzelpreis);

    tr.appendChild(tdName);
    tr.appendChild(tdQty);
    tr.appendChild(tdPrice);
    itemsBody.appendChild(tr);
  });
}

processButton.addEventListener("click", async () => {
  if (!selectedFile) {
    return;
  }

  hideError();
  resultsEl.classList.add("hidden");
  loadingEl.classList.remove("hidden");
  processButton.disabled = true;

  const formData = new FormData();
  formData.append("file", selectedFile);

  try {
    const response = await fetch("/api/process", {
      method: "POST",
      body: formData,
    });

    const contentType = response.headers.get("content-type") || "";
    const data = contentType.includes("application/json") ? await response.json() : null;

    if (!response.ok) {
      const detail = data && data.detail ? data.detail : `Serverfehler (${response.status})`;
      showError(detail);
      return;
    }

    renderResults(data);
  } catch (err) {
    showError("Verbindung zum Server fehlgeschlagen: " + err.message);
  } finally {
    loadingEl.classList.add("hidden");
    processButton.disabled = false;
  }
});
