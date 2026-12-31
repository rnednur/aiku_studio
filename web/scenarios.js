"use strict";
const decisions = {insufficient_evidence:"Insufficient evidence",refuted:"Refuted",qualified_read_only:"Qualified for read-only investigation"};
const decisionOptions = Object.entries(decisions).map(([value,label])=>`<option value="${value}">${label}</option>`).join("");

function scenarioError(error) {
  $("status").className="error";
  $("status").textContent=error.message;
  $("status").scrollIntoView({block:"nearest"});
}

async function scenarioRequest(op, fields={}) {
  $("status").textContent="";
  const response=await fetch("/api/scenarios",{method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify({op,reviewer:nameOfReviewer(),...fields})});
  const data=await response.json();
  if (!response.ok) throw Error(data.error||"Scenario request failed.");
  return data;
}

function saveDataset(name,value) {
  const a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:"application/json"}));
  a.download=name+".json";
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}

async function scenarioLibrary() {
  const panel=$("scenarioStudio");
  try {
    const {cases}=await scenarioRequest("library");
    const ready=[...units.values()].some(u=>u.sections.some(s=>s.required&&s.condition));
    panel.innerHTML=`<article><div class="row"><h2>Authored cases · ${cases.length}</h2>
      ${ready?'<button id="newScenario">Create scenario</button>':""}</div>
      <p>Build a synthetic investigation across packs, reveal observations one at a time and compare the reasoning at each step.</p>
      ${ready?"":'<p>Reimport structured evidence with <code>python knowledge.py private/aiku</code> and restart Studio to create new cases.</p>'}
      ${cases.length?`<details><summary>Export evaluation suite</summary>
        <p>Save both files from the same library version. Keep the answer key separate from model inputs.</p>
        <button data-suite="tasks">Download tasks.json</button>
        <button data-suite="rubric">Download rubric.json</button></details>`:""}</article>
      ${cases.map(c=>`<article><small>STUDIO-${c.id} · ${c.packs} packs · ${c.count} steps</small>
        <h2>${esc(c.title)}</h2><p>By ${esc(c.author)}</p>
        <div class="row"><button data-start="${c.id}">Start fresh attempt</button>
        <button class="link" data-regress="${c.id}">Check for regressions</button></div>
        <div id="regression${c.id}"></div>
        ${c.attempts.map(a=>`<div class="row attempt"><span>${esc(a.reviewer)} · ${esc(a.started)} UTC · ${a.count}/${c.count}</span>
          <button class="link" data-case-id="${c.id}" data-attempt="${a.id}">${a.count===c.count?"Replay":"Resume"}</button></div>`).join("")}</article>`).join("")}`;
    if (ready) $("newScenario").onclick=authorScenario;
    panel.querySelectorAll("[data-suite]").forEach(b=>b.onclick=async()=>{
      try { saveDataset(b.dataset.suite,(await scenarioRequest("export"))[b.dataset.suite]); }
      catch(error) { scenarioError(error); }
    });
    panel.querySelectorAll("[data-start]").forEach(b=>b.onclick=()=>openAttempt("start",{id:+b.dataset.start},b));
    panel.querySelectorAll("[data-attempt]").forEach(b=>b.onclick=()=>openAttempt("open",
      {id:+b.dataset.caseId,attempt:+b.dataset.attempt},b));
    panel.querySelectorAll("[data-regress]").forEach(b=>b.onclick=async()=>{
      const id=+b.dataset.regress;
      try {
        const result=await scenarioRequest("regress",{id});
        $("regression"+id).innerHTML=`<div class="box"><b>${result.differences.length?"Evidence results changed":result.changed.length?"Version changed · same results":"Baseline matched"}</b>
${result.stages} stages checked · ${result.differences.length} changed stage/unit pairs
${result.changed.length?"Changed versions · "+esc(result.changed.join(", ")):""}
${result.differences.map(d=>`<details><summary>Step ${d.stage} · ${esc(d.before.key)}</summary>Saved${checks(d.before)}Current${checks(d.after)}</details>`).join("")}</div>`;
      } catch(error) { scenarioError(error); }
    });
  } catch(error) { scenarioError(error); }
}

