"use strict";
const $ = id => document.getElementById(id);
const esc = value => String(value).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const options = values => values.map(v => `<option>${esc(v)}</option>`).join("");
const nameOfReviewer = () => $("name").value.trim();
$("name").value = localStorage.getItem("reviewer") || "";
let data, selected, mode = "queue";
let units = new Map();
const drafts = new Map();

function reviewed(item) {
  return new Set(data.reviews.filter(r => r.recipe === item.key &&
    r.version === item.version && r.reviewer === nameOfReviewer()).map(r => r.section));
}

function progress(item) {
  return reviewed(item).size === item.sections.length ? "Complete" : "Pending";
}

function collection() {
  return data.items.filter(i => (i.generated ? "practiceTab" : i.revision ? "unitsTab" : "queue") === mode);
}

function domains() {
  const previous = $("domain").value;
  $("domain").innerHTML = options(["All domains", ...new Set(collection().map(i=>i.domain))]);
  $("domain").value = previous;
  if (!$("domain").value) $("domain").selectedIndex = 0;
}

function navigate(next, target, pack) {
  mode = next;
  $("mine").checked = $("conflict").checked = false;
  $("search").value = "";
  $("filter").selectedIndex = 0;
  $("status").textContent = "";
  domains();
  $("domain").value = pack || "All domains";
  if (target) selected = units.get(target);
  render();
  $("list").scrollTop = 0;
  if (target) $("list").querySelector(".active")?.scrollIntoView({block:"nearest"});
  window.scrollTo(0,0);
}

function unitLink(id, revision) {
  const unit = units.get(id);
  const label = esc(id + (revision ? " @ " + revision : ""));
  return unit && (!revision || unit.revision === revision)
    ? `<button class="link" data-unit="${esc(id)}">${label} ↗</button>` : label;
}

function coverageView() {
  const packs = new Map();
  for (const item of units.values()) {
    const p = packs.get(item.domain) || {units:0, required:0, linked:0, reviewed:0, total:0};
    const evidence = item.sections.filter(s=>s.required);
    p.units++;
    p.required += evidence.length;
    p.linked += evidence.filter(s=>s.bound).length;
    p.reviewed += reviewed(item).size;
    p.total += item.sections.length;
    packs.set(item.domain,p);
  }
  const sum = key => Array.from(packs.values()).reduce((n,p)=>n+p[key],0);
  $("coverage").innerHTML = `<article>
    <small>Imported snapshot</small>
    <h2>${units.size} hypotheses across ${packs.size} packs</h2>
    <p>${sum("linked")} of ${sum("required")} required evidence items have a synthetic route.
    Your submitted reviews cover ${sum("reviewed")} of ${sum("total")} sections.</p>
    <p class="muted">All verdicts count toward review progress. Route availability and SME feedback do not establish production readiness.</p>
    <div class="scroll"><table><thead><tr><th>Pack</th><th>Units</th><th>Linked evidence</th><th>Your sections</th></tr></thead>
    <tbody>${Array.from(packs, ([name,p])=>`<tr>
      <td><button class="link" data-pack="${esc(name)}">${esc(name)} →</button></td>
      <td>${p.units}</td><td>${p.linked} / ${p.required}</td>
      <td><progress value="${p.reviewed}" max="${p.total}"></progress> ${p.reviewed} / ${p.total}</td>
    </tr>`).join("")}</tbody></table></div></article>`;
}

