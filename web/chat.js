const $ = (id) => document.getElementById(id);
const messages = $("messages"), form = $("form"), box = $("question"), trace = $("trace");
const welcome = $("welcome");
let previous = "", previousType = "";   // the last question, for follow-up messages
let chatNumber = 0;   // changes when the chat is cleared

// Creates an element. Text is always added as plain text, never as HTML.
function make(tag, text = "", className = "") {
  const element = document.createElement(tag);
  element.textContent = text;
  element.className = className;
  return element;
}

function makeLink(text, address, className = "") {
  const link = make("a", text, className);
  link.href = address;
  if (address.startsWith("http")) { link.target = "_blank"; link.rel = "noopener"; }
  return link;
}

// Turns [1], web addresses, emails and helpline numbers into links
function addText(parent, text, hits) {
  const pattern = /(\[\d\]|https?:\/\/[^\s)]+|[\w.+-]+@[\w-]+(?:\.[\w-]+)+|\b(?:1926|1990|0\d{9})\b)/g;
  for (const part of text.split(pattern)) {
    const number = part.match(/^\[(\d)\]$/);
    if (number && hits[number[1] - 1]) parent.append(makeLink(part, hits[number[1] - 1].source, "cite"));
    else if (/^https?:/.test(part)) parent.append(makeLink(part, part));
    else if (/^[\w.+-]+@[\w-]+\./.test(part)) parent.append(makeLink(part, "mailto:" + part));
    else if (/^(1926|1990|0\d{9})$/.test(part)) parent.append(makeLink(part, "tel:" + part));
    else parent.append(part);
  }
}

function addReply(parent, text, hits) {
  let list = null;
  for (const line of text.replaceAll("**", "").split("\n")) {
    if (!line.trim()) { list = null; continue; }
    if (line.startsWith("- ")) {
      if (!list) { list = make("ul"); parent.append(list); }
      const item = make("li");
      addText(item, line.slice(2), hits);
      list.append(item);
    } else {
      list = null;
      const paragraph = make("p");
      addText(paragraph, line, hits);
      parent.append(paragraph);
    }
  }
}

function showTrace(r) {
  trace.replaceChildren();
  const names = { answer: "Answered from evidence", clarify: "Asked for more detail", greeting: "Greeting",
                  not_found: "Not enough evidence", crisis: "Safety response" };
  trace.append(make("h3", "Result"), make("p", `${names[r.type]} (${r.reason})`));

  if (r.type === "crisis") {
    trace.append(make("p", "The language model was not used. This is a fixed message, with contacts from the ontology."));
    return;
  }

  trace.append(make("h3", "Concerns found by the ontology"));
  if (r.concerns.length) r.concerns.forEach((c) => trace.append(make("span", c, "concern")));
  else trace.append(make("p", "None"));

  if (r.expanded) trace.append(make("h3", "Search text"), make("p", r.expanded));
  if (!r.hits.length) return;

  trace.append(make("h3", "Evidence"));
  const key = make("div", "", "key");
  key.append(make("span", "Similarity"), make("span", "Ontology boost", "boost"));
  trace.append(key);
  r.hits.forEach((hit, i) => {
    const row = make("details", "", "hit");
    const top = make("summary", `[${i + 1}] ${hit.title}, ${hit.score.toFixed(3)}`);
    const bar = make("div", "", "bar");
    const similarity = make("i"), boost = make("i");
    similarity.style.width = `${Math.max(0, hit.similarity) * 90}%`;
    boost.style.width = `${(hit.score - hit.similarity) * 90}%`;
    bar.append(similarity, boost);
    top.append(bar);
    row.append(top, make("p", hit.text), make("p", `File: ${hit.file}`));
    trace.append(row);
  });
}

function showReply(r) {
  const reply = make("article", "", `reply ${r.type}`);
  addReply(reply, r.reply, r.type === "answer" ? r.hits : []);
  if (r.type === "answer") {
    const sources = make("div", "Sources", "sources");
    const list = make("ol");
    for (const hit of r.hits) {
      const item = make("li");
      item.append(makeLink(hit.title, hit.source), " ",
                  make("span", hit.type === "institutional" ? "University information" : "General advice", `kind ${hit.type}`));
      list.append(item);
    }
    sources.append(list);
    reply.append(sources);
  }
  const button = make("button", "Show how this was made", "show");
  button.type = "button";
  button.onclick = () => { showTrace(r); document.querySelector("aside").scrollIntoView({ block: "nearest" }); };
  reply.append(button);
  showTrace(r);
  return reply;
}

async function ask(question) {
  const thisChat = chatNumber;
  welcome.remove();
  const asked = make("div", "", "asked");
  asked.append(make("p", question));
  const waiting = make("p", "Checking the documents…", "quiet reply");
  messages.append(asked, waiting);
  asked.scrollIntoView({ block: "start" });
  $("send").disabled = true;

  let reply;
  try {
    const response = await fetch("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, previous, previous_type: previousType, university: $("university").value, use_ontology: $("ontology").checked }),
    });
    const r = await response.json();
    if (thisChat !== chatNumber) return;
    if (!response.ok) throw new Error(r.error);
    reply = showReply(r);
    previous = r.question;
    previousType = r.type;
  } catch (error) {
    if (thisChat !== chatNumber) return;
    const text = error instanceof TypeError || error instanceof SyntaxError
      ? "The page can’t reach the chatbot. Check that server.py is running, then ask again." : error.message;
    reply = make("p", text + " If you need urgent help, call 1926.", "reply failed");
  } finally {
    $("send").disabled = false;
  }
  waiting.replaceWith(reply);
  asked.scrollIntoView({ block: "start" });
}

form.onsubmit = (event) => {
  event.preventDefault();
  const question = box.value.trim();
  if (!question || $("send").disabled) return;
  box.value = "";
  box.style.height = "auto";
  ask(question);
};
// Enter sends, Shift + Enter starts a new line
box.onkeydown = (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) { event.preventDefault(); form.requestSubmit(); }
};
box.oninput = () => { box.style.height = "auto"; box.style.height = box.scrollHeight + 3 + "px"; };
document.querySelectorAll(".starters button").forEach((b) => { b.onclick = () => ask(b.textContent); });
$("clear").onclick = () => {
  chatNumber++;
  previous = previousType = "";
  messages.replaceChildren(welcome);
  trace.replaceChildren(make("p", "Ask a question to see the concerns, search and evidence behind the answer.", "quiet"));
  box.focus();
};
$("university").onchange = () => $("clear").click();   // answers from two universities must not mix
fetch("/model").then((r) => r.json()).then((r) => {
  $("model").textContent = `Local model: ${r.model}`;
  $("university").replaceChildren(...r.universities.map((name) => new Option(name, name, false, name === r.default)));
}).catch(() => {});
