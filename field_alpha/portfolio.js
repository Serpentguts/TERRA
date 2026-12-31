"use strict";
const sections={bio:"Biography",interests:"Interests",pins:"Pinned discoveries",gallery:"Discovery gallery",artifacts:"Featured artifacts"};
const themes=["Woodland","Meadow","Wetland"];
const interests=["Mycology","Botany","Entomology","Restoration","Freshwater ecology","Microscopy"];
function personal() {
  return {name:"Rowan Moss",bio:"Looking for small changes on the woodland floor.",avatar:2,cover:1,
    interests:[],theme:0,vines:true,visible:[],pins:[],artifacts:[],...state.personal};
}
function earned() {
  return [state.entries.length>0?"Moss bed":"",state.entries.length>1?"Dew drop":"",state.lesson?"Fern frond":""].filter(Boolean);
}
function visibleEntries() {
  return state.entries.filter(e=>!e.restricted && !e.withdrawn);
}
function pinned(p) {
  const entries=visibleEntries();
  return p.pins.map(id=>entries.find(e=>e.id===id)).filter(Boolean);
}
function tiles(entries) {
  return entries.length ? `<div class="tiles">${entries.map(e=>`<a href="#entry-${safe(e.id)}">
    ${e.photo<0?icon("pen"):image(e.photo)}<strong>${safe(title(e))}</strong>
    <small>${e.name?"Tentative":"Unknown"}</small></a>`).join("")}</div>`:
    '<a class="back" href="#capture">Start a practice discovery →</a>';
}
function collection(p) {
  const visible=k=>p.visible.includes(k);
  return `<section class="folio tone${p.theme}">
    <div class="habitat">${image(p.cover)}${p.vines?'<span class="sprig" aria-hidden="true">'+icon("leaf")+icon("leaf")+icon("leaf")+'</span>':""}</div>
    <div class="portrait">${image(p.avatar)}<button id="edit">Edit profile</button></div>
    <b>Naturalist · Practice profile</b>
    <h1>${safe(p.name)}</h1>
    ${visible("bio")?`<p>${safe(p.bio)}</p>`:""}
    ${visible("interests")?`<div class="tags">${p.interests.map(i=>`<span>${safe(i)}</span>`).join("")}</div>`:""}
    </section>
    <small>Private · Only me on this browser. Anyone using this unlocked profile can see it.</small>
    <a href="#journal" class="primary">${icon("journal")}Field Journal · ${state.entries.length} saved · ${state.draft?1:0} draft</a>
    ${visible("pins")?`<h2>Pinned discoveries</h2>${pinned(p).map((entry,i)=>`<div class="pinned">${card(entry)}
    <div class="pair">${i?`<button data-first="${safe(entry.id)}">Move first</button>`:""}<button data-pin="${safe(entry.id)}">Unpin</button></div></div>`).join("")||"<p>Pin a discovery from an entry.</p>"}`:""}
    ${visible("artifacts")?`<h2>Featured artifacts</h2><div class="tags">${earned().filter(a=>p.artifacts.includes(a)).map(a=>`<span>${icon("leaf")}${a}</span>`).join("")||'<a href="#terrarium" class="back">View my terrarium →</a>'}</div>`:""}
    ${visible("gallery")?`<h2>Discovery gallery</h2>${tiles(visibleEntries())}`:""}
    ${!p.visible.length?'<p class="paper">Your collection is private. Edit your profile to choose what appears here.</p>':""}`;
}
function editProfile() {
  const p=personal();
  const checks=(key,items,values)=>items.map(([value,label])=>`<label class="check"><input type="checkbox" name="${key}" value="${safe(value)}" ${values.includes(value)?"checked":""}>${safe(label)}</label>`).join("");
  const options=(key,label,list)=>`<label>${label}<select name="${key}">${list.map((v,i)=>`<option value="${i}" ${p[key]===i?"selected":""}>${v}</option>`).join("")}</select></label>`;
  main.innerHTML=`<h1>Edit profile</h1><small>Only me on this browser · Use fictional details only</small>
    <form id="personal" method="post" autocomplete="off">
    <label>Practice name<input name="nickname" maxlength="36" value="${safe(p.name)}"></label>
    <label>Biography<textarea name="bio" maxlength="160">${safe(p.bio)}</textarea></label>
    <div class="pair">${options("avatar","Avatar",images)}${options("cover","Cover",images)}</div>
    ${options("theme","Habitat palette",themes)}
    ${checks("vines",[["yes","Decorative leaves"]],p.vines?["yes"]:[])}
    <fieldset><legend>Scientific interests</legend>${checks("interests",interests.map(i=>[i,i]),p.interests)}</fieldset>
    <fieldset><legend>Feature earned artifacts</legend>${checks("artifacts",earned().map(a=>[a,a]),p.artifacts)||"Visit Terrarium to find your first milestone."}</fieldset>
    <fieldset><legend>Show on my private profile</legend>${checks("visible",Object.entries(sections),p.visible)}</fieldset>
    <button class="primary">Save private profile</button><button type="button" id="cancel">Cancel</button></form>`;
  $("#cancel").onclick=render;
  $("#personal").onsubmit=event=>{
    event.preventDefault();
    const data=new FormData(event.currentTarget);
    const next={...p,name:data.get("nickname").trim()||"Rowan Moss",bio:data.get("bio"),vines:data.has("vines")};
    for(const k of ["avatar","cover","theme"]) next[k]=Number(data.get(k));
    for(const k of ["interests","artifacts","visible"]) next[k]=data.getAll(k);
    commit({...state,personal:next},"profile");
  };
  window.scrollTo(0,0);
  $("input[name=nickname]").focus();
}
function pin(id,first=false) {
  const p=personal();
  if(!visibleEntries().some(e=>e.id===id)) return;
  const pins=p.pins.filter(k=>k!==id);
  if(first || pins.length===p.pins.length) pins.unshift(id);
  const next={...state,personal:{...p,pins}};
  const button=$("#pin");
  if (!button) return commit(next,"profile");
  if (busy || blocked) return;
  // Keep the editor and its selected guide snapshot alive across retries.
  const route=location.hash;
  const controls=main.querySelectorAll("button");
  controls.forEach(el=>el.disabled=true);
  change(next,()=>{
    controls.forEach(el=>el.disabled=false);
    button.textContent=pins.includes(id)?"Unpin discovery":"Pin discovery";
    if(location.hash!==route) render();
  });
}
function bindProfile() {
  $("#edit").onclick=editProfile;
  for(const button of main.querySelectorAll("[data-pin]")) button.onclick=()=>pin(button.dataset.pin);
  for(const button of main.querySelectorAll("[data-first]")) button.onclick=()=>pin(button.dataset.first,true);
}
const lessons=[
  ["Mycology",0,"Ridges or folds?","What detail would you sketch under a cap?","Trace the spacing and branching of each ridge. A cap colour alone is a weak clue."],
  ["Botany",1,"What is a fiddlehead?","Which part is unfolding?","Compare a curled tip with a young frond."],
  ["Entomology",2,"Read the markings","How do the spots sit on each wing cover?","Sketch each side separately so another observer can compare patterns."],
  ["Restoration",1,"Two woodland plots","One plot has six covered squares out of ten. Another has three. What else matters?","Repeat with equal plot sizes and note the season before comparing change."],
  ["Freshwater ecology",0,"A stream edge","Where would you compare shade along a fictional stream?","Pair open and sheltered banks at the same time of day."],
  ["Microscopy",2,"A closer view","A practice slide shows two rings. How might you describe their size?","Record the scale and calibration before comparing measurements."]
];
function groups() {
  return `<h1>Groups</h1><p>Local study circles · Generated examples only</p>
    ${lessons.map(([topic,n,name,prompt,reason],i)=>i===1?
      `<a class="row" href="#community">${image(n)}<span><b>${topic}</b><strong>${name}</strong><small>Try the fern exercise</small></span>${icon("arrow")}</a>`:
      `<details><summary>${image(n)}<span><b>${topic}</b><strong>${name}</strong></span>${icon("arrow")}</summary>
        <p>${prompt}</p><details><summary>Compare field notes</summary><p>${reason}</p></details></details>`).join("")}
      <small>Practice privately. No members, messages or uploads.</small>`;
}
