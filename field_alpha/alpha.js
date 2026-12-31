"use strict";
// This shell has no legacy journal readers, provider clients or media inputs.
const $ = selector => document.querySelector(selector);
const main = $("#main");
const paths = {
  explore: "M12 2a10 10 0 1 0 .01 0M16 8l-2.5 5.5L8 16l2.5-5.5Z",
  journal: "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14",
  capture: "M3 7h4l2-3h6l2 3h4q1 0 1 2v10q0 1-2 1H4q-2 0-2-1V9q0-2 1-2M16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
  terrarium: "M7 3h10v3H7zM8 6v2c-6 6-5 11 0 13h8c5-2 6-7 0-13V6M12 20v-4q-4 0-4-4 4 0 4 4 0-5 4-5 0 4-4 5",
  community: "M10 12a4 4 0 1 0-.01 0M2 20q0-6 8-6t8 6M16 5a3 3 0 0 1 0 6m2 3q4 1 4 6",
  lock: "M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3",
  leaf: "M3 21 16 8M6 18Q0 4 21 3q0 20-15 15Z",
  arrow: "m9 5 7 7-7 7", tick: "m4 12 5 5L20 6",
  pen: "m3 21 5-1L21 7l-4-4L4 16zM14 6l4 4",
  drop: "M12 2Q4 12 5 15a7 7 0 1 0 14 0Q20 12 12 2Z"
};
const icon = name => `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="` + paths[name] + '"/></svg>';
const pages = { explore: "Explore", journal: "Field Journal", capture: "Capture", terrarium: "Terrarium", community: "Community" };
pages.groups="Groups";
pages.profile="Profile";
paths.groups=paths.community;
paths.profile="M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21v-2a8 6 0 0 1 16 0v2Z";
const images = ["Chanterelles", "Fern", "Ladybug"];
const descriptions = ["Golden mushrooms on moss", "Curled green fern frond", "Red beetle with black spots"];
const image = n => `<span class="photo p${n}" role="img" aria-label="Generated: ${descriptions[n]}"></span>`;
const date = ms => new Date(ms).toLocaleDateString("en-US", {month:"short", day:"numeric", year:"numeric"});
const safe = value => String(value).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const privacy = `<span class="privacy">${icon("lock")} Only on this device · Location off</span>`;
const link = (id, label, symbol) => `<a class="primary" href="#${id}">${icon(symbol)}${label}</a>`;
const nav = $("nav");
nav.innerHTML = ["explore","groups","capture","terrarium","profile"].map(id =>
  `<a href="#${id}"><span>${icon(id)}</span>${pages[id]}</a>`).join("");
$("#privacy").innerHTML = icon("lock");
$("#privacy").onclick = () => $("dialog").showModal();
$("#close").onclick = () => $("dialog").close();

let db, state, page, busy = false, pending = 0, blocked = false;
$(".skip").onclick = event => { event.preventDefault(); main.focus(); };
let lessonPending = false;
const hasContent = draft => Boolean(draft && (draft.photo !== -1 || draft.note.trim()));
const notice = $("#notice");
const blank = () => ({rev:0, entries:[], draft:null, lesson:false});

