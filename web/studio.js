"use strict";
const $ = id => document.getElementById(id);
const esc = value => String(value).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const options = values => values.map(v => `<option>${esc(v)}</option>`).join("");
const nameOfReviewer = () => $("name").value.trim();
$("name").value = localStorage.getItem("reviewer") || "";
let data, selected, historyMode = false;
const drafts = new Map();

function progress(item) {
  const sections = new Set(data.reviews.filter(r => r.recipe === item.key &&
    r.version === item.version && r.reviewer === nameOfReviewer()).map(r => r.section));
  return sections.size === item.sections.length ? "Complete" : "Pending";
}

function render() {
  $("title").textContent = historyMode ? "Review history" : "Review queue";
  $("workspace").hidden = historyMode;
  $("records").hidden = !historyMode;
  $("queue").classList.toggle("active", !historyMode);
  $("historyTab").classList.toggle("active", historyMode);
  if (historyMode) return historyView();
  const query = $("search").value.toLowerCase();
  const items = data.items.filter(i =>
    (!$("domain").selectedIndex || i.domain === $("domain").value) &&
    (!$("filter").selectedIndex || progress(i) === $("filter").value) &&
    [i.title,i.key,i.prompt].join(" ").toLowerCase().includes(query));
  if (!items.includes(selected)) selected = items[0];
  $("count").textContent = items.length + " shown · " +
    data.items.filter(i => progress(i) === "Complete").length + "/" + data.items.length + " complete";
  const list = $("list");
  list.replaceChildren();
  for (const item of items) {
    const button = document.createElement("button");
    button.classList.toggle("active", selected === item);
    button.innerHTML = `<small>${progress(item)==="Complete"?"✓ ":""}${esc(item.key)} · ${esc(item.domain)}</small>${esc(item.title)}`;
    button.onclick = () => {
      selected = item;
      $("status").textContent = "";
      render();
      if (innerWidth <= 760) $("detail").scrollIntoView();
    };
    list.append(button);
  }
  detail();
}

function reference(item) {
  const r = item.rubric;
  return `<div class="box"><h3>AIKU reference · ${esc(r.expected_disposition.replaceAll("_"," "))}</h3>
    <p>${esc(r.hypothesis_rubric)}</p>
    <b>Evidence to request</b><ul>${r.evidence_facets.map(f=>`<li>${esc(f.description)}</li>`).join("")}</ul>
    <b>Decision rubric</b><p>${esc(r.decision_rubric)}</p>
    <div class="muted">${r.reference_units.map(u=>esc(u.unit_id+" @ "+u.revision)).join(" · ")}</div></div>`;
}

