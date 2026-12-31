"use strict";
const maturityLabels = ["Draft", "Sources listed", "SME accepted", "Data validated", "Operationally validated", "Policy qualified"];
const scopeFields = ["vendor","product","release","technology"];
let dashboardScope = null, dashboardPack = "", dashboardFilter = "", dashboardKey = "";
let dashboardRequest = 0, dashboardData;

async function readinessRequest(path, body) {
  const response = await fetch("/api/"+path, {method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify(body)});
  const result = await response.json();
  if (!response.ok) throw Error(result.error || "Unable to read validation history.");
  return result;
}

async function showDashboard() {
  const request = ++dashboardRequest;
  $("dashboard").textContent = "Checking current versions…";
  try {
    const result = await readinessRequest("readiness",{scope:dashboardScope});
    if (request !== dashboardRequest || mode !== "dashboardTab") return;
    dashboardData = result;
    drawDashboard();
  } catch (error) { $("dashboard").textContent = error.message; }
}

function drawDashboard() {
  const {stats,scopes} = dashboardData;
  const all = Array.from(units.values());
  const pool = all.filter(u=>!dashboardPack || u.domain===dashboardPack);
  const sum = key => pool.reduce((sum,u)=>sum+stats[u.key][key],0);
  const count = test => pool.filter(u=>test(stats[u.key])).length;
  const ratio = (n,d) => d ? n.toLocaleString()+" / "+d.toLocaleString() : "No data";
  const compared = sum("compared"), agreed = sum("agreed");
  const filters = {
    "All units":()=>true, "Disagreement":s=>s.disagreements.length,
    "Missing mappings":s=>s.mapped<s.required, "Missing routes":s=>s.linked<s.required,
    "Safety flags":s=>s.unsafe, "Awaiting acceptance":s=>s.level<2
  };
  const levels = maturityLabels.map((label,i)=>"L"+i+" · "+label);
  levels.forEach((label,i)=>filters[label]=s=>s.level===i);
  const visible = pool.filter(u=>filters[dashboardFilter||"All units"](stats[u.key]));
  const focus = visible.find(u=>u.key===dashboardKey)||visible[0];
  dashboardKey = focus?.key || "";
  const tiles = [
    ["SME accepted or higher",ratio(count(s=>s.level>=2),pool.length)],
    ["Synthetic routes",ratio(sum("linked"),sum("required"))],
    ["Mapping references",dashboardScope?ratio(sum("mapped"),sum("required")):"Select scope"],
    ["L5 recorded",ratio(count(s=>s.level===5),pool.length)]
  ];
  $("dashboard").innerHTML = `
    <div class="dashControls">
      <label>Knowledge pack<select id="dashPack"><option value="">All packs</option>${options([...new Set(all.map(u=>u.domain))])}</select></label>
      <label>Vendor / product / release / technology<select id="dashScope"><option value="">No scope selected</option>
        ${scopes.map((s,i)=>`<option value="${i}">${scopeFields.map(k=>esc(s[k])).join(" / ")}</option>`).join("")}</select></label>
    </div>
    <div class="tiles">${tiles.map(([label,value])=>`<div><small>${label}</small><strong>${value}</strong></div>`).join("")}</div>
    <article>
      <h2>Maturity by unit</h2><p class="muted">Current knowledge versions only. L3–L5 rely on local evidence references for one scope. Studio cannot authorize network changes.</p>
      ${maturityLabels.map((label,i)=>{
        const n=count(s=>s.level===i);
        return `<button class="level" data-level="${i}"><span>L${i} · ${label}</span><progress value="${n}" max="${pool.length||1}"></progress><b>${n}</b></button>`;
      }).join("")}
      <h3>SME agreement</h3>
      <p>${compared?`${agreed} of ${compared} sections had unanimous verdicts. ${compared-agreed} had differing verdicts.`:"No sections reviewed by two distinct names yet."}
      ${sum("reviewed")} sections reviewed in total.</p>
      <div class="dashControls"><label>Inspect a gap or level<select id="gapFilter">${options(Object.keys(filters))}</select></label>
      <label>Knowledge unit · ${visible.length} matches<select id="inspectUnit">${visible.map(u=>`<option value="${esc(u.key)}">L${stats[u.key].level} · ${esc(u.key)}</option>`).join("")}</select></label></div>
      <div id="unitReport"></div>
    </article>`;
  $("dashPack").value = dashboardPack;
  $("dashScope").value = dashboardScope ? String(scopes.findIndex(s=>scopeFields.every(k=>s[k]===dashboardScope[k]))) : "";
  $("gapFilter").value = dashboardFilter || "All units";
  $("inspectUnit").value = dashboardKey;
  $("dashPack").onchange = e=>{dashboardPack=e.target.value;drawDashboard();};
  $("dashScope").onchange = e=>{dashboardScope=scopes[e.target.value]||null;showDashboard();};
  $("gapFilter").onchange = e=>{dashboardFilter=e.target.value;drawDashboard();};
  $("inspectUnit").onchange = e=>{dashboardKey=e.target.value;unitReport(units.get(dashboardKey));};
  $("dashboard").querySelectorAll("[data-level]").forEach(button=>button.onclick=()=>{
    dashboardFilter=levels[Number(button.dataset.level)];
    drawDashboard();
    $("gapFilter").focus();
  });
  unitReport(focus);
}

