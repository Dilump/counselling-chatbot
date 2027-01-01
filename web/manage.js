const $ = (id) => document.getElementById(id);
const form = $("editor"), field = form.elements;
let data = { documents: [], universities: [], concerns: [] };
let place = "";      // "" = all documents, "All" = general advice, or a university name
let editing = "";    // file name, or "" for a new document
let before = "";     // the form as it was opened, to notice unsaved changes

async function send(address, body) {
  let response;
  try {
    response = await fetch(address, body && {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
  } catch { throw new Error("The page can’t reach the server. Check that server.py is running."); }
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(result.error || "Something went wrong. Check the terminal for details.");
  return result;
}

// Text is always added as plain text, never as HTML
function make(tag, text = "", className = "") {
  const element = document.createElement(tag);
  element.textContent = text;
  element.className = className;
  return element;
}
function button(text, label, action) {
  const b = make("button", text, "link");
  b.type = "button";
  b.ariaLabel = label;
  b.onclick = action;
  return b;
}
const many = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const placeName = (name) => (name === "All" ? "General advice" : name);
const concernsOf = (d) => [...new Set([...d.fixed, ...(d.concerns || "").split(",").map((c) => c.trim()).filter(Boolean)])];

async function load() {
  data = await send("/documents");
  if (place && place !== "All" && !data.universities.includes(place)) place = "";
  show();
}

function show() {
  const count = (name) => data.documents.filter((d) => !name || d.university === name).length;
  $("places").replaceChildren(...["", "All", ...data.universities].map((name) => {
    const b = make("button", name ? placeName(name) : "All documents");
    b.type = "button";
    b.ariaPressed = String(name === place);
    b.append(make("span", count(name)));
    b.onclick = () => { place = name; show(); };
    return b;
  }));

  const here = data.documents.filter((d) => !place || d.university === place);
  $("heading").textContent = place ? placeName(place) : "All documents";
  $("summary").textContent = `${many(here.length, "document")}, ${many(here.reduce((n, d) => n + d.chunks, 0), "chunk")}`;
  showIndex();
  showCoverage();
  showTable(here);
}

function showIndex() {
  const waiting = data.documents.filter((d) => !d.ready).length + data.removed_but_indexed;
  $("index").className = waiting ? "waiting" : "";
  $("indexText").textContent = waiting
    ? `${many(waiting, "change")} not in the chatbot yet. Update the index to use ${waiting === 1 ? "it" : "them"}.`
    : "The chatbot is using the latest version of every document.";
  $("update").hidden = !waiting;
}

function showCoverage() {
  // A university can use its own documents and the shared advice
  const usable = data.documents.filter((d) => !place || d.university === place || d.university === "All");
  $("coverText").textContent = place && place !== "All"
    ? `Documents ${place} students can get for each concern, including general advice.`
    : "Documents available for each student concern in the ontology.";
  $("cover").replaceChildren(...data.concerns.map((name) => {
    const n = usable.filter((d) => concernsOf(d).includes(name)).length;
    const item = make("li", name, n ? "" : "none");
    item.append(make("b", n || "None"));
    return item;
  }));
}

function showTable(here) {
  const words = $("search").value.trim().toLowerCase();
  const shown = here.filter((d) => `${d.title} ${d.text}`.toLowerCase().includes(words));
  $("list").replaceChildren(...shown.map((d) => {
    const row = make("tr", "", d.ready ? "" : "waiting");
    const title = make("td"), link = make("a", "Original page"), about = make("small", `${many(d.words, "word")}. `);
    link.href = d.source; link.target = "_blank"; link.rel = "noopener";
    about.append(link);
    title.append(make("span", d.title, "title"), about);
    const actions = make("td");
    actions.append(button("Edit", `Edit ${d.title}`, () => openForm(d)),
                   button("Remove", `Remove ${d.title}`, () => removeDocument(d)));
    row.append(title, make("td", placeName(d.university)), make("td", concernsOf(d).join(", ") || "None"),
               make("td", d.chunks, "number"), make("td", d.ready ? "In use" : "Not indexed yet"), actions);
    return row;
  }));
  document.querySelector("table").hidden = !shown.length;
  $("empty").hidden = Boolean(shown.length);
  $("empty").textContent = words ? "No documents match your search." : "No documents here yet. Use Add document to create the first one.";
}

// ---------- Add and edit ----------
const formState = () => JSON.stringify([...new FormData(form)].filter(([, value]) => typeof value === "string"));

function showFields() {
  $("uniField").hidden = field.type.value === "general";
  const n = field.text.value.split(/\s+/).filter(Boolean).length;
  $("count").textContent = many(n, "word");
}

function openForm(d) {
  form.reset();
  $("message").textContent = "";
  editing = d ? d.file : "";
  $("formTitle").textContent = d ? "Edit document" : "Add document";
  $("names").replaceChildren(...data.universities.map((name) => new Option(name)));
  $("concerns").replaceChildren(...data.concerns.map((name) => {
    const label = make("label"), box = make("input");
    box.type = "checkbox"; box.name = "concern"; box.value = name;
    box.checked = Boolean(d) && concernsOf(d).includes(name);
    box.disabled = Boolean(d) && d.fixed.includes(name);   // set in counselling.ttl, so not changed here
    if (box.disabled) label.title = "Set in counselling.ttl";
    label.append(box, name);
    return label;
  }));
  if (d) {
    for (const name of ["title", "type", "source", "text"]) field[name].value = d[name];
    field.university.value = d.university === "All" ? "" : d.university;
  } else {
    field.type.value = place === "All" ? "general" : "institutional";
    field.university.value = place === "All" ? "" : place;
  }
  showFields();
  before = formState();
  $("panel").showModal();
  field.title.focus();
}

function closeForm() {
  if (formState() !== before && !confirm("Close without saving your changes?")) return;
  $("panel").close();
}

form.onsubmit = async (event) => {
  event.preventDefault();
  const concerns = [...form.querySelectorAll("[name=concern]:checked:not(:disabled)")].map((box) => box.value);
  try {
    await send("/documents", { file: editing, title: field.title.value, type: field.type.value,
      university: field.university.value, source: field.source.value.trim(), text: field.text.value, concerns });
    $("panel").close();
    toast("Document saved.");
    await load();
  } catch (error) { $("message").textContent = error.message; }
};

// ---------- Remove, undo and update ----------
let toastTimer;
function toast(text, undo) {
  clearTimeout(toastTimer);
  $("toast").replaceChildren(make("span", text));
  if (undo) $("toast").append(button("Undo", "Undo remove", undo));
  $("toast").hidden = false;
  toastTimer = setTimeout(() => { $("toast").hidden = true; }, undo ? 10000 : 4000);
}

async function removeDocument(d) {
  try {
    const { removed } = await send("/documents/remove", { file: d.file });
    toast(`Removed “${d.title}”.`, async () => {
      try { await send("/documents/restore", { removed }); toast("Document restored."); await load(); }
      catch (error) { toast(error.message); }
    });
    await load();
  } catch (error) { toast(error.message); }
}

$("update").onclick = async () => {
  $("update").disabled = true;
  $("indexText").textContent = "Updating the index…";
  try {
    const { chunks } = await send("/index", {});
    toast(`Index updated with ${many(chunks, "chunk")}.`);
    await load();
  } catch (error) {
    $("index").className = "failed";
    $("indexText").textContent = error.message;
  }
  $("update").disabled = false;
};

$("add").onclick = () => openForm();
$("close").onclick = closeForm;
$("panel").oncancel = (event) => { event.preventDefault(); closeForm(); };
$("search").oninput = show;
form.oninput = showFields;
$("file").onchange = async () => {
  const file = $("file").files[0];
  if (file) { field.text.value = (await file.text()).trim(); showFields(); }
};
load().catch((error) => { $("index").className = "failed"; $("indexText").textContent = error.message; });
