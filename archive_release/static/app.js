"use strict";
const byId = id => document.getElementById(id);
const form = byId("intake");
const detail = byId("detail");
const sourceLabels = {consent:"Participant consent",rights:"Distribution rights",technical:"Master verification"};
const stages = {extract:"Awaiting extraction",review:"Awaiting review",ready:"Awaiting decision",held:"Held",approved:"Approved",rejected:"Rejected"};
let selected = null;
let busy = false;

function element(tag, content, className) {
  const node = document.createElement(tag);
  node.textContent = content;
  if (tag === "button") node.disabled = busy;
  if (className) node.className = className;
  return node;
}

async function api(path, body) {
  const options = body === undefined ? {} : {
    method:"POST", headers:{"Content-Type":"application/json","X-Archive-Action":"1"},
    body:JSON.stringify(body)
  };
  const response = await fetch("/api" + path, options);
  const data = await response.json();
  if (!response.ok) {
    const error = Array.isArray(data.detail) ? data.detail.map(item => item.msg).join(" ") : data.detail;
    throw new Error(error || "Request failed.");
  }
  return data;
}

function message(text) {
  const box = byId("message");
  box.hidden = !text;
  box.textContent = text || "";
}

async function task(work) {
  if (busy) return;
  busy = true;
  byId("workspace").setAttribute("aria-busy", "true");
  const buttons = [...document.querySelectorAll("button")];
  buttons.forEach(button => button.disabled = true);
  message("");
  try { await work(); }
  catch (error) { message(error.message); }
  finally {
    busy = false;
    byId("workspace").removeAttribute("aria-busy");
    document.querySelectorAll("button").forEach(button => button.disabled = false);
  }
}

async function queue() {
  const cases = await api("/cases");
  const list = byId("cases");
  list.replaceChildren();
  for (const item of cases) {
    const li = element("li", "");
    const button = element("button", item.title + " · " + stages[item.stage]);
    button.type = "button";
    if (item.id === selected) button.setAttribute("aria-current","true");
    button.onclick = () => task(async () => {show(await api("/cases/" + item.id)); await queue();});
    li.append(button); list.append(li);
  }
}

function show(record) {
  selected = record.id;
  form.hidden = true;
  detail.hidden = false;
  const title = element("h2", record.packet.title);
  title.tabIndex = -1;
  detail.replaceChildren(title, element("span", stages[record.stage], "tag"), element("p", record.model));
  if (record.review) detail.append(element("p", record.review.reason));
  if (record.decision) {
    detail.append(element("p", "Operator note: " + record.decision.note));
    if (record.decision.verified?.length) {
      detail.append(element("p", "Verified by operator: " + record.decision.verified
        .map(kind => sourceLabels[kind]).join(", ")));
    }
  }
  detail.append(element("h3","Evidence"));
  for (const [kind, label] of Object.entries(sourceLabels)) {
    const source = record.packet.sources.find(item => item.kind === kind);
    const finding = record.findings?.findings.find(item => item.kind === kind);
    const disclosure = element("details","");
    disclosure.append(element("summary", label + (finding ? " · " + finding.signal : "")));
    if (finding?.signal !== "unknown" && finding?.quote) {
      disclosure.append(element("blockquote", finding.quote));
    }
    disclosure.append(element("p", source?.text || "Source missing."));
    detail.append(disclosure);
  }
  const actions = element("div","","actions");
  detail.append(element("h3","Next action"), actions);
  if (["extract","review"].includes(record.stage)) {
    const advance = element("button", record.stage === "extract" ? "Extract evidence" : "Review evidence", "primary");
    advance.onclick = () => task(async () => {
      const updated = await api("/cases/" + record.id + "/advance", {stage:record.stage});
      show(updated);
      if (updated.failures > record.failures) message("Stage failed. Retry is available.");
      await queue();
    });
    actions.append(advance);
  } else if (["ready","held"].includes(record.stage)) {
    const checkboxes = new Map();
    if (record.stage === "ready") {
      const attestations = element("fieldset", "");
      attestations.append(element("legend", "Confirm each criterion from the full source"));
      for (const [kind, text] of Object.entries(sourceLabels)) {
        const check = document.createElement("input");
        check.type = "checkbox";
        const label = element("label", text, "attestation");
        label.prepend(check);
        checkboxes.set(kind, check);
        attestations.append(label);
      }
      actions.before(attestations);
    }
    const label = element("label","Decision note");
    const note = document.createElement("textarea");
    note.maxLength = 300; note.rows = 2;
    label.append(note); actions.before(label);
    const choices = record.stage === "ready" ? ["approve","reject"] : ["reject"];
    for (const action of choices) {
      const button = element("button", action === "approve" ? "Approve case" : "Reject case",
                             action === "approve" ? "primary" : "");
      button.onclick = () => task(async () => {
        if (!note.value.trim()) { note.focus(); throw new Error("Enter a decision note."); }
        const verified = [];
        if (action === "approve") {
          for (const [kind, check] of checkboxes) {
            if (!check.checked) {
              check.focus();
              throw new Error("Confirm all three criteria before approving.");
            }
            verified.push(kind);
          }
        }
        show(await api("/cases/" + record.id + "/decision", {action, note:note.value, verified}));
        await queue();
      });
      actions.append(button);
    }
  } else { actions.append(element("p","Decision recorded.")); }
  const log = element("ol","");
  for (const event of record.events) {
    log.append(element("li", new Date(event.at).toLocaleTimeString() + " · " + event.event));
  }
  detail.append(element("h3","Audit trail"),log);
  title.focus();
}

function sample(complete) {
  form.elements.title.value = complete ? "Spring recital · master export" : "Guest performance · pending rights";
  form.elements.consent.value = "All participants signed the public distribution release.";
  form.elements.rights.value = complete ? "Public distribution rights were verified for all included material." : "Permission for the opening track is pending.";
  form.elements.technical.value = "The exported master passed playback and checksum verification.";
}
byId("complete").onclick = () => sample(true);
byId("incomplete").onclick = () => sample(false);
byId("new").onclick = () => task(async () => {
  selected = null; detail.hidden = true; form.hidden = false;
  form.reset(); form.elements.title.focus(); await queue();
});
form.onsubmit = event => {
  event.preventDefault();
  task(async () => {
    const sources = Object.keys(sourceLabels).map(kind => ({kind,text:form.elements[kind].value.trim()}))
      .filter(source => source.text);
    show(await api("/cases", {title:form.elements.title.value,sources}));
    await queue();
  });
};
task(async () => { byId("mode").textContent = (await api("/config")).model; await queue(); });