function unitReport(unit) {
  if (!unit) { $("unitReport").textContent="No matching units."; return; }
  const s = dashboardData.stats[unit.key];
  const gates = new Map();
  const paths = [];
  unit.sections.forEach((section,i)=>{
    if (!section.required) return;
    gates.set("mapping/"+i,section.name+" · "+section.metric);
    const peers = Array.from(units.values()).filter(other=>other!==unit && section.recipe &&
      other.sections.some(p=>p.recipe===section.recipe));
    paths.push(`<div class="path"><span>${esc(section.name)}</span><span>${esc(section.metric)}</span>
      <span>${esc(section.recipe||"No synthetic recipe")}</span></div>
      ${peers.length?`<details><summary>${peers.length} other units share this recipe</summary>${peers.map(p=>unitLink(p.key)).join(" · ")}</details>`:""}`);
  });
  gates.set("data","Data validation");
  gates.set("operations","Operational validation");
  gates.set("policy","Automation policy qualification");
  const current = data.reviews.filter(r=>r.recipe===unit.key && r.version===unit.version);
  $("unitReport").innerHTML = `
    <h3>${esc(unit.title)} · L${s.level}</h3>${unitLink(unit.key,unit.revision)}
    <p>${s.accepted} of ${unit.sections.length} sections accepted · ${s.linked} of ${s.required} synthetic routes · ${s.mapped} mapping references</p>
    <div class="box">${s.gaps.map(esc).join(" · ")||"All local references recorded"}</div>
    ${s.disagreements.map(i=>`<h3>Disagreement · ${esc(unit.sections[i].name)}</h3>
      ${current.filter(r=>r.section===i).map(r=>`<p><b>${esc(r.reviewer)} · ${esc(r.verdict)}</b> ${esc(r.rationale)}</p>`).join("")}`).join("")}
    <h3>Evidence dependencies</h3>
    <p class="muted">Required evidence → metric → synthetic recipe</p>${paths.join("")}
    <p>Competing hypotheses · ${unit.alternatives.map(id=>unitLink(id)).join(" · ")||"None listed"}</p>
    <details id="validation"><summary>Validation references · ${s.log.length} ${s.log.length===1?"event":"events"} in selected scope</summary>
      ${[...s.log].reverse().map(v=>`<p>${esc(gates.get(v.gate))} · ${esc(v.reference||"Withdrawn")} · ${esc(v.reviewer)} · ${esc(v.recorded)} UTC</p>`).join("")}
      <form id="validateUnit"><p>Record an external evidence ID for this unit version. Changing a mapping invalidates earlier downstream references.</p>
        <div class="dashControls">${scopeFields.map(k=>`<label>${k}<input required maxlength="80" name="${k}" value="${esc(dashboardScope?.[k]||"")}"></label>`).join("")}</div>
        <label>Validation step<select name="gate">${Array.from(gates,([key,v])=>`<option value="${key}">${esc(v)}</option>`).join("")}</select></label>
        <label>Evidence ID<input name="reference" maxlength="160" placeholder="Opaque identifier only"></label>
        <button value="save">Record reference</button> <button class="reject" value="withdraw">Withdraw reference</button>
        <p class="error" role="alert" id="validationError"></p>
      </form>
    </details>`;
  $("validateUnit").onsubmit = async e=>{
    e.preventDefault();
    const form = new FormData(e.target);
    const scope = Object.fromEntries(scopeFields.map(k=>[k,form.get(k).trim()]));
    const withdraw = e.submitter.value==="withdraw";
    if (withdraw && !confirm("Withdraw this reference for the specified scope?")) return;
    try {
      await readinessRequest("validation",{key:unit.key,version:unit.version,scope,
        reviewer:nameOfReviewer(),gate:form.get("gate"),reference:form.get("reference"),withdraw});
      dashboardScope=scope;
      dashboardFilter="";
      await showDashboard();
      if ($("validation")) $("validation").open=true;
    } catch(error) { $("validationError").textContent=error.message; }
  };
}
