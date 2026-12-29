// Draft for office assignment 4, made before the build. Constructed records only; not used by the page.
"use strict";
// Synthetic cases; no network, no writes. Usage: node cases.js
const fs=require("fs"), B=require("../../../office/board/model.js");
const C=JSON.parse(fs.readFileSync(__dirname + "/../../../office/office.json"));
const NOW=Date.parse("2026-12-28T12:00:00Z"), at=m=>new Date(NOW-m*60000).toISOString(), me=C.founder, S=require("./status.js"), SHA="a".repeat(40);
const H=(agent,m,note="x",stage,n=218,x={})=>({state:"held",issue:n,run:"r1",agent,note,at:at(m),claims:[],attempts:{[n]:1},kicks:{},...(stage?{stage}:{}),...x});
const F=(m,note="#1 review",x={})=>({state:"free",agent:"project-lead",note,at:at(m),claims:[],attempts:{},kicks:{},...x});
const I=(n,l,x={})=>({number:n,title:"Task "+n,state:"open",body:"**Goal.** g\n\n**Lead:** NEO\n1. ECHO and GHOST pass the exact commit.",labels:["cw:task","cw:"+l].map(name=>({name})),...x});
const P=(n,ref,x={})=>({n,ref,...x});
const W=(n,m,agent,state,note="x")=>({n,m,body:"OFFICE-WORK "+JSON.stringify({agent,state,note})});
const R=(n,m,body)=>({n,m,body});
function run(c){
  const raw={lock:(c.lock||[F(600)]).map((s,k)=>({sha:""+k,html_url:"https://g/lock/"+k,commit:{message:JSON.stringify(s)}})),
   issues:(c.issues||[]).map(i=>({html_url:"https://g/i/"+i.number,closed_at:null,user:{login:me},...i})),
   pulls:(c.pulls||[]).map(p=>({number:p.n,title:"p",html_url:"https://g/p/"+p.n,head:{ref:p.ref,sha:SHA},state:p.state||"open",draft:false,created_at:at(50),merged_at:p.merged||null,user:{login:me}})),
   comments:(c.comments||[]).map((x,k)=>({created_at:at(x.m),updated_at:at(x.m),html_url:"https://g/c/"+x.n+"-"+k,issue_url:"https://a/issues/"+x.n,user:{login:me},body:x.body})),runs:[]};
  const d=B.slim(raw,C); for(const i of d.issues) Object.assign(i,S.roles(raw.issues.find(r=>r.number===i.n).body));
  return {team:A.map(call=>{const key=B.TEAM.find(t=>t[1]===call)[0]; return {call,...S.status(key,d,C,NOW,NOW-(c.read||0)*60000,!!c.sure,c.trouble||"")};})};
}
const word=s=>({idle:"resting",unverified:"unknown"}[s]||s);
const A=[["ACE"],["NEO"],["ECHO"],["ORION"],["LUNA"],["NOVA"],["GHOST"],["PULSE"]].map(x=>x[0]);
const t218=[I(218,"active")], neoH=H("developer",5,"building it","building");
// [name, input, expected {who:state}, text checks [who, regex], rest expectation for unnamed]
const K=[
["F1 NEO work record 5 min",{pulls:[P(196,"office/x")],comments:[W(196,5,"developer","working","building it")]},{NEO:"working"},[["NEO",/#196/],["NEO",/building it/]]],
["F1 NEO claim 35 min old",{lock:[H("developer",35,"long step","building")],issues:t218},{NEO:"unknown"},[["NEO",/#218/]]],
["F1 NEO record 40 min, PR open",{pulls:[P(196,"office/x")],comments:[W(196,40,"developer","working")]},{NEO:"unknown"},[["NEO",/#196/]]],
["F1 comment window full, all newer than 5 min, no record of NEO",{comments:Array.from({length:100},(_,k)=>R(9,1+k/100,"talk "+k))},{NEO:"unknown"},[],"unknown"],
["F2 ECHO testing, 3 min",{pulls:[P(196,"office/x")],comments:[W(196,3,"qa-engineer","testing","mutations")]},{ECHO:"testing"},[["ECHO",/mutations/]],"",{ECHO:3}],
["F2 ECHO testing 3 min, old claim record 300 min",{lock:[F(299),H("qa-engineer",300,"old",null,215)],pulls:[P(196,"office/x")],comments:[W(196,3,"qa-engineer","testing","mutations")]},{ECHO:"testing"},[],"",{ECHO:3}],
["F2 ECHO testing in claim, older done work record",{lock:[H("qa-engineer",3,"mutations","testing")],issues:t218,comments:[W(196,30,"qa-engineer","done")]},{ECHO:"testing"},[["ECHO",/#218/]],"",{ECHO:3}],
["F2 ECHO testing record 31 min",{pulls:[P(196,"office/x")],comments:[W(196,31,"qa-engineer","testing")]},{ECHO:"unknown"},[],"",{ECHO:31}],
["F3 NEO builds; ECHO, GHOST named reviewers",{lock:[neoH],issues:t218},{ECHO:"waiting",GHOST:"waiting",NEO:"working"},[["ECHO",/NEO/],["ECHO",/#218/],["ECHO",/review|check/i],["GHOST",/NEO/]]],
["F3 ACE holds, NEO delivered PR, reviews not begun",{lock:[H("project-lead",4,"checking delivery","planning")],issues:t218,pulls:[P(220,"claude/cw-task-218")]},{ECHO:"waiting",GHOST:"waiting"},[["ECHO",/ACE/],["ECHO",/#218/]]],
["F3 ECHO posted PASS, GHOST not yet",{lock:[H("project-lead",2,"waiting for GHOST"),H("qa-engineer",6,"checking","checking")],issues:t218,pulls:[P(220,"claude/cw-task-218")],comments:[R(220,4,"CW-QA PASS "+SHA)]},{ECHO:"completed",GHOST:"waiting"},[["ECHO",/https:\/\/g\/c\//]]],
["F3 office PR, ECHO record waiting for NEO",{pulls:[P(196,"office/x")],comments:[W(196,5,"developer","working"),W(196,5,"qa-engineer","waiting","for NEO's commit")]},{ECHO:"waiting",NEO:"working"},[["ECHO",/NEO/]]],
["F4 attempt 1 verdict, attempt 2 runs",{lock:[H("developer",5,"attempt 2","building",218,{attempts:{218:2},assigned:{218:{since:at(10),runs:["r1"]}}}),F(20,"#218 blocked"),H("qa-engineer",40,"attempt 1","checking",218,{run:"r0"})],issues:t218,comments:[R(218,35,"CW-QA FAIL "+SHA)]},{ECHO:"waiting",NEO:"working"},[["ECHO",/NEO/]]],
["F4 NEO finished #196, now works #218",{lock:[neoH],issues:t218,comments:[W(196,40,"developer","done","old work")]},{NEO:"working"},[["NEO",/#218/]],"",{},m=>!JSON.stringify(m.team.find(a=>a.call==="NEO")).includes("196")],
["F4 completion of #215 by NEO, now ACE holds #218",{lock:[H("project-lead",2,"claimed"),F(30,"#215 done",{completion:{task:215,by:"developer",recorded_by:null,link:"https://g/done215",result:"done"}})],issues:t218},{NEO:"waiting",ACE:"working"},[["NEO",/#218/]]],
["S working",{lock:[neoH],issues:t218},{NEO:"working",ACE:"waiting"},[["ACE",/NEO/],["ACE",/#218/]]],
["S testing",{lock:[H("developer",5,"suite","testing")],issues:t218},{NEO:"testing"},[["NEO",/suite/]]],
["S reviewing",{lock:[H("qa-engineer",5,"reading diff","checking")],issues:t218},{ECHO:"reviewing"},[["ECHO",/#218/]]],
["S available: sound reading, nothing assigned",{lock:[F(5)]},{NEO:"available",LUNA:"available"},[]],
["S no rest record exists, day-old quiet office",{lock:[F(1500)]},{NEO:"available"},[],"",{},m=>!m.team.some(a=>a.state==="idle")],
["S completed: completion record",{lock:[F(10,"#218 done",{completion:{task:218,by:"developer",recorded_by:null,link:"https://g/done",result:"done"}})],issues:[I(218,"done",{state:"closed",closed_at:at(10)})]},{NEO:"completed"},[["NEO",/https:\/\/g\/done/]]],
["S completed: own CW-REPORT",{lock:[F(5,"#218 done"),H("operations",20,"collect")],issues:[I(218,"review")],comments:[R(218,15,"CW-REPORT PULSE queue: 4")]},{PULSE:"completed"},[["PULSE",/https:\/\/g\/c\//]]],
["S work ended 'done' without proof",{pulls:[P(196,"office/x")],comments:[W(196,5,"qa-engineer","done")]},{ECHO:"available"},[["ECHO",/without proof/i]]],
["S blocked: only Lead",{lock:[F(5,"#218 blocked"),H("project-lead",6,"recording"),H("qa-engineer",8,"checking","checking"),H("developer",20,"building","building")],issues:[I(218,"blocked")]},{NEO:"blocked",ORION:"available"},[["NEO",/founder|you/i],["NEO",/#218/]],"",{},m=>m.team.filter(a=>a.state==="blocked").length===1],
["S recovering: restart recorded, not yet taken up",{lock:[F(2,"restart #218: no sign of life for 61 min",{attempts:{218:1},kicks:{218:{n:0,at:at(2)}}}),H("developer",63,"building","building")],issues:[I(218,"go")]},{ACE:"recovering",NEO:"recovering"},[["NEO",/#218/]]],
["S stalled 61 min",{lock:[H("developer",61,"building","building")],issues:t218},{NEO:"stalled"},[["NEO",/#218/]]],
["S unknown 45 min",{lock:[H("developer",45,"building","building")],issues:t218},{NEO:"unknown"},[]],
["D dependency moves: NEO hands to ECHO",{lock:[H("qa-engineer",2,"reading","checking"),neoH],issues:t218,pulls:[P(220,"claude/cw-task-218")]},{ECHO:"reviewing",NEO:"waiting",GHOST:"waiting"},[["NEO",/ECHO/]]],
["D ECHO fails it: back to NEO",{lock:[H("developer",2,"repair","building"),H("qa-engineer",6,"checking","checking")],issues:t218,pulls:[P(220,"claude/cw-task-218")],comments:[R(220,4,"CW-QA FAIL "+SHA)]},{NEO:"working",ECHO:"waiting"},[["ECHO",/NEO/]]],
["D two at once",{lock:[neoH],issues:t218,pulls:[P(196,"office/x")],comments:[W(196,4,"security-cost-auditor","reviewing","cost check")]},{NEO:"working",GHOST:"reviewing"},[["GHOST",/#196/],["NEO",/#218/]]],
["T reading 8 min old",{lock:[neoH],issues:t218,read:8},{NEO:"unknown",ECHO:"unknown"},[],"unknown"],
["T no claim record",{lock:[],issues:t218},{NEO:"unknown",LUNA:"unknown"},[],"unknown"],
["T claim on closed task, two readings",{lock:[neoH],issues:[I(218,"review",{state:"closed"})],sure:1},{NEO:"unknown"},[],"unknown"],
["T work says done, claim says held by same agent",{lock:[neoH],issues:t218,comments:[W(218,2,"developer","done")]},{NEO:"waiting"},[],"",{},m=>m.team.find(a=>a.call==="NEO").planned===true],
["T claim dated 3 min ahead",{lock:[H("developer",-3,"x","building")],issues:t218},{NEO:"unknown",LUNA:"unknown"},[],"unknown"],
["T work record dated 9 min ahead",{pulls:[P(196,"office/x")],comments:[W(196,-9,"developer","working")]},{NEO:"unknown"},[]],
["T completion comment dated ahead",{comments:[R(218,-9,"CW-REPORT PULSE done")],lock:[F(5),H("operations",20)]},{PULSE:"unknown"},[]],
["T out of order: newest done listed first",{pulls:[P(196,"office/x")],comments:[W(196,2,"developer","done"),W(196,9,"developer","working")]},{NEO:"available"},[["NEO",/without proof/i]]],
["X #204 replay: PULSE report refused",{lock:[F(10,"#204 blocked"),H("project-lead",11,"recording","recording",204),H("qa-engineer",12,"posting","checking",204),H("product-strategist",28,"PULSE comment was refused by guard","planning",204),H("operations",29,"collecting queue","planning",204)],issues:[I(204,"blocked")],comments:[R(204,27,"CW-REPORT NOVA order")]},{PULSE:"available",NOVA:"completed",NEO:"blocked"},[["PULSE",/without proof/i]]],
["X #204: NOVA/ECHO not blocked",{lock:[F(10,"#204 blocked"),H("qa-engineer",12,"posting","checking",204),H("operations",29,"collecting","planning",204)],issues:[I(204,"blocked")]},{PULSE:"available",ECHO:"available",NEO:"blocked"},[]],
["X failed reading",{lock:[neoH],issues:t218,trouble:"GitHub could not be reached"},{NEO:"unknown",LUNA:"unknown"},[],"unknown",{NEO:5}],
["X rate-limited reading",{lock:[neoH],issues:t218,read:12,trouble:"GitHub's hourly limit for this connection is reached"},{NEO:"unknown",ACE:"unknown"},[],"unknown"],
["X newest claim unreadable",{lock:["bad",neoH],issues:t218},{NEO:"unknown",LUNA:"unknown"},[],"unknown"],
["X reading recovers",{lock:[neoH],issues:t218,read:0},{NEO:"working"},[]],
];
let st=[],tx=[],strict=[];
K.forEach(([name,input,exp,checks,restDefault,last,extra],i)=>{
  if(input.lock&&input.lock[0]==="bad"){input={...input,lock:[{state:"busy"},neoH]};}
  const m=run(input), got=Object.fromEntries(m.team.map(a=>[a.call,word(a.state)]));
  const bad=[]; for(const [w,s] of Object.entries(exp)) if(got[w]!==s) bad.push(w+"="+got[w]+" want "+s);
  for(const [w,t] of Object.entries(last||{})){const a=m.team.find(a=>a.call===w); if(!a.at||Math.round((NOW-Date.parse(a.at))/60000)!==t) bad.push(w+" last time wrong");}
  if(extra&&!extra(m)) bad.push("extra check");
  const tbad=[]; for(const [w,re] of checks){const a=m.team.find(a=>a.call===w); const blob=JSON.stringify(a); if(!re.test(blob)) tbad.push(w+" lacks "+re.source);}
  // unnamed employees
  const rest=restDefault||"available", others=A.filter(w=>!(w in exp)&&w!=="ACE"&&got[w]!==rest);
  const n=i+1; if(bad.length)st.push(n); else if(tbad.length)tx.push(n); if(bad.length||tbad.length||others.length)strict.push(n);
  if(others.length) (globalThis.U=globalThis.U||[]).push(n+": "+others.map(w=>w+"="+got[w]).join(" "));
  console.log(n,name,"|",bad.join("; ")||"ok",tbad.length?"| text: "+tbad.join("; "):"");
});
console.log("passed",K.length-st.length-tx.length,"/",K.length); console.log("unnamed not at rest:",strict.filter(n=>!st.includes(n)&&!tx.includes(n)).join(",")); console.log("cases",K.length,"\nstate/time fail",st.length,st.join(","),"\ntext-only fail",tx.length,tx.join(","),"\nwith unnamed=available/unknown:",strict.length,"pass:",K.map((_,i)=>i+1).filter(n=>!strict.includes(n)).join(","));

console.log("unnamed detail\n"+(globalThis.U||[]).join("\n"));
