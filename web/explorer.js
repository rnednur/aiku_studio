"use strict";
let graph;
const explore = {query:"",pack:"",symptom:"",key:"",trail:[]};
const exploreLink = id => `<button class="link" data-explore="${esc(id)}">${esc(id)} ↗</button>`;

function impactPreview(review) {
  const item=review.snapshot;
  const current=data.items.find(i=>i.key===item.key);
  if (current?.version!==item.version) return "<p>Impact unavailable for a superseded version.</p>";
  if (!graph.nodes.size) return "<p>Load the full corpus for impact analysis.</p>";
  if (item.prompt) {
    const refs=item.rubric.reference_units;
    return `<details class="impact"><summary>Review impact · ${refs.length} reference units</summary>
      <p>Only this rubric is proposed for revision. Check consistency with the following references.</p>
      ${refs.map(r=>graph.nodes.get(r.unit_id)?.revision===r.revision?exploreLink(r.unit_id):esc(r.unit_id)+" (unresolved)").join(" · ")}</details>`;
  }
  if (!current.revision) return "";
  const peers=graph.relationships(current,current.sections[review.section]);
  const cases=Array.from(graph.cases.get(item.key)||[]);
  return `<details class="impact"><summary>Review impact · ${peers.size} related units · ${cases.length} benchmark cases</summary>
    <p>Check these references before approval. Shared identifiers alone do not establish causality or propagate edits.</p>
    ${cases.length?"Benchmark cases · "+cases.map(esc).join(", "):""}
    ${Array.from(peers,([id,reasons])=>`<div>${exploreLink(id)} · ${esc([...reasons].join(" / "))}</div>`).join("")}
    ${exploreLink(item.key)}</details>`;
}

function showExplorer() {
  const packs=[...new Set([...units.values()].map(u=>u.domain))].sort();
  $("explorer").innerHTML=`
    <div class="lookup">
      <label>Search the corpus<input id="question" type="search" placeholder="Why is downlink throughput low with a strong signal?"></label>
      <label>Pack<select id="findPack"><option value="">All packs</option>${options(packs)}</select></label>
      <label>Symptom<select id="findSymptom"><option value="">All symptoms</option>${options([...graph.symptoms.keys()].sort())}</select></label>
    </div>
    <p class="muted">Local keyword ranking with telecom synonyms. Matches are leads for investigation.</p>
    <div class="exploreLayout"><aside><div id="matchCount"></div><div id="matches"></div><div class="row" id="paging"></div></aside>
    <article id="mapPanel"></article></div>`;
  for (const [id,key] of [["question","query"],["findPack","pack"],["findSymptom","symptom"]]) {
    $(id).value=explore[key];
    $(id).oninput=e=>{
      explore[key]=e.target.value;
      explore.trail=[];
      explore.key="";

      showMatches();
    };
  }
  showMatches();
}

function showMatches() {
  const hits=graph.search(explore.query,explore.pack,explore.symptom);
  let position=hits.findIndex(h=>h.unit.key===explore.key);
  if (position<0) {
    position=0;
    explore.key=hits[0]?.unit.key||"";
  }
  const size=20, start=Math.floor(position/size)*size;
  $("matchCount").textContent=hits.length+" matches";
  $("matches").innerHTML=hits.slice(start,start+size).map(({unit,matched})=>
    `<button class="result" aria-pressed="${unit.key===explore.key}" data-focus="${esc(unit.key)}">
       <small>${esc(unit.domain)}</small>${esc(unit.title)}
       <span>${esc(matched.length?"Matched · "+matched.join(", "):unit.key)}</span></button>`).join("");
  $("paging").innerHTML=`<button id="earlier" ${start?"":"disabled"}>Previous</button>
    <span>${hits.length?start+1:0}–${Math.min(start+size,hits.length)}</span>
    <button id="later" ${start+size<hits.length?"":"disabled"}>Next</button>`;
  function page(i) {
    explore.key=hits[i].unit.key;
    showMatches();
    $("matches").scrollTop=0;
  }
  $("earlier").onclick=()=>page(start-size);
  $("later").onclick=()=>page(start+size);
  $("matches").querySelectorAll("button").forEach(b=>b.onclick=()=>{
    explore.key=b.dataset.focus;
    showMatches();
    if (innerWidth<800) $("mapPanel").scrollIntoView();
  });
  const unit=units.get(explore.key);
  if (!unit) { $("mapPanel").textContent="No matching hypotheses. Try a shorter query or clear a filter."; return; }
  drawMap(unit);
}

