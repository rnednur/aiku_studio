"use strict";

// Keep documented relationships separate from inferred search results.
function knowledgeGraph(items) {
  const nodes = new Map(items.filter(i=>i.revision).map(i=>[i.key,i]));
  const metrics = new Map(), recipes = new Map(), symptoms = new Map();
  const contracts = new Map();
  const incoming = new Map(), cases = new Map(), parameters = new Map();
  const documents = [], frequencies = new Map();
  const stop = new Set("what why how when the and for this with should from check find show could does cause causes investigate are can have has which might would after".split(" "));
  const synonyms = new Map(Object.entries({
    slow:"throughput", speed:"throughput", speeds:"throughput", download:"downlink",
    downloads:"downlink", upload:"uplink", dl:"downlink", ul:"uplink", delay:"latency",
    drops:"drop", dropped:"drop", calls:"call", failures:"failure", handovers:"handover",
    packets:"packet", voice:"audio", poor:"low"
  }));
  const tokens = text => new Set((text.toLowerCase().match(/[a-z0-9]+/g)||[])
    .filter(t=>t.length>1&&!stop.has(t)).map(t=>synonyms.get(t)||t));
  function add(map,key,id) {
    if (!key) return;
    if (!map.has(key)) map.set(key,new Set());
    map.get(key).add(id);
  }
  function route(section) {
    if (!section.recipe) return "";
    const rev = section.routeVersion || section.body.match(/^Recipe version: (.+)$/m)?.[1];
    return section.recipe + (rev ? " @ "+rev : " (version unknown)");
  }
  function sources(section) {
    const text=section.body.split("Source contracts: ")[1] || "";
    return Array.from(text.matchAll(/• Id: (.+)\nVersion: (.+)/g),m=>m[1]+" @ "+m[2]);
  }
  for (const unit of nodes.values()) {
    const evidence = unit.sections.filter(s=>s.metric);
    for (const s of evidence) {
      add(metrics,s.metric,unit.key);
      if (!route(s).endsWith("(version unknown)")) add(recipes,route(s),unit.key);
      for (const source of sources(s)) add(contracts,source,unit.key);
      if (s.name==="Evidence · symptom") add(symptoms,s.metric,unit.key);
    }
    for (const id of unit.alternatives) add(incoming,id,unit.key);
    for (const p of unit.parameters||[]) add(parameters,p.id,unit.key);
    const title = tokens(unit.key+" "+unit.title);
    const body = tokens([unit.sections[0].body, unit.networkDomain||"",unit.domain,
      ...evidence.flatMap(s=>[s.metric,s.recipe,...sources(s),s.body.split("\n\n")[0]]),
      ...(unit.parameters||[]).map(p=>p.id+" "+p.description)].join(" "));
    for (const word of new Set([...title,...body])) frequencies.set(word,(frequencies.get(word)||0)+1);
    documents.push({unit,title,body});
  }
  for (const c of items.filter(i=>i.prompt&&!i.generated)) {
    for (const ref of c.rubric.reference_units) {
      if (nodes.get(ref.unit_id)?.revision===ref.revision) add(cases,ref.unit_id,c.key);
    }
  }
  function search(query,pack="",symptom="") {
    const terms=tokens(query), exact=query.trim().toLowerCase();
    const results=[];
    for (const {unit,title,body} of documents) {
      if ((pack&&unit.domain!==pack)||(symptom&&!symptoms.get(symptom)?.has(unit.key))) continue;
      const matched=[...terms].filter(t=>title.has(t)||body.has(t));
      let score=matched.reduce((n,t)=>n+(title.has(t)?4:1)*Math.log(1+nodes.size/frequencies.get(t)),0);
      if (exact===unit.key.toLowerCase()) score+=1000;
      if (!exact||score) results.push({unit,score,matched});
    }
    return results.sort((a,b)=>b.score-a.score||a.unit.key.localeCompare(b.unit.key));
  }
  function relationships(unit,section=null) {
    const links=new Map();
    function connect(ids,label) {
      for (const id of ids||[]) if (id!==unit.key&&nodes.has(id)) add(links,id,label);
    }
    connect(unit.alternatives,"Competing hypothesis");
    connect(incoming.get(unit.key),"Lists this unit as a competitor");
    for (const s of section?.metric?[section]:unit.sections.filter(s=>s.metric)) {
      connect(metrics.get(s.metric),"Metric ID · "+s.metric);
      connect(recipes.get(route(s)),"Recipe · "+route(s));
    }
    for (const p of unit.parameters||[]) connect(parameters.get(p.id),"Parameter ID · "+p.id);
    for (const id of cases.get(unit.key)||[]) {
      const c=items.find(i=>i.key===id);
      connect(c.rubric.reference_units.filter(r=>nodes.get(r.unit_id)?.revision===r.revision)
        .map(r=>r.unit_id),"Referenced together · "+id);
    }
    return links;
  }
  return {contracts,sources,nodes,search,relationships,symptoms,route,cases};
}
if (typeof module!=="undefined") module.exports=knowledgeGraph;