function render() {
  const titles = {labTab:"Agent Evaluation Lab", scenarioTab:"Scenario Studio", exploreTab:"Knowledge explorer", dashboardTab:"Knowledge readiness", practiceTab:"Generated practice cases", queue:"Review queue", unitsTab:"Knowledge units", coverageTab:"Coverage", historyTab:"History & approvals"};
  $("title").textContent = titles[mode];
  $("dashboard").hidden = mode !== "dashboardTab";
  $("explorer").hidden = mode !== "exploreTab";
  $("scenarioStudio").hidden = mode !== "scenarioTab";
  $("lab").hidden = mode !== "labTab";
  $("workspace").hidden = mode === "labTab" || mode === "scenarioTab" || mode === "exploreTab" || mode === "dashboardTab" || mode === "historyTab" || mode === "coverageTab";
  $("records").hidden = mode !== "historyTab";
  $("coverage").hidden = mode !== "coverageTab";
  for (const id of Object.keys(titles)) $(id).classList.toggle("active", id===mode);
  if (mode === "labTab") return labHome();
  if (mode === "scenarioTab") return scenarioLibrary();
  if (mode === "exploreTab") return showExplorer();
  if (mode === "dashboardTab") return showDashboard();
  if (mode === "historyTab") return historyView();
  if (mode === "coverageTab") return coverageView();
  const pool = collection();
  $("search").placeholder = mode === "unitsTab" ? "Search unit, metric or recipe" : "Search title, ID or prompt";
  const query = $("search").value.toLowerCase();
  const items = pool.filter(i =>
    (!$("conflict").checked || data.triage[i.key].conflicts.length) &&
    (!$("mine").checked || allocation(i)?.assignee.toLowerCase()===nameOfReviewer().toLowerCase()) &&
    (!$("domain").selectedIndex || i.domain === $("domain").value) &&
    (!$("filter").selectedIndex || progress(i) === $("filter").value) &&
    [i.title,i.key,i.prompt,i.search].join(" ").toLowerCase().includes(query));
  if ($("priority").checked) items.sort((a,b)=>data.triage[b.key].score-data.triage[a.key].score);
  if (!items.includes(selected)) selected = items[0];
  $("count").textContent = items.length + " shown · " +
    pool.filter(i => progress(i) === "Complete").length + "/" + pool.length + " complete";
  const list = $("list");
  list.replaceChildren();
  for (const item of items) {
    const button = document.createElement("button");
    button.classList.toggle("active", selected === item);
    button.innerHTML = `<small>Priority ${data.triage[item.key].score} · ${progress(item)==="Complete"?"✓ ":""}${esc(item.key)} · ${esc(item.domain)}</small>${esc(item.title)}${allocation(item)?`<small>→ ${esc(allocation(item).assignee)}</small>`:""}`;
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
    <div class="muted">${r.reference_units.map(u=>unitLink(u.unit_id,u.revision)).join(" · ")}</div></div>`;
}

function detail() {
  const item = selected, panel = $("detail");
  if (!item) { $("tools").hidden=true; panel.textContent = "No matching items."; return; }
  const key = JSON.stringify([item.key, item.version]);
  if (!drafts.has(key)) drafts.set(key, {assessment:"", revealed:false, section:0, verdict:"", rationale:"", replacement:""});
  const d = drafts.get(key);
  toolsPanel(item, !item.prompt || d.revealed || progress(item)==="Complete");
  panel.innerHTML = `<div class="row"><small>${esc(item.key)} / ${esc(item.domain)}</small>
    <span class="badge">${progress(item)}</span></div>
    <h2>${esc(item.title)}</h2>
    <div class="muted">${item.generated?"Generated practice":item.revision?"Draft v"+esc(item.revision)+" · Pack v"+esc(item.packVersion):item.suite?"AIKU evaluation v"+esc(item.suite):"Markdown recipe"} · ${esc(item.version.slice(0,10))} · Read only</div>`;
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
    const done = reviewed(item);
    if (item.revision) {
      panel.innerHTML += `<button class="link" data-explore="${esc(item.key)}">Explore dependencies →</button><p class="box">${esc(item.sections[0].body.split("\n")[0])}</p>
        <div class="muted">Competing hypotheses · ${item.alternatives.map(id=>unitLink(id)).join(" · ") || "None listed"}</div>`;
    }
    panel.innerHTML += `<h3>Review section · ${done.size}/${item.sections.length} reviewed</h3><select id="section" aria-label="Section">${options(item.sections.map((s,i)=>(done.has(i)?"✓ ":"")+s.name+(s.metric?" · "+s.metric:"")))}</select>
      <div class="box copy">${esc(item.sections[d.section].body)}</div>`;
  }
  panel.innerHTML += `<form id="review">
    <label>Verdict<select id="verdict" required><option value="">Choose a verdict</option>${options(data.verdicts)}</select></label>
    <label id="proposal" hidden>Proposed replacement for ${esc(item.sections[d.section].name)}
    <textarea id="replacement"></textarea></label>
    <label>Rationale and evidence<textarea id="rationale" required placeholder="Explain your verdict and any missing evidence."></textarea></label>
    <button type="button" id="draftChange" class="link">Draft a revision from feedback</button>
    ${data.triage[item.key].traces.length?`<label>Attach trace<select id="traceLink"><option value="">No trace</option>
      ${options(data.triage[item.key].traces.map(t=>t.trace_id))}</select></label>`:""}
    <p role="alert" class="error" id="error"></p>
    <div class="row"><span class="muted">Saves locally. No changes to AIKU.</span><button>Submit review</button></div></form>`;
  if ($("section")) {
    $("section").selectedIndex = d.section;
    $("section").onchange = e => {
      d.saved ??= {};
      d.saved[d.section] = {verdict:d.verdict, replacement:d.replacement, rationale:d.rationale};
      d.section = e.target.selectedIndex;
      Object.assign(d, d.saved[d.section] || {verdict:"", replacement:"", rationale:""});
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
  if (reviewed(item).has(d.section)) {
    $("review").innerHTML = "<p>Already reviewed at this version. See History for your verdict.</p>";
    return;
  }
  $("draftChange").onclick = () => {
    if (!d.rationale.trim()) {
      $("error").textContent="First describe the correction in your rationale.";
      return;
    }
    $("error").textContent="";
    $("verdict").value="Revise";
    $("verdict").onchange();
    if (!d.replacement) {
      d.replacement = item.sections[d.section].body+"\n\nReview note\n"+d.rationale.trim();
      $("replacement").value=d.replacement;
    }
    $("replacement").focus();
  };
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
        body: JSON.stringify({trace_id:$("traceLink")?.value||null,assessment:d.assessment, section:d.section, verdict:d.verdict, rationale:d.rationale, reviewer, key:item.key, version:item.version,
          replacement:d.verdict==="Revise"?d.replacement:""})});
      if (!response.ok) throw Error((await response.json()).error || "Unable to save.");
      if (item.prompt) drafts.delete(key);
      else {
        d.rationale = d.replacement = d.verdict = "";
        const remaining = item.sections.findIndex((_,i)=>i!==d.section && !reviewed(item).has(i));
        if (remaining >= 0) {
          d.section = remaining;
          Object.assign(d, d.saved?.[remaining] || {});
        }
      }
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
      ${r.trace?traceSummary(r.trace):""}${decisionPanel(r)}</article>`;
  }).join("") || "No reviews submitted yet.";
}