function drawMap(unit) {
  const evidence=unit.sections.filter(s=>s.metric);
  const links=Array.from(graph.relationships(unit));
  const cross=links.filter(([id])=>units.get(id).domain!==unit.domain);
  const alternatives=unit.alternatives.filter(id=>units.has(id));
  const benchmarks=[...(graph.cases.get(unit.key)||[])];
  const edgeButtons=rows=>rows.map(([id,reasons])=>`<div class="related">${exploreLink(id)}
    <small>${esc(units.get(id).domain)}</small><p class="muted">${esc([...reasons].join(" / "))}</p></div>`).join("");
  const symptom=evidence.find(s=>s.name==="Evidence · symptom");
  $("mapPanel").innerHTML=`
    <div class="row"><small>${esc(unit.networkDomain||"")} · ${esc(unit.domain)} · v${esc(unit.revision)}</small>
      ${explore.trail.length?'<button class="link" id="backNode">← Previous unit</button>':""}</div>
    <h2>${esc(unit.title)}</h2>
    <div class="row">${unitLink(unit.key)}<span class="badge">Read only</span></div>
    <div class="network">
      ${symptom?`<button class="symptom" id="sameSymptom"><small>Symptom · ${graph.symptoms.get(symptom.metric).size} hypotheses</small>${esc(symptom.metric)}</button>`:""}
      <div class="hypothesis"><small>Hypothesis</small>${esc(unit.sections[0].body.split("\n")[0])}</div>
      <div class="branches">${evidence.map((s,i)=>`<button aria-pressed="false" data-evidence="${i}"><small>${esc(s.name)}</small>${esc(s.metric)}</button>`).join("")}</div>
      <div id="evidenceDetail"></div>
    </div>
    <details id="actions"><summary>Investigation and parameter dependencies</summary>${actionDetails(unit)}</details>
    <h3>Competing hypotheses</h3>${alternatives.map(exploreLink).join(" · ")||"None linked in this snapshot."}
    <h3>Related units</h3>
    <p class="muted">A shared metric, recipe or case indicates a possible connection. Pack boundaries may differ from network domains.</p>
    <label class="mine"><input type="checkbox" id="otherPacks">Other packs only · ${cross.length}</label>
    <div id="neighbors"></div>
    <h3>Benchmark references</h3>${benchmarks.map(id=>`<button class="link" data-case="${esc(id)}">${esc(id)} →</button>`).join(" · ")||"None in this benchmark."}`;
  function displayEvidence(index) {
    const section=evidence[index];
    if (!section) return;
    $("mapPanel").querySelectorAll("[data-evidence]").forEach(b=>b.setAttribute("aria-pressed",String(Number(b.dataset.evidence)===index)));
    const contracts=graph.sources(section);
    $("evidenceDetail").innerHTML=`<small>${section.required?"Required":"Optional"} evidence</small>
      <p>${esc(section.body.split("\n\n")[0])}</p>
      <b>${esc(graph.route(section)||"No synthetic recipe linked")}</b>
      ${contracts.length?`<label>Shared source contract<select id="contractPick">${options(contracts)}</select></label><div id="contractPeers"></div>`:""}
      <details><summary>Condition and route details</summary><div class="copy">${esc(section.body)}</div></details>`;
    if (contracts.length) {
      const updatePeers=()=>{
        const ids=[...graph.contracts.get($("contractPick").value)].filter(id=>id!==unit.key);
        const groups=new Map();
        for (const id of ids) {
          const peer=units.get(id);
          const label=[peer.networkDomain,peer.domain].filter(Boolean).join(" · ");
          if (!groups.has(label)) groups.set(label,[]);
          groups.get(label).push(id);
        }
        $("contractPeers").innerHTML=`<p class="muted">${ids.length} other units use this contract. Shared inputs do not establish a common cause.</p>`+
          [...groups].map(([group,keys])=>`<details><summary>${esc(group)} · ${keys.length}</summary>${keys.map(exploreLink).join(" · ")}</details>`).join("");
      };
      $("contractPick").onchange=updatePeers;
      updatePeers();
    }
  }
  displayEvidence(0);
  $("mapPanel").querySelectorAll("[data-evidence]").forEach(b=>b.onclick=()=>displayEvidence(Number(b.dataset.evidence)));
  function neighbors() {
    const rows=$("otherPacks").checked?cross:links;
    $("neighbors").innerHTML=edgeButtons(rows)||"No matching connections in this snapshot.";
  }
  $("otherPacks").onchange=neighbors;
  neighbors();
  if ($("sameSymptom")) $("sameSymptom").onclick=()=>{
    Object.assign(explore,{query:"",pack:"",symptom:symptom.metric});
    showExplorer();
  };
  if ($("backNode")) $("backNode").onclick=()=>{
    Object.assign(explore,explore.trail.pop());
    showExplorer();
  };
}

function actionDetails(unit) {
  const investigation=unit.sections.find(s=>s.name==="Investigation and validation");
  const parameters=new Map((unit.parameters||[]).map(p=>[p.id,p]));
  const actions=(unit.actions||[]).map(a=>{
    const mapped=(a.parameters||[]).map(id=>{
      const p=parameters.get(id);
      const edges=(p?.dependencies||[]).map(d=>esc(d.relation.replaceAll("_"," "))+" → "+esc(d.target));
      return `<li>${esc(id)} · ${esc(p?.description||"Unresolved parameter")}<br>${edges.join("<br>")}</li>`;
    });
    return `<h3>${esc(a.id)}</h3><p>${esc(a.intent)}</p>${mapped.length?"<ul>"+mapped.join("")+"</ul>":"No parameters mapped to this intervention."}`;
  });
  return `<p class="muted">These actions belong to the hypothesis. Evidence selection does not authorize a parameter change.</p>
    ${actions.join("")||"Structured parameter links unavailable. Reimport the corpus for current metadata."}
    <div class="box copy">${esc(investigation?.body||"")}</div>`;
}

document.addEventListener("click",e=>{
  const id=e.target.dataset?.explore;
  if (id&&units.has(id)) {
    if (mode==="exploreTab") {
      const {key,query,pack,symptom}=explore;
      explore.trail.push({key,query,pack,symptom});
    } else explore.trail=[];
    Object.assign(explore,{key:id,query:"",symptom:"",pack:""});
    navigate("exploreTab");
  }
  if (e.target.dataset?.case) {
    navigate("queue");
    $("search").value=e.target.dataset.case;
    render();
  }
});