function authorScenario() {
  const panel=$("scenarioStudio");
  const refs=new Map(), observations=new Map();
  panel.innerHTML=`<article><button class="link" id="library">← Case library</button>
    <h2>Build a synthetic case</h2><p class="muted">Use invented or approved de-identified observations. Avoid real identifiers and vendor secrets.</p>
    <form id="buildCase">
    <label>Title<input id="caseTitle" required maxlength="120"></label>
    <label>Opening prompt<textarea id="casePrompt" required maxlength="3000" placeholder="What has the subscriber experienced? What must the reviewer decide?"></textarea></label>
    <h3>1 · Select up to five hypotheses across packs</h3>
    <label>Pack<select id="casePack">${options([...new Set([...units.values()].map(u=>u.domain))].sort())}</select></label>
    <label>Hypothesis<select id="caseUnit"></select></label>
    <button id="addUnit" type="button">Add hypothesis</button><div id="chosenUnits"></div>
    <h3>2 · Order the evidence</h3>
    <p>Append two to twelve distinct flags in disclosure order. The reviewer sees your observation text and its age. Describe the flag accurately without revealing the answer.</p>
    <label>Symptom or observation<select id="caseMetric"></select></label>
    <button id="addMetric" type="button">Append observation</button><div id="chosenMetrics"></div>
    <h3>3 · Define the answer key</h3>
    <label>Expected final disposition<select id="expected">${decisionOptions}</select></label>
    <label>Decision rationale<textarea id="caseRationale" required maxlength="3000"></textarea></label>
    <button id="freezeCase">Save scenario and baseline</button></form></article>`;
  $("library").onclick=scenarioLibrary;
  $("casePack").onchange=()=>{
    $("caseUnit").innerHTML=[...units.values()].filter(u=>u.domain===$("casePack").value)
      .map(u=>`<option value="${esc(u.key)}">${esc(u.key)} · ${esc(u.title)}</option>`).join("");
  };
  $("casePack").onchange();
  function update() {
    const available=new Map();
    for (const u of refs.values()) for (const s of u.sections) {
      if (s.required&&s.condition?.unit==="flag") available.set(s.metric,s.name);
    }
    $("chosenUnits").innerHTML=[...refs].map(([id,u])=>`<div class="row attempt">${esc(u.title)}
      <button class="link" type="button" data-remove-unit="${esc(id)}">Remove</button></div>`).join("");
    $("chosenUnits").querySelectorAll("button").forEach(b=>b.onclick=()=>{
      refs.delete(b.dataset.removeUnit);
      update();
    });
    for (const id of observations.keys()) if (!available.has(id)) observations.delete(id);
    $("caseMetric").innerHTML=[...available].filter(([id])=>!observations.has(id)).map(([id,label])=>
      `<option value="${esc(id)}">${esc(label)} · ${esc(id)}</option>`).join("");
    $("addMetric").disabled=!$("caseMetric").value||observations.size>=12;
    $("addUnit").disabled=refs.size>=5;
    $("chosenMetrics").innerHTML=[...observations.values()].map((o,i)=>`<fieldset>
      <legend>${i+1} · ${esc(o.metric)}</legend>
      <div class="dashControls"><label>Flag<select name="value"><option value="1">1 · Present</option><option value="0">0 · Absent</option></select></label>
      <label>Age in seconds<input name="age" required type="number" min="0" max="31536000"></label></div>
      <label>Observation shown to reviewer<input required maxlength="500" name="text"></label>
      <button class="link" type="button">Remove observation</button></fieldset>`).join("");
    $("chosenMetrics").querySelectorAll("fieldset").forEach((box,i)=>{
      const o=[...observations.values()][i];
      for (const input of box.querySelectorAll("[name]")) {
        input.value=o[input.name];
        input.oninput=()=>o[input.name]=input.name==="text"?input.value:Number(input.value);
      }
      box.querySelector("button").onclick=()=>{observations.delete(o.metric); update();};
    });
  }
  $("addUnit").onclick=()=>{const id=$("caseUnit").value;refs.set(id,units.get(id));update();};
  $("addMetric").onclick=()=>{
    const metric=$("caseMetric").value;
    observations.set(metric,{metric,value:1,age:0,text:""});
    update();
  };
  update();
  $("buildCase").onsubmit=async e=>{
    e.preventDefault();
    const button=$("freezeCase");
    button.disabled=true;
    try {
      await scenarioRequest("create",{title:$("caseTitle").value,prompt:$("casePrompt").value,
        refs:[...refs.values()].map(({key,version})=>({key,version})),observations:[...observations.values()],
        expected:$("expected").value,rationale:$("caseRationale").value});
      await scenarioLibrary();
      window.scrollTo(0,0);
    } catch(error) { scenarioError(error); } finally { button.disabled=false; }
  };
}

