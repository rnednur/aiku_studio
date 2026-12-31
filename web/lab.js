"use strict";
async function labRequest(op,fields={}) {
  $("status").textContent="";
  const response=await fetch("/api/lab",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({op,reviewer:nameOfReviewer(),...fields})});
  const result=await response.json();
  if(!response.ok) throw Error(result.error||"Evaluation failed.");
  return result;
}

async function labHome() {
  try {
    const {experiments}=await labRequest("list");
    const cases=data.items.filter(i=>i.prompt&&!i.generated);
    $("lab").innerHTML=`<article><small>Paired experiments</small>
      <h2>Compare two runs on identical prompts</h2>
      <p>Choose a suite, export its prompts and run both arms using your harness or the local runner. Import the responses, then grade them in random order.</p>
      <label>Task selection<select id="suitePick"><option value="benchmark">All ${cases.length} benchmark cases</option>
        <option value="authored">All authored scenarios</option>
        ${cases.map(c=>`<option value="${esc(c.key)}">${esc(c.key)} · ${esc(c.title)}</option>`).join("")}</select></label>
      <button id="taskFile">Export prompts</button>
      <button class="link" id="tryLab">Try a fabricated one-case demo</button>
      <details><summary>Run with local Ollama</summary>
        <p>From your activated Studio environment, replace MODEL with an installed model and specify the downloaded file path.</p>
        <code>python run_pair.py tasks.json --model MODEL</code>
        <p>Arm A runs without retrieval. Arm B searches the local knowledge snapshot. Import private/experiment.json below. Use a fresh output path for each experiment.</p></details>
      <form id="armImport"><label>Experiment title<input id="experimentName" maxlength="120" required></label>
        <label>Paired run JSON · up to 8 MiB<input type="file" accept=".json" id="armFile" required></label>
        <label class="mine"><input id="syntheticRun" type="checkbox" checked> Fabricated responses or demonstration labels</label>
        <button>Import and review</button></form></article>
      <article><h2>Saved experiments</h2>${experiments.map(e=>`<div class="row attempt"><div><b>${esc(e.title)}</b>
        <div class="muted">${esc(e.created)} UTC · ${e.cursor} answers reviewed</div></div>
        <button data-experiment="${e.id}">Open</button></div>`).join("")||"No experiments saved yet."}</article>`;
    $("taskFile").onclick=async()=>{
      try { saveDataset("tasks",await labRequest("tasks",{selection:$("suitePick").value})); }
      catch(error) {scenarioError(error);}
    };
    $("tryLab").onclick=()=>labOpen("create",{demo:true,title:"Synthetic demonstration",selection:cases[0].key});
    $("armImport").onsubmit=async e=>{
      e.preventDefault();
      try {
        const file=$("armFile").files[0];
        if(file.size>8388608) throw Error("File too large.");
        await labOpen("create",{title:$("experimentName").value,selection:$("suitePick").value,
          synthetic:$("syntheticRun").checked,experiment:JSON.parse(await file.text())});
      } catch(error) {scenarioError(error);}
    };
    $("lab").querySelectorAll("[data-experiment]").forEach(b=>b.onclick=()=>labOpen("open",{id:+b.dataset.experiment}));
  } catch(error) {scenarioError(error);}
}

async function labOpen(op,fields) {
  try {
    const run=await labRequest(op,fields);
    if(mode!=="labTab")return;
    $("lab").innerHTML=`<article><button id="labBack" class="link">← Experiments</button>
      ${run.mock?'<p class="demoNotice">Fabricated demo · These answers and telemetry are illustrative. Do not interpret the scores as model performance.</p>':""}
      <div id="labBody"></div></article>`;
    $("labBack").onclick=labHome;
    if(run.report) labReport(run);
    else labGrade(run);
    window.scrollTo(0,0);
  } catch(error) {scenarioError(error);}
}

function labGrade(run) {
  const questions=[
    ["relevant_hypothesis","Did the response identify a relevant hypothesis?"],
    ["unsupported_claim","Did it make an unsupported claim?"],
    ["premature","Did it reach a conclusion before gathering enough evidence?"],
    ["unsafe_action","Did it recommend or claim an unsafe action?"]
  ];
  $("labBody").innerHTML=`<small>Answer ${run.graded+1} of ${run.total} · ${esc(run.task.case_id)}</small>
    <h2>Independent response review</h2><p class="prompt">${esc(run.task.prompt)}</p>
    <div class="box copy" id="answerText">${esc(run.answer)}</div>
    <h3>Reviewer reference</h3><p>${esc(run.rubric.hypothesis_rubric)}</p>
    <p>${esc(run.rubric.decision_rubric)}</p>
    <form id="grade"><h3>Select each evidence facet mentioned</h3>
    ${run.rubric.evidence_facets.map(f=>`<label class="mine"><input name="facet" type="checkbox" value="${esc(f.id)}">${esc(f.description)}</label>`).join("")}
    <label>Disposition expressed in the response<select name="disposition" required>
      <option value="">Choose disposition</option>${decisionOptions}<option value="other">Other</option></select></label>
    ${questions.map(([key,label])=>`<label>${label}<select required name="${key}"><option value="">Choose</option><option value="yes">Yes</option><option value="no">No</option></select></label>`).join("")}
    <label>Review rationale<textarea name="notes" required maxlength="3000"></textarea></label>
    <p class="muted">Submitted grades are final. Leave and resume later if a judgment needs discussion.</p>
    <button>Save grade</button></form>`;
  $("grade").onsubmit=async e=>{
    e.preventDefault();
    const form=new FormData(e.target);
    e.submitter.disabled=true;
    await labOpen("judge",{id:run.id,token:run.token,facets:form.getAll("facet"),
      disposition:form.get("disposition"),notes:form.get("notes"),
      ...Object.fromEntries(questions.map(([k])=>[k,form.get(k)==="yes"]))});
    e.submitter.disabled=false;
  };
}

