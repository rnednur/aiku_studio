"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const build=require("./web/graph.js");

function unit(key,pack,recipeVersion="1") {
  return {key,domain:pack,title:key,revision:"1",alternatives:[],sections:[
    {name:"Hypothesis",body:"Review measurements"},
    {name:"Evidence · symptom",metric:key+"_metric",recipe:"test",routeVersion:recipeVersion,
      body:"Source contracts: • Id: demo.events\nVersion: 2"}
  ]};
}

test("queries rank title matches and respect symptom and pack",()=>{
  const a=unit("nr.downlink.throughput","ran"), b=unit("core.loss","core");
  const graph=build([a,b]);
  assert.equal(graph.search("why are downloads slow?")[0].unit,a);
  assert.equal(graph.search("throughput","core").length,0);
  assert.equal(graph.search("","","core.loss_metric")[0].unit,b);
  assert.equal(graph.search("absent").length,0);
});

test("recipe versions, reverse links and shared contracts stay distinct",()=>{
  const a=unit("a","ran"), b=unit("b","transport"), c=unit("c","core","2");
  c.alternatives=["a"];
  const graph=build([a,b,c]);
  assert.deepEqual([...graph.relationships(a).get("b")],["Recipe · test @ 1"]);
  assert.deepEqual([...graph.relationships(a).get("c")],["Lists this unit as a competitor"]);
  assert.equal(graph.contracts.get("demo.events @ 2").size,3);
  assert.equal(graph.relationships(c).has("b"),false);
});

test("only benchmark references with exact revisions link units",()=>{
  const a=unit("a","ran"), b=unit("b","core","2");
  const task={key:"case",prompt:"test",rubric:{reference_units:[
    {unit_id:"a",revision:"1"},{unit_id:"b",revision:"2"}]}};
  assert.equal(build([a,b,task]).relationships(a).size,0);
  task.rubric.reference_units[1].revision="1";
  assert.ok(build([a,b,task]).relationships(a).get("b").has("Referenced together · case"));
  task.generated=true;
  assert.equal(build([a,b,task]).relationships(a).size,0);
});

test("section impact excludes other unrelated measurements",()=>{
  const a=unit("a","ran"), b=unit("b","core","2");
  a.sections.push({name:"Evidence · e2",metric:b.sections[1].metric,body:"other"});
  const g=build([a,b]);
  assert.ok(g.relationships(a).has("b"));
  assert.equal(g.relationships(a,a.sections[1]).size,0);
});