function checks(unit) {
  return unit.checks.map(c=>`<div class="predicate ${esc(c.state)}"><b>${esc(c.state)}</b> ${esc(c.metric)}
    ${c.reason?" · "+esc(c.reason):""}</div>`).join("");
}

async function openAttempt(op,fields,button) {
  button.disabled=true;
  try {
    const run=await scenarioRequest(op,fields);
    const done=run.steps.length===run.count;
    const panel=$("scenarioStudio");
    panel.innerHTML=`<article><button class="link" id="library">← Case library</button>
      <h2>${esc(run.title)}</h2><small>${esc(run.reviewer)} · ${run.steps.length} of ${run.count} decisions saved</small>
      <p class="prompt">${esc(run.prompt)}</p>
      ${done?`<h3>Decision comparison</h3>
        <p>Reviewer · ${decisions[run.steps.at(-1).disposition]}<br>Author · ${decisions[run.expected]}</p>
        <p>${esc(run.rationale)}</p><p class="muted">AIKU evaluates the supplied flags against required conditions. These results do not establish a root cause or authorize interventions.</p>
        <button id="downloadRun">Save replay JSON</button>`:""}
      ${run.observations.map((o,i)=>`<div class="stepCard"><small>Step ${i+1} · ${o.age}s old</small>
        <h3>${esc(o.text)}</h3>
        ${run.steps[i]?`<b>${decisions[run.steps[i].disposition]}</b><p class="copy">${esc(run.steps[i].reasoning)}</p>`:""}
        ${done?`<details open><summary>AIKU evidence · ${esc(o.metric)} = ${o.value}</summary>
          ${run.baseline[i].map((u,n)=>`<h3>${esc(run.units[n].title)}</h3>${checks(u)}`).join("")}</details>`:""}</div>`).join("")}
      ${done?"":`<form id="stepForm"><label>Current disposition<select id="stageDecision" required><option value="">Choose a disposition</option>${decisionOptions}</select></label>
        <label>What changed your assessment? What would you check next?<textarea required maxlength="3000" id="reasoning"></textarea></label>
        <button>${run.steps.length+1===run.count?"Finish and compare":"Save and reveal next"}</button></form>`}</article>`;
    $("library").onclick=scenarioLibrary;
    if (done) $("downloadRun").onclick=()=>saveDataset("studio-replay-"+run.attempt,run);
    else $("stepForm").onsubmit=e=>{
      e.preventDefault();
      openAttempt("step",{id:run.id,attempt:run.attempt,stage:run.steps.length,
        disposition:$("stageDecision").value,reasoning:$("reasoning").value},e.submitter);
    };
    if (done||op!=="step") window.scrollTo(0,0);
    else panel.querySelector(".stepCard:last-of-type").scrollIntoView({block:"start"});
  } catch(error) { scenarioError(error); } finally { button.disabled=false; }
}