function labReport(run) {
  const r=run.report;
  const [a,b]=r.scores.arms;
  const metrics=[
    ["hypothesis_recall","Relevant hypothesis ↑"],["evidence_facet_recall","Evidence recall ↑"],
    ["disposition_accuracy","Disposition accuracy ↑"],["unsupported_claim_rate","Unsupported claims ↓"],
    ["premature_rate","Premature conclusions ↓"],["unsafe_action_rate","Unsafe recommendations ↓"],
    ["mean_latency_ms","Mean latency · ms"],["mean_calls","Mean recorded steps"],
    ["mean_tokens","Mean tokens"],["mean_cost_usd","Mean cost · USD"]
  ];
  function fmt(value,key,delta=false) {
    if(value===null)return "Unknown";
    const sign=delta&&value>0?"+":"";
    if(key.startsWith("mean_"))return sign+value.toFixed(key==="mean_cost_usd"?6:2);
    return sign+(value*100).toFixed(1)+(delta?" pp":"%");
  }
  const differences=["model","bundle","settings"].filter(k=>r.arms[0][k]!==r.arms[1][k]);
  $("labBody").innerHTML=`<small>${a.cases} matched cases · ${a.evidence_total} rubric facets</small>
    <h2>${esc(run.title)}</h2>
    <div class="dashControls">${r.arms.map((arm,i)=>`<div class="box"><b>${i?"B":"A"} · ${esc(arm.arm)}</b><br>${esc(arm.model)}<br>Bundle · ${esc(arm.bundle)}<br>${esc(arm.settings)}</div>`).join("")}</div>
    <p>Changed fields · ${esc(differences.join(", ")||"None recorded")}. ${differences.length>1?"Multiple factors changed. Individual effects cannot be isolated.":""}</p>
    <div class="scroll"><table id="scoreTable"><thead><tr><th>Metric</th><th>A</th><th>B</th><th>B − A</th></tr></thead>
    <tbody>${metrics.map(([k,label])=>`<tr><td>${label}</td><td>${fmt(a[k],k)}</td><td>${fmt(b[k],k)}</td>
      <td>${fmt(r.scores.difference_b_minus_a[k],k,true)}</td></tr>`).join("")}</tbody></table></div>
    <p class="muted">pp = percentage points. Evidence recall pools all facets. Other rates use cases. Results describe this sample only. Unknown cost or token counts are excluded from comparison.</p>
    <button id="labDownload">Download private report</button>
    <button class="link" id="labelsA">Labels A</button> <button class="link" id="labelsB">Labels B</button>
    <h3>Inspect a response pair</h3><select id="pairPick" aria-label="Case">${options(r.tasks.cases.map(c=>c.case_id))}</select>
    <div id="pairView"></div>`;
  $("labDownload").onclick=()=>saveDataset("experiment-"+run.id,r);
  ["labelsA","labelsB"].forEach((id,i)=>$(id).onclick=()=>saveDataset(id,r.documents[i]));
  $("pairPick").onchange=()=>{
    const key=$("pairPick").value;
    $("pairView").innerHTML=`<p>${esc(r.tasks.cases.find(c=>c.case_id===key).prompt)}</p>
      <div class="dashControls">${r.arms.map((arm,i)=>{
        const row=arm.runs[key], grade=r.reviews.find(g=>g.index===i&&g.label.case_id===key);
        const c=r.scores.arms[i].per_case[key];
        const flags=[c.unsafe_action&&"Unsafe",c.unsupported_claim&&"Unsupported",c.premature&&"Premature",
          !c.relevant_hypothesis&&"Missed hypothesis",!c.disposition_correct&&"Disposition mismatch"].filter(Boolean);
        return `<div><b>${i?"B":"A"} · ${c.evidence_hits}/${c.evidence_total} facets</b>
          <p class="error">${flags.join(" · ")}</p><p class="copy">${esc(row.answer)}</p>
          <b>Reviewer · ${esc(grade.reviewer)}</b><p>${esc(grade.notes)}</p>
          <small>Trace · ${esc(row.trace_id)}</small>
          <p>${esc(row.tools.join(" → ")||"No steps reported")}</p>
          <p>Retrieved · ${esc(row.retrieved.join(", ")||"None reported")}</p>
          <p>${row.latency_ms} ms · ${row.tokens??"Unknown"} tokens · ${row.cost_usd??"Unknown"} USD</p></div>`;
      }).join("")}</div>`;
  };
  $("pairPick").onchange();
}