// Serialize local edits. The revision comparison and replacement share one
// transaction, including moving the draft into the journal exactly once.
const updates=new BroadcastChannel("terra-practice-revision");
function transact(next,event,onRead) {
  return new Promise((resolve, reject) => {
    const tx = db.transaction("profile", next ? "readwrite" : "readonly");
    const store = tx.objectStore("profile");
    const read = store.get("practice");
    let saved, conflict = false;
    read.onsuccess = () => {
      const prior = read.result === undefined ? blank() : read.result;
      if (!next) { saved = prior; onRead?.(prior); return; }
      if (event) {
        const existing=prior.entries.flatMap(e=>e.events || []).find(e=>e.id===event.id);
        if (existing && JSON.stringify(existing)===JSON.stringify(event)) { saved=prior; return; }
        const target=prior.entries.find(e=>e.id===event.observation);
        const update=next.entries.find(e=>e.id===event.observation);
        if(!update || update.active!==event.id || update.name!==event.label ||
           JSON.stringify(update.events.at(-1))!==JSON.stringify(event)) {
          conflict=true;
          tx.abort();
          return;
        }
        if (existing || !target || event.expectedRevision!==prior.rev ||
            eventsOf(target).at(-1)?.id!==event.prior) {
          conflict=true;
          tx.abort();
          return;
        }
      }
      if (prior.rev !== state.rev) {
        conflict = true;
        tx.abort();
        return;
      }
      saved = {...next, rev:prior.rev + 1};
      store.put(saved, "practice");
    };
    tx.oncomplete = () => resolve(saved);
    tx.onabort = () => reject(new Error(conflict ? "conflict" : "storage"));
  });
}
function fail(error, retry) {
  blocked = true;
  status("Not saved. Check the notice above.");
  // Keep an interrupted approval readable so the user can copy their input.
  for (const field of main.querySelectorAll("textarea:disabled, #name:disabled")) {
    field.disabled = false;
    field.readOnly = true;
  }
  if (!state) main.textContent = "The notebook could not be opened.";
  notice.hidden = false;
  notice.textContent = error.message === "conflict"
    ? "Not saved. Another tab changed the notebook. Copy your edits before reloading."
    : "Not saved. Device storage is unavailable or full. Keep this tab open.";
  if (error.message !== "conflict") {
    const button = document.createElement("button");
    button.textContent = "Retry";
    button.onclick = () => {
      if (lessonPending) notice.textContent = "Saving lesson...";
      else notice.hidden = true;
      blocked = false;
      retry();
    };
    notice.append(button);
  }
  notice.scrollIntoView({block:"start"});
}
function status(text) {
  if ($("#status")) $("#status").textContent = text;
}
function change(next, after,event) {
  if (blocked || busy) return;
  busy = true;
  status("Saving…");
  transact(next,event).then(saved => {
    updates.postMessage(saved.rev);
    state = saved;
    busy = false;
    if (pending) {
      pending = 0;
      saveDraft();
    } else if (after) {
      after();
    } else {
      status(state.draft ? "Draft saved on this device" : "Empty draft cleared.");
      $("#save").disabled = !state.draft;
      $("#discard").hidden = !state.draft;
      $("#discard").disabled = false;
      if (location.hash !== "#capture") render();
    }
  }, error => {
    busy = false;
    pending = 0;
    fail(error, after ? () => change(next, after,event) : saveDraft);
  });
}
function readDraft() {
  const selected = main.querySelector('[name="photo"]:checked');
  return {note:$("#note").value, photo:Number(selected.value)};
}
function saveDraft() {
  if (busy) { pending = 1; return; }
  $("#save").disabled = true;
  $("#discard").disabled = true;
  const draft = readDraft();
  change({...state, draft:hasContent(draft) ? draft : null});
}
function commit(next, destination,event) {
  if (blocked || busy) return;
  main.querySelectorAll("button,textarea,input,select").forEach(el => el.disabled = true);
  change(next, () => {
    if (location.hash === "#" + destination) render();
    else location.hash = destination;
  },event);
}
const title = entry => entry.name || descriptions[entry.photo] || "Field note";
function card(entry) {
  return `<a class="row" href="#entry-${safe(entry.id)}">
    ${entry.photo < 0 ? icon("pen") : image(entry.photo)}
    <span><strong>${safe(title(entry))}</strong><small>${date(entry.time)} · ${entry.name ? "Tentative" : "Unknown"}</small></span>
    ${icon("arrow")}</a>`;
}
function draftCard() {
  return state.draft ? `<a href="#capture" class="row draft">${icon("pen")}<span><strong>Resume draft</strong><small>Saved on this device</small></span>${icon("arrow")}</a>` : "";
}
function explore() {
  return `<div class="heading"><h1>Explore</h1><small>${date(Date.now())}</small></div>
    <section class="hero">${image(0)}
      <div><b>Field prompt</b><h2>Look closer at<br>the forest floor.</h2>
      ${link("capture",state.draft ? "Resume draft" : "New observation","capture")}</div>
    </section>
    <p class="hint">Generated scenes · Practice notes only</p>
    <div class="heading"><h2>Recent finds</h2><a href="#journal">Field Journal ${icon("arrow")}</a></div>
    ${draftCard()}${visibleEntries().slice(0,2).map(card).join("") || `<a class="row" href="#capture">${icon("journal")}<span><strong>Start your field journal</strong><small>Try a scene or write a note.</small></span>${icon("arrow")}</a>`}
    <h2>Learn together</h2>
    <a class="row" href="#community">${image(1)}<span><strong>What is a fiddlehead?</strong><small>Botany · Practice card</small></span>${icon("arrow")}</a>`;
}
function journal() {
  return `<h1>Field Journal</h1>${privacy}${draftCard()}
    <h2>Observations (${state.entries.length})</h2>
    ${visibleEntries().map(card).join("") || "<p>Your saved observations will appear here.</p>"}
    ${link("capture", state.draft ? "Continue draft" : "New observation", "capture")}
    <p class="hint">This browser only. No photo backup. Clearing site data erases this notebook.</p>`;
}
function capture() {
  const draft = state.draft || {note:"",photo:-1};
  return `<h1>Capture</h1>${privacy}
    <fieldset><legend>Choose a generated scene</legend><div class="options">
    ${[0,1,2,-1].map(i => `<label><input type="radio" name="photo" value="${i}" ${draft.photo === i ? "checked" : ""}>
      <span>${i < 0 ? icon("pen") : image(i)}${images[i] || "Note only"}</span></label>`).join("")}</div></fieldset>
    <label for="note">Distinguishing features</label>
    <textarea rows="4" maxlength="600" autocomplete="off" spellcheck="false" id="note" placeholder="Curled tip, tiny hairs, bright green…">${safe(draft.note)}</textarea>
    <small>Fictional notes only. Leave out names and places.</small>
    <p id="status" role="status">${state.draft ? "Draft saved on this device" : "Choose a scene or type a practice note."}</p>
    <button class="primary" id="save" ${state.draft ? "" : "disabled"}>${icon("journal")}Save to journal</button>
    <button id="discard" class="choice" ${state.draft ? "" : "hidden"}>Discard draft</button>`;
}
function bindCapture() {
  $("#note").oninput = saveDraft;
  main.querySelectorAll("input").forEach(el => el.onchange = saveDraft);
  $("#discard").onclick = () => {
    if (busy || blocked || !state.draft) return;
    if (confirm("Discard this draft and its scene? Saved observations will stay in your journal.")) {
      commit({...state, draft:null}, "journal");
    }
  };
  $("#save").onclick = () => {
    const draft = readDraft();
    if (!hasContent(draft)) {
      status("Add a feature or choose a scene.");
      return;
    }
    const entry = {...draft, id:crypto.randomUUID(), time:Date.now(), name:"", history:[],events:[]};
    const initial=proposal(entry,"",null,"");
    entry.events.push(initial);
    entry.active=initial.id;
    commit({...state, draft:null, entries:[entry,...state.entries]}, "entry-" + entry.id);
  };
}
function detail(entry) {
  return `<a class="back" href="#journal">← Field Journal</a>
    <h1>${safe(title(entry))}</h1>${privacy}
    ${entry.photo >= 0 ? image(entry.photo) : ""}
    <p class="hint">${date(entry.time)} · ${entry.photo < 0 ? "Note only" : "Generated image"} · Saved</p>
    <p class="paper">${safe(entry.note || "No notes yet.")}</p>
    ${identityEditor(entry)}
    <button class="choice" id="pin">${personal().pins.includes(entry.id)?"Unpin discovery":"Pin discovery"}</button>
    <small>Visible when pinned discoveries are enabled on your private profile.</small>`;
}
function terrarium() {
  const goals = [
    ["Moss bed", "Save your first observation.", state.entries.length > 0, "leaf"],
    ["Dew drop", "Record a second observation.", state.entries.length > 1, "drop"],
    ["Fern frond", "Complete the teaching card.", state.lesson, "journal"]
  ];
  const count = goals.filter(g => g[2]).length;
  return `<h1>Terrarium</h1><p>Your private collection · ${count} of 3 milestones</p>
    <div class="forest">
    <svg viewBox="0 0 330 212" role="img" aria-label="Glass terrarium with soil and ${count} decorations">
      <defs>
        <linearGradient id="glass"><stop stop-color="#ffffff" stop-opacity=".55"/><stop offset=".2" stop-color="#91ba98" stop-opacity=".2"/><stop offset=".9" stop-color="#dcf9d8" stop-opacity=".4"/><stop offset="1" stop-color="white" stop-opacity=".7"/></linearGradient>
        <path id="jar" d="M113 37H217V53Q268 86 250 162Q244 190 222 190H108Q86 190 80 162Q62 86 113 53Z"/>
        <clipPath id="clip"><use href="#jar"/></clipPath>
      </defs>
      <ellipse cx="165" cy="190" rx="104" ry="10" fill="#132f29" opacity=".35"/>
      <use href="#jar" fill="url(#glass)" stroke="#f4ffe6" stroke-width="3"/>
      <g clip-path="url(#clip)">
        <path d="M70 153Q107 131 161 149T260 132V197H70" fill="#724932"/>
        <path d="M70 174Q117 149 164 169T260 152V200H70" fill="#402f25"/>
        ${goals[0][2] ? '<path d="M70 152Q95 103 140 136Q170 112 191 135Q239 98 264 143Q208 169 160 151T70 161" fill="#a3bc53"/><path d="M75 149Q120 123 178 152Q215 128 259 131Q214 163 174 159T75 151" fill="#50712c"/>' : ""}
        ${goals[1][2] ? '<path d="M125 93Q91 139 125 139Q155 139 125 93" fill="#94e2d5"/><circle cx="118" cy="124" r="5" fill="white"/>' : ""}
        ${goals[2][2] ? `<g transform="translate(181 143) rotate(13)"><path d="M0 0V-84" stroke="#2a593b" stroke-width="3"/>${Array.from({length:7},(_,i)=>`<path transform="translate(0 -${12+i*10}) scale(${1-i*.095})" d="M0 0Q-28 3-36-19Q-14-18 0-4Q14-18 36-19Q28 3 0 0" fill="#244d31"/>`).join("")}</g>` : ""}
        <path d="M94 94Q87 113 90 130" stroke="white" stroke-width="5" stroke-linecap="round" fill="none" opacity=".65"/>
      </g>
      <rect x="103" y="20" width="124" height="22" rx="6" fill="#ad7145"/><rect x="103" y="20" width="124" height="7" rx="4" fill="#dfae74"/>
    </svg></div>
    ${goals.map(([name,task,done,symbol])=>`<div class="row">${icon(symbol)}<span><strong>${name}</strong><small>${done?"Earned · ":""}${task}</small></span>${done?icon("tick"):""}</div>`).join("")}
    <p class="hint">Just for fun. No trading, ranking or scientific credit.</p>`;
}
function community() {
  return `<a class="back" href="#groups">← Groups · Botany</a><h1>Community</h1><p>Practice together · Nothing is sent</p>
    <article>${image(1)}<div>
      <b>Generated teaching example</b>
      <h2>What is a fiddlehead?</h2>
      <p>Look at the tight spiral. Which part of a fern is unfurling?</p>
      <button id="frond" class="choice">A young frond</button>
      <button id="flower" class="choice">A flower bud</button>
      <a class="back" href="#groups">Skip exercise</a><p role="status" id="answer">${state.lesson ? "A young frond. " + TerraLife.KINDS.fern.fact : ""}</p>
      ${state.lesson ? '<small>Teaching card complete · Fern frond earned</small>' : ""}
    </div></article><p class="hint">Discuss the example in person. Your journal stays private.</p>`;
}
let view=0;
function render() {
  const ticket=++view;
  if (!state) return;
  const hash = location.hash.slice(1);
  const entry = visibleEntries().find(e => "entry-" + e.id === hash);
  page = entry ? "journal" : Object.hasOwn(pages,hash) ? hash : "explore";
  document.title = pages[page] + " · TERRA";
  for (const a of nav.children) {
    if (a.hash === "#" + (page==="community"?"groups":page)) a.setAttribute("aria-current","page");
    else a.removeAttribute("aria-current");
  }
  if(page==="journal") $("#journalLink").setAttribute("aria-current","page");
  else $("#journalLink").removeAttribute("aria-current");
  if(page==="profile" && !lessonPending) {
    main.textContent="Opening private collection…";
    if(document.hidden) return;
    main.focus({preventScroll:true});
    window.scrollTo(0,0);
    // No cached gallery is mounted while waiting for the current persisted profile.
    transact(null,null,latest=>{
      if(document.hidden || ticket!==view || location.hash!=="#profile" || busy || blocked) return;
      state=latest;
      if(!hasContent(state.draft)) state.draft=null;
      main.innerHTML=collection(personal());
      bindProfile();
    }).catch(()=>{ if(ticket===view) main.textContent="Collection unavailable. Reopen Profile."; });
    return;
  }
  main.innerHTML = entry ? detail(entry) : ({explore,journal,capture,terrarium,community,groups,
    profile:()=>'<h1>Profile</h1><p>Finish the interrupted lesson to view your collection.</p>'})[page]();
  main.focus({preventScroll:true});
  window.scrollTo(0,0);
  // Lesson writes can outlive their view. Keep navigation available, but
  // prevent a second edit against the same revision until retry completes.
  if (lessonPending) {
    main.querySelectorAll("button,textarea,input,select").forEach(el => el.disabled = true);
    return;
  }
  if (hash==="journal") refreshJournal();
  if (page === "capture") bindCapture();
  if (entry) {
    bindIdentity(entry);
    $("#pin").onclick=()=>pin(entry.id);
  }
  if (page === "community") {
    for (const id of ["frond","flower"]) {
      $("#" + id).onclick = () => {
        const message = (id === "frond" ? "Yes! " : "Look again. ") + "A young frond. " + TerraLife.KINDS.fern.fact;
        if (state.lesson) { $("#answer").textContent = message; return; }
        main.querySelectorAll("button").forEach(el=>el.disabled=true);
        lessonPending = true;
        change({...state,lesson:true}, () => {
          lessonPending = false;
          notice.hidden = true;
          render();
          if (page === "community") {
            $("#answer").textContent = message;
            $("#" + id).focus();
          }
        });
      };
    }
  }
}
function refreshJournal() {
  const ticket=view;
  const current=()=>ticket===view && location.hash==="#journal" && page==="journal" &&
    !$("#name") && !busy && !blocked && !lessonPending;
  if (!current()) return;
  transact().then(latest=>{
    if (!current() || latest.rev===state.rev) return;
    const focus=main.contains(document.activeElement)?document.activeElement.hash:null;
    state=latest;
    if(!hasContent(state.draft)) state.draft=null;
    main.innerHTML=journal();
    if(focus) (Array.from(main.querySelectorAll("a")).find(a=>a.hash===focus)||main).focus({preventScroll:true});
  }).catch(()=>{
    if(current()) statusJournalError();
  });
}
function statusJournalError() {
  if(main.querySelector("[role=alert]")) return;
  const alert=document.createElement("p");
  alert.setAttribute("role","alert");
  alert.textContent="Journal refresh failed. Reopen before editing.";
  main.prepend(alert);
}
function refreshCollection() {
  if(page==="journal") refreshJournal();
  if(page==="profile" && !busy && !blocked && !$("#personal")) render();
}
updates.onmessage=refreshCollection;
window.addEventListener("pageshow",e=>{if(e.persisted) refreshCollection();});
document.addEventListener("visibilitychange",refreshCollection);
window.addEventListener("beforeunload", event => {
  if (busy || blocked) {
    event.preventDefault();
    event.returnValue = true;
  }
});
window.addEventListener("hashchange", () => {
  if ((busy || blocked) && !lessonPending) return;
  render();
});
function openProfile() {
  const request = indexedDB.open("terra-field-alpha-p0a",1);
  request.onupgradeneeded = () => request.result.createObjectStore("profile");
  request.onerror = () => fail(request.error,openProfile);
  request.onsuccess = async () => {
    db = request.result;
    db.onversionchange = () => db.close();
    try {
      state = await transact();
      // Ignore legacy empty placeholders without writing during startup.
      if (!hasContent(state.draft)) state.draft = null;
      render();
    } catch (error) {
      fail(error,openProfile);
    }
  };
}
async function start() {
  if(typeof releases!=="undefined") await Guide.activate(releases[0]);
  try { openProfile(); } catch (error) { fail(error,()=>location.reload()); }
}
start();