async function load() {
  data = await (await fetch("/api/studio")).json();
  selected = data.items.find(i=>i.key===selected?.key);
  units = new Map(data.items.filter(i=>i.revision).map(i=>[i.key,i]));
  for (const i of units.values()) i.search = i.sections.map(s=>[s.metric,s.recipe].join(" ")).join(" ");
  graph = knowledgeGraph(data.items);
  $("labTab").hidden = $("scenarioTab").hidden = $("exploreTab").hidden = $("dashboardTab").hidden = $("practiceTab").hidden = $("unitsTab").hidden = $("coverageTab").hidden = !units.size;
  $("source").textContent = units.size ? "AIKU / Synthetic research packs" :
    data.demo?"Synthetic scenarios / AIKU":"Local knowledge / Markdown";
  domains();
  render();
}
for (const id of ["labTab","scenarioTab","exploreTab","dashboardTab","queue","practiceTab","unitsTab","coverageTab","historyTab"]) $(id).onclick = () => navigate(id);
document.addEventListener("click", e => {
  const {unit, pack} = e.target.dataset || {};
  if (e.target.dataset?.export) proposalExport(data.reviews.find(r=>r.id===Number(e.target.dataset.export)));
  if (unit || pack) navigate("unitsTab", unit, pack);
});
for (const id of ["search","domain","filter","mine","priority","conflict"]) $(id).oninput = render;
$("name").onchange = () => {
  if (localStorage.getItem("reviewer")) { drafts.clear(); conversations.clear(); }
  localStorage.setItem("reviewer",nameOfReviewer());
  if(mode!=="scenarioTab" && mode!=="labTab") render();
};
const conversations = new Map();
const allocation = item => data.assignments.find(a=>a.recipe===item.key && a.version===item.version);

