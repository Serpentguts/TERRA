"use strict";
// Authored teaching fixtures only. Digests pin canonical JSON, never remote content.
const Guide = (() => {
  let index = [], credit = "Guide unavailable · Manual or unknown only";
  const normalize = s => s.normalize("NFD").replace(/\p{M}/gu,"").trim().replace(/\s+/g," ").toLowerCase();
  const compare = (a,b) => a < b ? -1 : a > b ? 1 : 0;
  function build(data) {
    const rows = new Map();
    for (const row of data.rows) {
      if (!row.id || !row.scientific || rows.has(row.id)) throw Error();
      rows.set(row.id,row);
    }
    for (const alias of data.aliases) if (!rows.has(alias.id) || !alias.name) throw Error();
    return data.rows.map(row => {
      const lineage = [], seen = new Set([row.id]);
      for (let id=row.parent; id; id=rows.get(id).parent) {
        if (!rows.has(id) || seen.has(id)) throw Error();
        seen.add(id);
        lineage.unshift(rows.get(id).scientific);
      }
      const synonyms = data.aliases.filter(a=>a.id===row.id).map(a=>a.name);
      return {...row,lineage,synonyms,release:data.version,namespace:data.namespace};
    });
  }
  async function activate(input) {
    try {
      const data = structuredClone(input);
      const next = build(data);
      const bytes = new TextEncoder().encode(JSON.stringify(data));
      const digest = await crypto.subtle.digest("SHA-256",bytes);
      const hex = Array.from(new Uint8Array(digest),n=>n.toString(16).padStart(2,"0")).join("");
      if (!Object.hasOwn(checksums,data.version) || checksums[data.version]!==hex) return false;
      index=next;
      credit=data.attribution+" · "+data.version;
      return true;
    } catch { return false; }
  }
  function search(text) {
    const q=normalize(text);
    if (!q) return [];
    const matches=[];
    for (const row of index) {
      let best;
      [row.scientific,row.common,...row.synonyms].forEach((matched,i)=>{
        if (!matched) return;
        const key=normalize(matched);
        if (!key.includes(q)) return;
        const score=(key===q?0:key.startsWith(q)?3:6)+Math.min(i,2);
        if (!best || score<best.score) best={...row,matched,kind:i===0?"Scientific":i===1?"Common":"Synonym",score};
      });
      if (best) matches.push(best);
    }
    return structuredClone(matches.sort((a,b)=>a.score-b.score || compare(a.scientific,b.scientific) || compare(a.id,b.id)));
  }
  return {activate,search,get credit(){return credit;}};
})();