function detail() {
  const item = selected, panel = $("detail");
  if (!item) { panel.textContent = "No matching items."; return; }
  const key = JSON.stringify([item.key, item.version]);
  if (!drafts.has(key)) drafts.set(key, {assessment:"", revealed:false, section:0, verdict:"", rationale:"", replacement:""});
  const d = drafts.get(key);
  panel.innerHTML = `<div class="row"><small>${esc(item.key)} / ${esc(item.domain)}</small>
    <span class="badge">${progress(item)}</span></div>
    <h2>${esc(item.title)}</h2>
    <div class="muted">${item.suite?"AIKU evaluation v"+esc(item.suite):"Markdown recipe"} · ${esc(item.version.slice(0,10))} · Read only</div>`;
  if (item.prompt) {
    panel.innerHTML += `<p class="prompt">${esc(item.prompt)}</p>`;
    if (progress(item)==="Complete") {
      panel.innerHTML += reference(item) + "<p>Review saved. See History for your assessment.</p>";
      return;
    }
    if (!d.revealed) {
      panel.innerHTML += `<label>Independent assessment
        <textarea id="assessment" rows="5" placeholder="What would you investigate? What evidence would change your decision?"></textarea></label>
        <div class="row"><span class="muted">Your answer locks when you reveal the rubric.</span>
        <button id="reveal">Reveal reference →</button></div>`;
      $("assessment").value = d.assessment;
      $("assessment").oninput = e => d.assessment = e.target.value;
      $("reveal").onclick = () => {
        if (!d.assessment.trim()) return $("assessment").focus();
        d.revealed = true;
        detail();
      };
      return;
    }
    panel.innerHTML += `<h3>Your assessment</h3><p class="copy">${esc(d.assessment)}</p>` + reference(item);
  } else {
    panel.innerHTML += `<h3>Review section</h3><select id="section" aria-label="Section">${options(item.sections.map(s=>s.name))}</select>
      <div class="box copy">${esc(item.sections[d.section].body)}</div>`;
  }
  panel.innerHTML += `<form id="review">
    <label>Verdict<select id="verdict" required><option value="">Choose a verdict</option>${options(data.verdicts)}</select></label>
    <label id="proposal" hidden>Proposed replacement for ${esc(item.sections[d.section].name)}
    <textarea id="replacement"></textarea></label>
    <label>Rationale and evidence<textarea id="rationale" required placeholder="Explain your verdict and any missing evidence."></textarea></label>
    <p role="alert" class="error" id="error"></p>
    <div class="row"><span class="muted">Saves locally. No changes to AIKU.</span><button>Submit review</button></div></form>`;
  if ($("section")) {
    $("section").selectedIndex = d.section;
    $("section").onchange = e => {
      d.section = e.target.selectedIndex;
      d.verdict = d.replacement = d.rationale = "";
      detail();
    };
  }
  for (const field of ["verdict","rationale","replacement"]) {
    $(field).value = d[field];
    $(field).oninput = e => d[field] = e.target.value;
  }
  $("verdict").onchange = () => {
    d.verdict = $("verdict").value;
    $("proposal").hidden = d.verdict !== "Revise";
    $("replacement").required = !$("proposal").hidden;
  };
  $("verdict").onchange();
  $("review").onsubmit = async e => {
    e.preventDefault();
    const reviewer = nameOfReviewer();
    if (!reviewer) {
      $("error").textContent = "Enter a reviewer name above.";
      $("name").focus();
      return;
    }
    const button = e.submitter;
    button.disabled = true;
    try {
      const response = await fetch("/api/reviews", {method:"POST", headers:{"Content-Type":"application/json"},
        body: JSON.stringify({...d, reviewer, key:item.key, version:item.version,
          replacement:d.verdict==="Revise"?d.replacement:""})});
      if (!response.ok) throw Error((await response.json()).error || "Unable to save.");
      drafts.delete(key);
      $("status").className = "ok";
      $("status").textContent = item.key + " saved. Review available in History.";
      await load();
      window.scrollTo(0,0);
    } catch (err) {
      if ($("error")) $("error").textContent = err.message;
    } finally { button.disabled = false; }
  };
}

function historyView() {
  $("records").innerHTML = data.reviews.map(r => {
    const item = r.snapshot, section = item.sections[r.section];
    return `<article><div class="row"><small>${esc(r.recipe)} · ${esc(r.version.slice(0,10))}</small>
      <span class="badge">${esc(r.verdict)}</span></div><h2>${esc(item.title)}</h2>
      <p class="muted">${esc(r.reviewer)} · ${esc(r.created)} UTC · ${esc(section.name)}</p>
      ${item.prompt?`<p>${esc(item.prompt)}</p><b>Independent assessment</b><p class="copy">${esc(r.assessment)}</p>`:""}
      <b>Rationale</b><p class="copy">${esc(r.rationale)}</p>
      <details ${r.replacement?"open":""}><summary>Original reference</summary>
      ${item.prompt?reference(item):`<div class="box copy">${esc(section.body)}</div>`}</details>
      ${r.replacement?`<h3>Proposed replacement · pending</h3><p class="copy">${esc(r.replacement)}</p>`:""}</article>`;
  }).join("") || "No reviews submitted yet.";
}

async function load() {
  data = await (await fetch("/api/studio")).json();
  selected = data.items.find(i=>i.key===selected?.key);
  $("source").textContent = data.demo?"Synthetic scenarios / AIKU":"Local knowledge / Markdown";
  const domain = $("domain").value;
  $("domain").innerHTML = options(["All domains",...new Set(data.items.map(i=>i.domain))]);
  if (domain) $("domain").value = domain;
  render();
}
$("queue").onclick = () => { historyMode=false; render(); };
$("historyTab").onclick = () => { historyMode=true; render(); };
for (const id of ["search","domain","filter"]) $(id).oninput = render;
$("name").onchange = () => {
  if (localStorage.getItem("reviewer")) drafts.clear();
  localStorage.setItem("reviewer",nameOfReviewer());
  render();
};
load().catch(() => $("status").textContent = "Cannot load Studio. Check the server and source files.");