async function action(path, fields, output) {
  output.textContent = "";
  try {
    const response = await fetch("/api/"+path, {method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({...fields, reviewer:nameOfReviewer()})});
    const result = await response.json();
    if (!response.ok) throw Error(result.error || "Request failed.");
    if (path !== "chat") {
      await load();
      $("status").className="ok";
      $("status").textContent = ({assign:"Assignment updated.",profile:"Expertise updated.",trace:"Trace imported.",decision:"Decision recorded locally."})[path];
    }
    return result;
  } catch (err) { output.textContent = err.message; }
}

function reviewSignals(item) {
  const t = data.triage[item.key];
  const names = Object.hasOwn(data.profiles,item.domain) ? data.profiles[item.domain] : [];
  const member = names.some(n=>n.toLowerCase()===nameOfReviewer().toLowerCase());
  const reasons = Object.entries(t.reasons).map(([r,w])=>esc(r)+" +"+w).join(" · ");
  const trace = {trace_id:"example-001",bundle_id:"example",bundle_version:"1.0",
    key:item.key,version:item.version,outcome:"ok",tools:[]};
  const flags = t.conflicts.map(c=>`<p>${esc(c.metric)} (${esc(c.unit)}) requires ${c.value} here and ${c.other} in
    ${c.peers.map(id=>unitLink(id)).join(", ")}. Check scope and timing before treating this as an error.</p>`).join("");
  return `<details id="signals"><summary>Priority ${t.score} · ${esc(Object.keys(t.reasons)[0] || "Reviewed")}</summary>
    <p>${reasons || "No current priority signals."}</p>${flags}
    <p>Experts for ${esc(item.domain)} · ${names.map(esc).join(", ") || "None registered"}</p>
    <button id="expert" data-remove="${member}">${member?"Remove from my expertise":"Add to my expertise"}</button>
    <span id="expertError" class="error" role="alert"></span></details>
    <details id="traces"><summary>Execution traces · ${t.traces.length}</summary>
      ${t.traces.map(traceSummary).join("")}
      <p class="muted">Studio trace adapter v1. Replace the example identifiers and outcome with an approved summary. Use only tool names, never raw queries or subscriber data.</p>
      <label>Trace JSON<textarea id="traceInput" rows="8">${esc(JSON.stringify(trace,null,2))}</textarea></label>
      <button id="importTrace">Import summary</button>
      <p id="traceError" class="error" role="alert"></p></details>`;
}

function traceSummary(t) {
  return `<div class="box">${esc(t.trace_id)} · ${esc(t.outcome)}<br>${esc(t.bundle_id)} @ ${esc(t.bundle_version)}<br>Tools · ${t.tools.map(esc).join(" → ")||"None"}</div>`;
}

function proposalExport(r) {
  const item = r.snapshot;
  const proposal = {schema:"studio.proposal.v1",review:r.id,key:r.recipe,version:r.version,
    section:item.sections[r.section].name,original:item.sections[r.section].body,
    replacement:r.replacement,diff:r.diff,reviewer:r.reviewer,rationale:r.rationale,
    trace:r.trace,decision:r.outcome||"Pending",decidedBy:r.actor,reason:r.reason,decided:r.decided};
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(proposal,null,2)],{type:"application/json"}));
  link.download = "studio-proposal-"+r.id+".json";
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}