function eventsOf(entry) {
  if (entry.events) return entry.events;
  // Convert on the first successful edit. Reading alone never rewrites P0a.
  return [...entry.history].reverse().concat(entry.name).map((label,i)=>({
    id:entry.id+"/"+i, observation:entry.id, sequence:i+1, prior:i?entry.id+"/"+(i-1):null,
    time:null, source:null, label, status:label?"Tentative":"Unknown"
  }));
}
function proposal(entry,label,concept,reason) {
  const events=eventsOf(entry);
  return {id:crypto.randomUUID(),observation:entry.id,sequence:events.length+1,
    expectedRevision:state.rev,prior:events.at(-1)?.id || null,time:Date.now(),
    source:concept?"Local guide":"Manual",status:label?"Tentative":"Unknown",
    label,reason,concept};
}
function identityEditor(entry) {
  return `<h2>Propose a name</h2><small>${safe(Guide.credit)} · Never verified by selection</small>
    <label for="name">Tentative identification</label>
    <input id="name" maxlength="80" autocomplete="off" spellcheck="false" role="combobox"
      aria-autocomplete="list" aria-expanded="false" aria-controls="matches"
      value="${safe(entry.name)}" placeholder="Try Moon cap or Spiral fern" aria-describedby="matchStatus">
    <small id="matchStatus" role="status">${entry.name?"Tentative":"Unknown"} · Search or type your own guess.</small>
    <div role="listbox" aria-label="Local matches" id="matches" hidden></div>
    <div id="preview" hidden></div>
    <label for="reason">What helped you decide?</label>
    <textarea id="reason" maxlength="160" rows="2" placeholder="Optional · Describe a clue or uncertainty"></textarea>
    <button id="identify" class="primary">${entry.name?"Save tentative ID":"Save as unknown"}</button>
    <div class="pair"><button id="unknown">Set unknown</button><button id="cancel">Cancel</button></div>
    <h2>Identification history</h2><small>Previous labels · Oldest first</small>
    <ol class="timeline">${eventsOf(entry).map(ev=>`<li><strong>${safe(ev.label||"Unknown")}</strong>
      <small>${safe(ev.status)} · ${ev.time?date(ev.time):"Date unknown"} · ${safe(ev.source||"Source unknown")}</small>
      ${ev.concept?describe(ev.concept):""}${ev.reason?`<p>${safe(ev.reason)}</p>`:""}</li>`).join("")}</ol>`;
}
function describe(item) {
  return `<strong>${safe(item.matched)} · ${item.kind}</strong><em>${safe(item.scientific)}</em>
    <small>${safe([...item.lineage,item.rank||"Rank unspecified",item.release].join(" › "))}</small>`;
}
function bindIdentity(entry) {
  const input=$("#name"), list=$("#matches"), status=$("#matchStatus"), preview=$("#preview");
  let selected=eventsOf(entry).at(-1)?.concept || null, results=[], active=-1;
  function close() {
    list.hidden=true;
    input.setAttribute("aria-expanded","false");
    input.removeAttribute("aria-activedescendant");
    active=-1;
  }
  function choose(i) {
    selected=results[i];
    input.value=selected.scientific;
    $("#identify").textContent="Save tentative ID";
    preview.innerHTML=describe(selected);
    preview.hidden=false;
    input.focus({preventScroll:true});
    status.textContent="Preview only · Save to record this proposal.";
    close();
  }
  function search() {
    close();
    results=Guide.search(input.value);
    status.textContent=results.length?results.length+" local matches · Choose or keep your own text":
      input.value.trim()?"Not in this local guide · Manual proposal available":"Unknown";
    list.innerHTML=results.map((row,i)=>`<div role="option" id="taxon-${i}" aria-selected="false">${describe(row)}</div>`).join("");
    list.hidden=!results.length;
    input.setAttribute("aria-expanded",String(!list.hidden));
    if (!list.hidden && input.getBoundingClientRect().top>innerHeight*0.45) {
      input.scrollIntoView({block:"start"});
    }
    Array.from(list.children).forEach((el,i)=>{
      el.onmousedown=e=>e.preventDefault();
      el.onclick=()=>choose(i);
    });
  }
  input.oninput=()=>{
    selected=null;
    preview.hidden=true;
    $("#identify").textContent=input.value.trim()?"Save tentative ID":"Save as unknown";
    search();
  };
  input.onkeydown=e=>{
    if(e.isComposing) return;
    if(e.key==="Escape" || e.key==="Tab") return close();
    if(e.key==="Enter" && active>=0) return choose(active);
    if(!["ArrowUp","ArrowDown"].includes(e.key)) return;
    e.preventDefault();
    if(list.hidden) search();
    if(!results.length) return;
    active=e.key==="ArrowDown"?(active+1)%results.length:active<=0?results.length-1:active-1;
    Array.from(list.children).forEach((el,i)=>el.setAttribute("aria-selected",String(i===active)));
    input.setAttribute("aria-activedescendant",list.children[active].id);
    list.children[active].scrollIntoView({block:"nearest"});
  };
  $("#unknown").onclick=()=>{input.value="";input.oninput();input.focus();};
  $("#cancel").onclick=()=>location.hash="journal";
  $("#identify").onclick=()=>{
    const name=input.value.trim(), reason=$("#reason").value.trim();
    if(name===entry.name && !reason && !selected){location.hash="journal";return;}
    const event=proposal(entry,name,selected,reason);
    const updated={...entry,name,history:[entry.name,...entry.history],events:[...eventsOf(entry),event],active:event.id};
    commit({...state,entries:state.entries.map(e=>e.id===entry.id?updated:e)},"journal",event);
  };
}