function toolsPanel(item, allowChat) {
  const a = allocation(item);
  const t = data.triage[item.key];
  const panel = $("tools");
  panel.hidden = false;
  panel.innerHTML = `<details><summary>${a?"Assigned to "+esc(a.assignee):"Assign reviewer"}</summary>
    ${t.suggested?`<p>Suggested expert · ${esc(t.suggested)} · ${t.load} open assignments</p>
      <button id="suggested">Assign to ${esc(t.suggested)}</button>`:""}
    <form id="assign"><label>SME name<input id="assignee" maxlength="80" required value="${esc(a?.assignee||"")}"></label>
    <button>Save assignment</button> ${a?'<button type="button" id="clearAssignment">Unassign</button>':""}
    <span class="error" role="alert" id="assignmentError"></span></form></details>`;
  panel.innerHTML += reviewSignals(item);
  if (allowChat) {
    panel.innerHTML += `<details id="chat"><summary>Ask AIKU · ${esc(data.model||"Local search")}</summary>
      <p class="muted">${data.model?"Local model response. Verify against the listed sections.":"Search excerpts from this item and its referenced units. Try “evidence” or “hypothesis”."}</p>
      <div id="transcript" role="log"></div>
      <form id="ask"><input required maxlength="1200" aria-label="Question" placeholder="What evidence is required?">
      <button>Ask</button></form><span role="alert" id="chatError" class="error"></span></details>`;
    const thread = conversations.get(item.version) || [];
    conversations.set(item.version,thread);
    const log = $("transcript");
    function draw() {
      log.innerHTML = thread.map(turn=>`<b>${esc(turn.question)}</b><p class="copy">${esc(turn.answer)}</p>
        <p class="muted">${esc(turn.sources.join(" · "))}</p>`).join("");
      log.scrollTop = log.scrollHeight;
    }
    draw();
    $("ask").onsubmit = async e => {
      e.preventDefault();
      const input = e.target.querySelector("input"), button = e.target.querySelector("button");
      const question = input.value;
      button.disabled=true;
      button.textContent="Searching…";
      const result = await action("chat", {key:item.key,version:item.version,question,
        history:thread.slice(-3).flatMap(t=>[t.question,t.answer])}, $("chatError"));
      if(result) {
        thread.push({question,...result});
        draw();
        input.value="";
      }
      button.disabled=false;
      button.textContent="Ask";
    };
  }
  const assign = assignee => action("assign",{key:item.key,version:item.version,assignee}, $("assignmentError"));
  if ($("suggested")) $("suggested").onclick = ()=>assign(t.suggested);
  $("expert").onclick = e=>action("profile",{domain:item.domain, remove:e.target.dataset.remove==="true"},$("expertError"));
  $("importTrace").onclick = ()=>{
    try {
      const trace = JSON.parse($("traceInput").value);
      action("trace",{trace},$("traceError"));
    } catch { $("traceError").textContent="Check the JSON syntax."; }
  };
  $("assign").onsubmit = e=>{e.preventDefault();assign($("assignee").value);};
  if ($("clearAssignment")) $("clearAssignment").onclick = ()=>assign("");
}

function decisionPanel(r) {
  if (!r.replacement) return "";
  const heading = `<h3>Proposed replacement · ${esc(r.outcome||"Pending")}</h3><p class="copy">${esc(r.replacement)}</p>
    ${impactPreview(r)}
    <details><summary>Compare changes</summary><pre class="copy">${esc(r.diff)}</pre></details>
    <button class="link" data-export="${r.id}">Export proposal JSON</button>`;
  if (r.outcome) return heading + `<div class="box">${esc(r.actor)} · ${esc(r.decided)} UTC<br>${esc(r.reason)}</div>`;
  if (!data.items.some(i=>i.key===r.recipe && i.version===r.version)) return heading+"Outdated version";
  if (r.reviewer.toLowerCase()===nameOfReviewer().toLowerCase()) return heading+"Awaiting another reviewer.";
  return heading + `<form data-review="${r.id}"><label>Decision rationale<textarea required maxlength="4000"></textarea></label>
    <button value="Approved">Approve</button> <button class="reject" value="Rejected">Reject</button>
    <p class="muted">Final decision for this proposal. AIKU stays unchanged.</p><span class="error" role="alert"></span></form>`;
}
$("records").onsubmit = e=>{
  e.preventDefault();
  action("decision", {id:Number(e.target.dataset.review), outcome:e.submitter.value,
    reason:e.target.querySelector("textarea").value}, e.target.querySelector(".error"));
};

load().catch(() => $("status").textContent = "Cannot load Studio. Check the server and source files.");
