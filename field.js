"use strict";

// Field sessions: start a session, add photos as you go (straight from the phone's camera), and the
// TERRA agent works through them in the background when explicitly permitted: plant ID with
// Pl@ntNet, species info from GBIF, iNaturalist and Wikipedia, and nearby observations. Each photo becomes a
// DRAFT in the agent inbox. Nothing reaches your journal until you approve it; you can edit or
// delete any draft. The agent also asks questions to help you write your OWN notes. Posting to
// iNaturalist sends only your words (machine-written text isn't allowed there); for now it's a
// preview until TERRA is registered as an iNaturalist app (see INAT_LIVE).
// Drafts and photos live in this browser (IndexedDB) and survive going offline; the agent picks
// up again when you're back online.
const TerraField = (() => {
  const DB = "terra-field", INAT_KEY = "terra.inat.v1", TOKEN_LIFE = 24 * 3600 * 1000;
  // Real posting needs TERRA registered as an iNaturalist app (planned for the app release). Until
  // then the post buttons open a preview of exactly what would be sent. Tests can set this UI flag
  // before the script loads. The server has an independent, default-off publication gate; a UI flag
  // alone cannot enable external posting.
  const INAT_LIVE = typeof window !== "undefined" && window.TERRA_INAT_LIVE === true;
  const locationRules = typeof module !== "undefined" && module.exports ? require("./local-data.js") : TerraData;
  const GROUP_LABEL = { plant: "Plant", fungus: "Mushroom", reptile: "Reptile", insect: "Insect", fish: "Fish", microorganism: "Microorganism", mammal: "Mammal", bird: "Bird", other: "Other" };
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const pct = n => `${Math.round(n * 100)}%`;
  const round1 = n => Math.round(n * 10) / 10;
  // Missing consent and privacy on inherited drafts must never grant permission.
  const privacyOf = d => ["approximate", "exact", "hidden"].includes(d.privacy) ? d.privacy : "hidden";
  const canAnalyze = d => d.analysisConsent === true;
  const canLookup = d => d.nearbyConsent === true && privacyOf(d) !== "hidden" && Boolean(d.location);
  const reviewView = d => ({ ...d, privacy: privacyOf(d), location: privacyOf(d) === "hidden" ? null : d.location, nearby: canLookup(d) ? d.nearby : null });
  const reviewWriteUp = d => {
    const view = reviewView(d);
    return view.nearby === d.nearby && privacyOf(d) !== "hidden" ? d.writeUp : compose(view);
  };

  // ---------- pure helpers (tested in node) ----------
  // The busiest stretch of the year from a 12-month histogram, e.g. "March to May".
  function season(months) {
    if (!Array.isArray(months) || months.length !== 12) return null;
    const total = months.reduce((a, b) => a + b, 0);
    if (total < 5) return null;
    let best = { start: 0, len: 1, sum: -1 };
    for (let len = 1; len <= 4; len++) for (let start = 0; start < 12; start++) {
      let sum = 0; for (let k = 0; k < len; k++) sum += months[(start + k) % 12];
      if (sum >= total * 0.6 && (best.sum < 0 || len < best.len)) best = { start, len, sum };
    }
    if (best.sum < 0) return null;
    const a = MONTHS[best.start], b = MONTHS[(best.start + best.len - 1) % 12];
    return best.len === 1 ? a : `${a} to ${b}`;
  }
  // The agent's write-up: built only from the sources it consulted, with honest uncertainty.
  function compose(d) {
    const lines = [], sources = new Set();
    const pick = d.guesses?.[d.chosen ?? 0], sp = d.species, near = d.nearby;
    const common = pick?.commonName || sp?.inat?.commonName, sci = sp?.gbif?.canonicalName || pick?.scientificName;
    if (pick) {
      sources.add(pick.source === "plantnet" ? "Pl@ntNet" : pick.source === "inat" ? "iNaturalist" : pick.source === "gbif" && pick.gbifKey ? "GBIF" : "Observer");
      lines.push(`Best guess: ${common ? `${common} (${sci})` : sci}${typeof pick.score === "number" ? `, ${pct(pick.score)} match from Pl@ntNet` : ""}.`);
      const others = (d.guesses ?? []).filter((_, i) => i !== (d.chosen ?? 0)).slice(0, 2);
      if (others.length) lines.push(`Also possible: ${others.map(o => `${o.commonName || o.scientificName}${typeof o.score === "number" ? ` (${pct(o.score)})` : ""}`).join(", ")}.`);
    } else if (d.analysisConsent === false) lines.push("External photo analysis is off. Enter a name from your own observations.");
    else lines.push(d.group && d.group !== "plant"
      ? `No photo ID for ${GROUP_LABEL[d.group]?.toLowerCase() ?? "this group"} yet. Pick a name from what's common nearby, or type your own.`
      : "No confident photo match. Try a closer, sharper photo of one leaf or flower, or type a name.");
    if (sp?.gbif) { sources.add("GBIF"); const g = sp.gbif; const tax = [g.family && `family ${g.family}`, g.order && `order ${g.order}`].filter(Boolean).join(", "); if (tax) lines.push(`Taxonomy: ${tax}.`); }
    if (sp?.inat?.conservation) { sources.add("iNaturalist"); lines.push(`Conservation status: ${sp.inat.conservation}.`); }
    if (near?.species && Number.isInteger(near.species.nearby)) {
      sources.add("iNaturalist");
      const when = season(near.species.months);
      lines.push(near.species.nearby
        ? `Near here: ${near.species.nearby.toLocaleString("en")} iNaturalist observation${near.species.nearby === 1 ? "" : "s"} within ${near.radiusKm} km${when ? `, mostly ${when}` : ""}.`
        : `Near here: no iNaturalist observations within ${near.radiusKm} km. It may be unusual here, or the ID may be off: worth a second look.`);
    }
    if (near?.common?.length) { sources.add("iNaturalist"); lines.push(`Commonly seen nearby${d.group ? ` (${GROUP_LABEL[d.group]?.toLowerCase()})` : ""}: ${near.common.slice(0, 5).map(c => c.commonName || c.name).join(", ")}.`); }
    if (sp?.wikipedia?.extract) { sources.add("Wikipedia"); lines.push(sp.wikipedia.extract.split(/(?<=\.)\s/)[0]); }
    if (d.privacy === "hidden") lines.push("Location is private.");
    else if (!d.location) lines.push("No location: the photo had no GPS and the device location wasn't available. Add one before posting.");
    lines.push("This is a draft from the TERRA agent. Check it against what you saw.");
    return { summary: lines.join("\n").slice(0, 4000), sources: [...sources] };
  }
  // A journal record from an approved draft. Location follows the privacy you chose.
  function toRecord(d, { id, name, group, notes, privacy, today, GEO, GEO_CELL = 0.1 }) {
    const date = (d.capturedAt ?? today).slice(0, 10) <= today ? (d.capturedAt ?? today).slice(0, 10) : today;
    let location;
    if (privacy === "hidden" || !d.location) location = { version: 1, space: GEO, kind: "withheld" };
    else if (privacy === "exact") location = { version: 1, space: GEO, kind: "point", x: Math.round(d.location.lon * 1e5) / 1e5, y: Math.round(d.location.lat * 1e5) / 1e5 };
    else {
      const snap = (v, lo, hi) => Math.min(hi, Math.max(lo, round1(Math.floor(v / GEO_CELL) * GEO_CELL - GEO_CELL)));
      const x1 = snap(d.location.lon, -180, 179.7), y1 = snap(d.location.lat, -90, 89.7);
      location = { version: 1, space: GEO, kind: "region", x1, y1, x2: round1(x1 + 3 * GEO_CELL), y2: round1(y1 + 3 * GEO_CELL) };
    }
    const effectivePrivacy = location.kind === "withheld" ? "hidden" : privacy;
    const pick = d.guesses?.[d.chosen ?? 0], g = d.species?.gbif;
    const chosenName = (name ?? "").trim() || "Unknown";
    const record = { id, type: group, name: chosenName.slice(0, 120), notes: (notes ?? "").trim().slice(0, 2000), date, privacy: effectivePrivacy, location };
    const sci = g?.canonicalName || pick?.scientificName;
    if (sci && d.nameFromAgent === chosenName) {
      record.taxon = Object.fromEntries(Object.entries({ scientificName: sci.slice(0, 200), source: pick?.source === "plantnet" ? "plantnet" : pick?.source === "inat" ? "inat" : g?.key ? "gbif" : "manual",
        gbifKey: Number.isInteger(g?.key) && g.key > 0 ? g.key : Number.isInteger(pick?.gbifKey) && pick.gbifKey > 0 ? pick.gbifKey : undefined,
        score: typeof pick?.score === "number" && pick.score >= 0 && pick.score <= 1 ? pick.score : undefined,
        rank: typeof g?.rank === "string" ? g.rank.toLowerCase().slice(0, 30) : undefined, family: (g?.family || pick?.family || "").slice(0, 60) || undefined,
        kingdom: (g?.kingdom || "").slice(0, 60) || undefined, class: (g?.class || "").slice(0, 60) || undefined }).filter(([, v]) => v !== undefined));
    }
    if (d.writeUp?.summary) record.agent = { summary: d.writeUp.summary.slice(0, 4000), sources: d.writeUp.sources.slice(0, 8) };
    return record;
  }
  // What goes to iNaturalist: your chosen name, date, location (privacy → geoprivacy), your own notes.
  function inatFields(r) {
    const f = { name: r.name, scientificName: r.taxon?.scientificName ?? null, date: r.date, privacy: r.privacy, notes: r.notes };
    const l = r.location;
    // Legacy schematic coordinates are not GPS. Reuse the journal's version, coordinate
    // and privacy checks; omit location entirely if it cannot be sent as geographic evidence.
    if (r.privacy === "hidden" || l?.space !== locationRules.GEO || !locationRules.location(l, r.privacy)) return f;
    if (l.kind === "point") Object.assign(f, { lat: l.y, lon: l.x, accuracy: 10 });
    else if (l.kind === "region") {
      const lat = (l.y1 + l.y2) / 2, lon = (l.x1 + l.x2) / 2, dy = (l.y2 - l.y1) * 111320, dx = (l.x2 - l.x1) * 111320 * Math.cos(lat * Math.PI / 180);
      Object.assign(f, { lat: Math.round(lat * 1e5) / 1e5, lon: Math.round(lon * 1e5) / 1e5, accuracy: Math.round(Math.hypot(dx, dy) / 2) });
    }
    return f;
  }
  // Questions that help YOU write your notes. The agent asks; you answer in your own words, and only
  // your answers become notes. Each prompt adds a short label line ("Count: ") for you to finish.
  // Questions come from the group, plus anything the agent noticed (rare here, out of season, a close
  // call between two guesses). At most five.
  const GROUP_PROMPTS = {
    plant: [["Flowering or fruiting?", "Flowers/fruit"], ["Growing where?", "Habitat"], ["How many?", "Count"]],
    fungus: [["Growing on what?", "Substrate"], ["Cap and gill details?", "Features"], ["Smell, bruising or spore print?", "Tests"], ["How many?", "Count"]],
    insect: [["What was it doing?", "Behaviour"], ["On what plant or surface?", "Found on"], ["Alive or dead?", "Condition"]],
    reptile: [["What was it doing?", "Behaviour"], ["Rough size?", "Size"], ["Alive or dead?", "Condition"]],
    fish: [["Where in the water?", "Habitat"], ["Rough size?", "Size"], ["How many?", "Count"]],
    bird: [["What was it doing?", "Behaviour"], ["Heard it? What did it sound like?", "Call"], ["How many?", "Count"]],
    mammal: [["What was it doing?", "Behaviour"], ["Seen, or signs (tracks, scat)?", "Evidence"], ["How many?", "Count"]],
    microorganism: [["Where did the sample come from?", "Sample"], ["Magnification and stain?", "Microscope"], ["Moving? How?", "Motility"]],
    other: [["What made you stop?", "Notes"], ["Growing where?", "Habitat"], ["How many?", "Count"]],
  };
  function notePrompts(d, now = new Date()) {
    const out = [], near = d.nearby?.species, g = d.guesses ?? [];
    const top = g[d.chosen ?? 0], next = g.find((_, i) => i !== (d.chosen ?? 0));
    const label = x => x?.commonName || x?.scientificName;
    if (top && next && typeof top.score === "number" && typeof next.score === "number" && Math.abs(top.score - next.score) < 0.15)
      out.push({ ask: `Close call between ${label(top)} and ${label(next)}. What tells them apart here?`, label: "ID features" });
    if (near && near.nearby === 0) out.push({ ask: "No records within 10 km. What makes you confident in the ID?", label: "ID notes" });
    else if (near) {
      const when = season(near.months), m = (d.capturedAt ? new Date(d.capturedAt) : now).getMonth();
      const total = (near.months ?? []).reduce((a, b) => a + b, 0);
      if (when && total >= 5 && near.months[m] / total < 0.03) out.push({ ask: `Usually seen ${when} near here. Anything unusual about this one?`, label: "Timing" });
    }
    if (!d.location && d.privacy !== "hidden") out.push({ ask: "No GPS on this photo. Where were you?", label: "Place" });
    for (const [ask, lbl] of GROUP_PROMPTS[d.group] ?? GROUP_PROMPTS.other) out.push({ ask, label: lbl });
    return out.slice(0, 5);
  }
  // Add a "Label: " line to the notes (or move to it if it's there), leaving the cursor after it.
  function addPromptLine(text, lbl) {
    const lines = text.split("\n"), at = lines.findIndex(l => l.startsWith(`${lbl}: `) || l === `${lbl}:`);
    if (at >= 0) { const before = lines.slice(0, at + 1).join("\n"); return { text, cursor: before.length }; }
    const base = text.replace(/\s+$/, ""), next = `${base ? `${base}\n` : ""}${lbl}: `;
    return { text: next, cursor: next.length };
  }
  const tokenFresh = (t, now = Date.now()) => Boolean(t && typeof t.token === "string" && t.token && Number.isFinite(t.saved) && now - t.saved < TOKEN_LIFE);

  if (typeof document === "undefined") return Object.freeze({ season, compose, toRecord, inatFields, tokenFresh, notePrompts, addPromptLine, GROUP_LABEL, INAT_LIVE });

  // ---------- storage (IndexedDB) ----------
  let dbPromise = null;
  const open = () => dbPromise ??= new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains("sessions")) db.createObjectStore("sessions", { keyPath: "id" });
      if (!db.objectStoreNames.contains("drafts")) db.createObjectStore("drafts", { keyPath: "id" }).createIndex("session", "sessionId");
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => { dbPromise = null; reject(req.error); };
  });
  const tx = async (store, mode, fn) => { const db = await open(); return new Promise((resolve, reject) => { const t = db.transaction(store, mode); const out = fn(t.objectStore(store)); t.oncomplete = () => resolve(out instanceof IDBRequest ? out.result : out); t.onerror = () => reject(t.error); t.onabort = () => reject(t.error); }); };
  const all = store => tx(store, "readonly", s => s.getAll());
  const get = (store, id) => tx(store, "readonly", s => s.get(id));
  const put = (store, value) => tx(store, "readwrite", s => { s.put(value); });
  const uid = () => typeof crypto.randomUUID === "function" ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
  const today = () => new Date().toLocaleDateString("en-CA");
  const $ = id => document.getElementById(id);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };

  // Resize to ≤1600 px (and a 360 px thumbnail): smaller files, and re-encoding drops EXIF.
  async function shrink(file, max) {
    const bitmap = await createImageBitmap(file);
    const scale = Math.min(1, max / Math.max(bitmap.width, bitmap.height));
    const c = document.createElement("canvas"); c.width = Math.max(1, Math.round(bitmap.width * scale)); c.height = Math.max(1, Math.round(bitmap.height * scale));
    c.getContext("2d").drawImage(bitmap, 0, 0, c.width, c.height); bitmap.close?.();
    return new Promise((res, rej) => c.toBlob(b => b ? res(b) : rej(Error("encode")), "image/jpeg", 0.88));
  }
  const deviceSpot = () => new Promise(resolve => {
    if (!navigator.geolocation) { resolve(null); return; }
    navigator.geolocation.getCurrentPosition(p => resolve({ lat: Math.round(p.coords.latitude * 1e5) / 1e5, lon: Math.round(p.coords.longitude * 1e5) / 1e5, accuracy: Math.round(p.coords.accuracy || 50), source: "device" }),
      () => resolve(null), { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 });
  });

  // ---------- state ----------
  let sessions = [], drafts = [], urls = new Map(), running = false, rerun = false;
  let workerDraft = null;
  const activeSession = () => sessions.find(s => !s.ended) ?? null;
  const thumbUrl = d => { if (!urls.has(d.id) && d.thumb) urls.set(d.id, URL.createObjectURL(d.thumb)); return urls.get(d.id); };
  // One writer per draft in this tab. Each cross-tab comparison and write
  // happens in the same IndexedDB transaction. Missing rows stay deleted.
  const edits = new Map();
  const revision = d => d.revision ?? 0;
  function saveDraft(d) {
    let edit = edits.get(d.id);
    if (edit?.error === "conflict") return Promise.resolve(false);
    if (edit && edit.draft !== d) {
      reportDraft(d.id, "Draft changed. Review the unsaved edits in this tab.");
      return Promise.resolve(false);
    }
    if (!edit) {
      edit = { draft: d };
      edits.set(d.id, edit);
    }
    edit.pending = true;
    if (edit.writing) return edit.writing;
    edit.writing = drainEdits(edit);
    return edit.writing;
  }
  async function drainEdits(edit) {
    const d = edit.draft;
    try {
      while (edit.pending) {
        edit.pending = false;
        const snapshot = { ...d, revision: revision(d) + 1 };
        const write = () => mutateDraft(d.id, d, (store, current) => {
          if (revision(current) !== snapshot.revision - 1) throw Error("Revision changed");
          store.put({ ...snapshot, photo: current.photo, thumb: current.thumb });
        }, false);
        if (navigator.locks) await navigator.locks.request(`terra-field:${d.id}`, write);
        else await write();
        d.revision = snapshot.revision;
      }
      edits.delete(d.id);
      if (edit.error) render();
      return true;
    } catch (error) {
      edit.error = error.message === "Draft changed" ? "conflict" : "storage";
      render();
      return false;
    } finally {
      edit.writing = null;
    }
  }
  async function flushEdits() {
    await Promise.all([...edits.values()].map(e => e.writing));
  }
  window.addEventListener("beforeunload", event => {
    if (edits.size) { event.preventDefault(); event.returnValue = true; }
  });
  function showUnsaved(d, body) {
    const edit = edits.get(d.id);
    if (!edit?.error) return;
    const conflict = edit.error === "conflict";
    const warning = el("p", "draft-status", conflict
      ? "Unsaved: this draft changed or was discarded in another tab. Copy your edits before loading the saved version."
      : "Unsaved changes. Storage failed. Keep this page open, free space and retry.");
    warning.setAttribute("role", "alert");
    const button = el("button", "secondary-button draft-retry", conflict ? "Load saved version" : "Retry save");
    button.type = "button";
    button.addEventListener("click", async () => {
      if (conflict) {
        if (!confirm("Discard these unsaved changes and load the latest inbox?")) return;
        button.focus();
        await reload(edit);
      } else if (await saveDraft(d)) {
        await reload();
        if (d.status === "queued") run();
      }
    });
    body.prepend(warning, button);
    for (const control of body.querySelectorAll("button:not(.draft-retry), .draft-group")) control.disabled = true;
  }

  let reloadSequence = 0, appliedSequence = 0;
  async function reload(resolveConflict = null) {
    const sequence = ++reloadSequence;
    const pending = workerDraft;
    try {
      const snapshot = await Promise.all([all("sessions"), all("drafts")]);
      // A slower read must not undo a newer render after worker completion.
      if (sequence < appliedSequence) return;
      // Keep the local copy if reading the saved version fails.
      if (resolveConflict && edits.get(resolveConflict.draft.id) === resolveConflict)
        edits.delete(resolveConflict.draft.id);
      const local = new Map(drafts.map(d => [d.id, d]));
      [sessions, drafts] = snapshot;
      // A focused editor belongs to the revision it displayed. Keep a conflicting
      // version in this tab only, never graft its text onto a newer revision.
      const focus = document.activeElement;
      const id = focus?.closest(".draft-card")?.dataset.draft;
      const prior = local.get(id), latest = drafts.find(d => d.id === id);
      if (prior && !edits.has(id) && focus.matches(".draft-name, .draft-notes") &&
          (!latest || revision(prior) < revision(latest) ||
           (revision(prior) === revision(latest) && draftState(prior) !== draftState(latest)))) {
        const draft = { ...prior };
        if (focus.matches(".draft-name")) draft.typedName = focus.value;
        else draft.notes = focus.value;
        edits.set(id, { draft, error: "conflict" });
      }
      // A read started before a successful edit may complete afterwards.
      for (const edit of edits.values()) {
        if (!drafts.some(d => d.id === edit.draft.id)) drafts.push(edit.draft);
      }
      drafts = drafts.map(d => edits.get(d.id)?.draft ?? (local.has(d.id) && revision(local.get(d.id)) > revision(d) ? local.get(d.id) : d));
      // Both initial and retry work can commit while the read is in flight.
      drafts = drafts.map(d => d.id === workerDraft?.id ? workerDraft :
        d.id === pending?.id && (d.status === "queued" || d.status === "waiting") ? pending : d);
    }
    catch {
      if (sequence < appliedSequence) return;
      $("field-status").textContent = "Field sessions need browser storage (IndexedDB), which is blocked here."; sessions = []; drafts = [...edits.values()].map(edit => edit.draft);
    }
    appliedSequence = sequence;
    drafts.sort((a, b) => (a.capturedAt ?? a.added).localeCompare(b.capturedAt ?? b.added));
    render();
  }

  // ---------- adding photos ----------
  async function addPhotos(files) {
    const active = activeSession();
    if (!active) return;
    // One selection shares the settings in effect before any file or location awaits.
    const session = { ...active };
    const list = [...files].filter(f => /^image\//.test(f.type)).slice(0, 30);
    if (!list.length) return;
    $("field-status").textContent = `Adding ${list.length} photo${list.length === 1 ? "" : "s"}…`;
    let device = null, askedDevice = false, added = 0;
    for (const file of list) {
      let meta = {};
      try { meta = TerraExif.read(await file.slice(0, 256 * 1024).arrayBuffer()); } catch { /* No EXIF. */ }
      let location = privacyOf(session) !== "hidden" && Number.isFinite(meta.lat) && Number.isFinite(meta.lon) ? { lat: meta.lat, lon: meta.lon, accuracy: 20, source: "photo" } : null;
      if (privacyOf(session) !== "hidden" && !location && session.useDevice === true) { if (!askedDevice) { device = await deviceSpot(); askedDevice = true; } location = device; }
      try {
        const [photo, thumb] = await Promise.all([shrink(file, 1600), shrink(file, 360)]);
        const now = new Date();
        const local = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
        const taken = meta.taken && meta.taken.slice(0, 10) <= today() ? meta.taken : local;
        await tx("drafts", "readwrite", store => store.add({ revision: 0, id: uid(), sessionId: session.id, added: now.toISOString(), capturedAt: taken, location, privacy: privacyOf(session), analysisConsent: session.analysisConsent === true, nearbyConsent: session.nearbyConsent === true, group: session.group, status: "queued", photo, thumb, guesses: [], chosen: 0, species: null, nearby: null, writeUp: null, note: "" }));
        added++;
      } catch { /* Report failed capture or storage below; never claim it was added. */ }
    }
    await reload();
    $("field-status").textContent = `${added} of ${list.length} photos added to drafts.${added < list.length ? " A photo couldn't be read or stored. Keep the original and retry." : ""}`;
    run();
  }

  // ---------- the agent ----------
  async function api(path, init) {
    let res;
    try { res = await fetch(path, init); } catch { throw { code: "offline", message: "Waiting for a connection to the TERRA server." }; }
    let body = null; try { body = await res.json(); } catch { /* Not JSON. */ }
    if (!res.ok) throw { code: body?.error ?? "upstream", message: body?.message ?? "Something went wrong." };
    return body;
  }
  async function currentDraft(d) {
    const stored = await get("drafts", d.id);
    return stored && revision(stored) === revision(d) && stored.saveAttempt?.token === d.saveAttempt?.token &&
      privacyOf(stored) === privacyOf(d) && canAnalyze(stored) === canAnalyze(d) && canLookup(stored) === canLookup(d);
  }
  async function work(d) {
    if (!await currentDraft(d)) throw Error("Draft changed");
    const notes = [];
    d.guesses = []; d.species = null; d.nearby = null;
    d.analysisConsent = canAnalyze(d); d.nearbyConsent = d.nearbyConsent === true;
    if (canAnalyze(d) && d.group === "plant") {
      try {
        const form = new FormData(); form.append("image", d.photo, "photo.jpg"); form.append("organ", "auto");
        const r = await api("/api/identify", { method: "POST", body: form });
        d.guesses = (r.results ?? []).slice(0, 5).map(x => ({ scientificName: x.scientificName, commonName: x.commonNames?.[0] ?? "", family: x.family, score: x.score, gbifKey: x.gbifKey, source: "plantnet" }));
      } catch (e) { if (e.code === "offline") throw e; notes.push(e.message); }
    }
    const pick = d.guesses[0];
    if (pick) { try { d.species = await api(`/api/species?name=${encodeURIComponent(pick.scientificName)}`); } catch (e) { if (e.code === "offline") throw e; } }
    if (canLookup(d) && await currentDraft(d)) {
      const q = new URLSearchParams({ lat: round1(d.location.lat), lon: round1(d.location.lon), group: d.group, ...(pick ? { name: pick.scientificName } : {}) });
      try { d.nearby = await api(`/api/nearby?${q}`); } catch (e) { if (e.code === "offline") throw e; notes.push("Nearby records unavailable right now."); }
    }
    if (pick) d.nameFromAgent = titleCase(pick.commonName || d.species?.inat?.commonName || pick.scientificName);
    d.writeUp = compose(reviewView(d));
    if (notes.length) d.writeUp.summary = `${notes.join(" ")}\n${d.writeUp.summary}`;
    d.status = "ready";
  }
  const titleCase = s => String(s ?? "").replace(/\b\w/g, c => c.toUpperCase()).slice(0, 120);
  async function run() {
    if (running) { rerun = true; return; }
    running = true;
    rerun = false;
    try {
      for (;;) {
        const d = drafts.find(x => !edits.has(x.id) && (x.status === "queued" || x.status === "waiting"));
        if (!d) break;
        workerDraft = d;
        d.status = "working"; render();
        try { await work(d); }
        catch (e) {
          d.status = "waiting"; d.error = e.message;
          await saveDraft(d);
          workerDraft = null;
          await reload();
          break;
        }
        d.error = null;
        await saveDraft(d);
        workerDraft = null;
        await reload();
      }
    } finally {
      workerDraft = null;
      running = false;
      if (rerun) queueMicrotask(run);
    }
  }
  // Choosing another guess (or a nearby species) re-gathers info for it.
  async function choose(d, i, name) {
    if (edits.get(d.id)?.writing) await edits.get(d.id).writing;
    if (edits.has(d.id)) return;
    if (!await currentDraft(d).catch(() => false)) { await reload(); return; }
    if (name) d.guesses = [...d.guesses, { scientificName: name, commonName: "", source: "inat" }], i = d.guesses.length - 1;
    d.chosen = i; delete d.typedName; d.species = null;
    const pick = d.guesses[i];
    d.status = "working"; render();
    try {
      d.species = canAnalyze(d) ? await api(`/api/species?name=${encodeURIComponent(pick.scientificName)}`) : null;
      if (canLookup(d) && await currentDraft(d)) d.nearby = await api(`/api/nearby?${new URLSearchParams({ lat: round1(d.location.lat), lon: round1(d.location.lon), group: d.group, name: pick.scientificName })}`);
    } catch { /* Keep what we have. */ }
    d.nameFromAgent = titleCase(pick.commonName || d.species?.inat?.commonName || pick.scientificName);
    d.writeUp = compose(reviewView(d)); d.status = "ready";
    await saveDraft(d); await reload();
  }

  // ---------- review ----------
  const approving = new Set();
  const cardFor = id => document.querySelector(`.draft-card[data-draft="${CSS.escape(id)}"]`);
  const reportDraft = (id, message) => {
    const status = cardFor(id)?.querySelector(".draft-status");
    if (status) status.textContent = message;
    else $("field-status").textContent = message;
  };
  // Serialize approval, full-form save and discard for one draft, including across
  // cooperating tabs on secure origins. All journal checks are fresh, not cached.
  async function withDraftOperation(id, task, busy = () => reportDraft(id, "This draft is busy in another save or tab.")) {
    if (approving.has(id)) { busy(); return false; }
    await edits.get(id)?.writing;
    if (edits.has(id)) return false;
    if (approving.has(id)) { busy(); return false; }
    approving.add(id);
    const controls = [...(cardFor(id)?.querySelectorAll("button, input, select, textarea") ?? [])];
    const disabled = controls.map(c => c.disabled);
    controls.forEach(c => c.disabled = true);
    try {
      if (navigator.locks) return await navigator.locks.request(`terra-field:${id}`, { ifAvailable: true }, lock => {
        if (!lock) { busy(); return false; }
        return task();
      });
      return await task();
    } finally {
      approving.delete(id);
      controls.forEach((c, i) => c.disabled = disabled[i]);
      const current = cardFor(id);
      if (current && !edits.has(id) && !controls.some(c => current.contains(c))) {
        for (const control of current.querySelectorAll("button, input, select, textarea"))
          control.disabled = control.classList.contains("draft-privacy") && !drafts.find(d => d.id === id)?.location;
      }
    }
  }
  const assertUnreferenced = id => {
    if (TerraJournal.fieldRecord(id)) throw Error("A journal record already references this evidence");
  };
  // Capture the source draft separately from the form record. A later inbox edit
  // must never be consumed by cleanup of an earlier, already-committed form save.
  const draftState = d => JSON.stringify({
    group: d.group, privacy: d.privacy, location: d.location, capturedAt: d.capturedAt,
    typedName: d.typedName, notes: d.notes, status: d.status, chosen: d.chosen,
    nameFromAgent: d.nameFromAgent, guesses: d.guesses, species: d.species, nearby: d.nearby,
    writeUp: d.writeUp, analysisConsent: d.analysisConsent, nearbyConsent: d.nearbyConsent,
    photoBytes: d.photo?.size, thumbBytes: d.thumb?.size
  });
  async function mutateDraft(id, expected, mutate, compareContents = true) {
    const db = await open();
    return new Promise((resolve, reject) => {
      const t = db.transaction("drafts", "readwrite"), store = t.objectStore("drafts");
      let failure;
      const req = store.get(id);
      req.onsuccess = () => {
        try {
          const current = req.result;
          if (!current || revision(current) !== revision(expected) || (compareContents && draftState(current) !== draftState(expected)) ||
              current.saveAttempt?.token !== expected.saveAttempt?.token) throw Error("Draft changed");
          mutate(store, current);
        } catch (error) { failure = error; t.abort(); }
      };
      t.oncomplete = resolve;
      t.onerror = t.onabort = () => reject(failure ?? t.error ?? Error("Draft write interrupted or changed"));
    });
  }
  // A receipt is written before either store is committed. It identifies the exact
  // normalized journal record and a single field photo write, not just a shared ID.
  const sourceVersion = d => JSON.stringify([revision(d), draftState(d)]);
  const receiptMatches = d => d.saveAttempt?.source === draftState(d) &&
    (d.saveAttempt.revision === undefined || d.saveAttempt.revision === revision(d));
  function matchesCard(d, card) {
    return card?.isConnected && card.querySelector(".draft-notes")?.value === (d.notes ?? "") &&
      card.querySelector(".draft-name")?.value === (d.typedName ?? d.nameFromAgent ?? "") &&
      card.querySelector(".draft-group")?.value === d.group &&
      card.querySelector(".draft-privacy")?.value === (d.location ? privacyOf(d) : "hidden");
  }
  async function verifiedReceipt(d, record) {
    const a = d?.saveAttempt;
    if (!a || typeof a.token !== "string" || !a.token || a.record?.id !== d.id || !record ||
        !TerraJournal.sameFieldRecord(a.record, record) || !receiptMatches(d)) return false;
    const rows = await TerraPhotos.forObservation(d.id);
    return rows.length === 1 && rows[0].id === `${d.id}:0` && rows[0].index === 0 &&
      rows[0].fieldAttempt === a.token && rows[0].full instanceof Blob && rows[0].full.size > 0 &&
      rows[0].thumb instanceof Blob && rows[0].thumb.size > 0;
  }
  async function stageField(record, files, expected) {
    const d = await get("drafts", record.id);
    if (!d || files.length !== 1) throw Error("Field evidence is missing");
    if (edits.has(d.id)) throw Error("Unsaved changes");
    if (expected ? sourceVersion(expected) !== sourceVersion(d) || expected.saveAttempt?.token !== d.saveAttempt?.token :
        editing !== d.id || editingSource !== sourceVersion(d)) throw Error("The inbox draft changed; review the latest draft before saving");
    const existing = TerraJournal.fieldRecord(record.id);
    if (existing) {
      if (TerraJournal.sameFieldRecord(existing, record) && await verifiedReceipt(d, existing)) return d;
      throw Error("Existing journal record or photo differs; review it before retrying");
    }
    const attempt = { token: uid(), record: TerraData.pick(record), revision: revision(d), source: draftState(d) };
    await mutateDraft(d.id, d, (store, current) => store.put({ ...current, saveAttempt: attempt }));
    const inMemory = drafts.find(x => x.id === d.id);
    if (inMemory) inMemory.saveAttempt = attempt;
    const count = await TerraPhotos.save(d.id, files, { attempt: attempt.token, check: () => assertUnreferenced(d.id) });
    if (count !== 1) throw Error("No photo saved");
    const updated = await get("drafts", d.id);
    if (!updated || updated.saveAttempt?.token !== attempt.token || !receiptMatches(updated))
      throw Error("Draft changed during photo storage");
    return updated;
  }
  async function commitField(staged, record, unchanged) {
    if (!await verifiedReceipt(staged, record)) return false;
    let saved = false;
    // No await between checking the live revision and writing the journal.
    // Other draft writers must wait until this transaction finishes.
    await mutateDraft(staged.id, staged, (_store, current) => {
      if (!edits.has(current.id) && receiptMatches(current) && unchanged())
        saved = TerraJournal.saveField(record);
    });
    return saved;
  }
  async function dropDraft(id, expected, check = () => {}) {
    await mutateDraft(id, expected, store => { check(); store.delete(id); });
    if (editing === id) { editing = null; editingSource = null; }
    if (urls.has(id)) { URL.revokeObjectURL(urls.get(id)); urls.delete(id); }
    await reload();
  }
  // Cleanup-only: confirm the receipt, the exact journal record, and the tagged
  // persisted photo. Never rewrite photos, records, or post again in recovery.
  async function finishSavedDraft(id, expected) {
    const d = await get("drafts", id);
    if (!d) return true;
    if (expected && (sourceVersion(d) !== sourceVersion(expected) ||
        d.saveAttempt?.token !== expected.saveAttempt?.token)) throw Error("Draft changed before cleanup");
    const current = TerraJournal.fieldRecord(id);
    if (!await verifiedReceipt(d, current) || !TerraJournal.sameFieldRecord(current, TerraJournal.fieldRecord(id)))
      throw Error("Saved evidence could not be verified");
    await dropDraft(id, d, () => {
      if (edits.has(id) || !TerraJournal.sameFieldRecord(current, TerraJournal.fieldRecord(id))) throw Error("Journal or draft changed");
    });
    return true;
  }
  async function approve(d, card, { post = false } = {}) {
    if (d.status !== "ready") return false;
    if (editing === d.id) { reportDraft(d.id, "Finish saving in the Record form, or remove its preview to cancel that edit."); return false; }
    return withDraftOperation(d.id, async () => {
      try {
        const stored = await get("drafts", d.id);
        if (!stored) { await reload(); return false; }
        const existing = TerraJournal.fieldRecord(d.id);
        if (existing) {
          // A valid newer receipt does not authorize a stale tab to consume it.
          if (sourceVersion(stored) !== sourceVersion(d) ||
              stored.saveAttempt?.token !== d.saveAttempt?.token) {
            await reload();
            reportDraft(d.id, "Draft changed in another tab. Review the latest version before cleanup.");
            return false;
          }
          if (!await verifiedReceipt(stored, existing)) { reportDraft(d.id, "A journal record with this draft ID already differs, or its evidence cannot be verified. Draft kept; review the journal."); return false; }
          try { await finishSavedDraft(d.id, stored); }
          catch { await reload(); reportDraft(d.id, "Journal and photo saved, but draft cleanup failed. Retry to finish without a second record."); return false; }
          TerraScreens.toast("Saved evidence verified; inbox cleanup complete.", { href: "#journal", label: "View" });
          return true;
        }
        // A refresh may rebuild the inbox while this operation awaits storage.
        // Compare the live controls to the original source, never to a newer draft.
        const liveCard = cardFor(d.id);
        if (sourceVersion(stored) !== sourceVersion(d) || !matchesCard(d, liveCard)) {
          if (!edits.has(d.id) && card?.querySelector(".draft-notes")) {
            const draft = { ...d, notes: card.querySelector(".draft-notes").value,
              typedName: card.querySelector(".draft-name").value };
            edits.set(d.id, { draft, error: "conflict" });
          }
          await reload();
          return false;
        }
        const name = liveCard.querySelector(".draft-name").value, group = liveCard.querySelector(".draft-group").value;
        const notes = liveCard.querySelector(".draft-notes").value, privacy = privacyOf(d);
        const record = toRecord({ ...d, writeUp: reviewWriteUp(d) }, { id: d.id, name, group, notes, privacy, today: today(), GEO: TerraData.GEO, GEO_CELL: TerraData.GEO_CELL });
        if (!TerraJournal.canSaveField(record)) { reportDraft(d.id, "Journal storage is unavailable. Draft kept; review the journal."); return false; }
        let staged;
        try { staged = await stageField(record, [new File([stored.photo], "photo.jpg", { type: "image/jpeg" })], stored); }
        catch { reportDraft(d.id, "Photo couldn't be stored. The draft and its photo are kept. Retry approval."); return false; }
        const newer = await get("drafts", d.id);
        if (!newer || !TerraJournal.sameFieldRecord(newer.saveAttempt?.record, record) ||
            sourceVersion(newer) !== sourceVersion(stored) || !receiptMatches(newer) ||
            !matchesCard(stored, cardFor(d.id))) {
          reportDraft(d.id, "The draft changed during photo storage. Newer edits are kept; review and retry.");
          return false;
        }
        if (!await commitField(staged, record, () => matchesCard(stored, cardFor(d.id)))) { reportDraft(d.id, "Couldn't save to your journal. The draft and its photo are kept. Retry approval."); return false; }
        try { await finishSavedDraft(d.id, staged); }
        catch { await reload(); reportDraft(d.id, "Journal and photo saved, but draft cleanup failed. Retry to finish without a second record."); return false; }
        TerraScreens.toast(`Added “${record.name}” to your journal.`, { href: "#journal", label: "View" });
        if (post) await postToInat(record);
        return true;
      } catch {
        reportDraft(d.id, "Couldn't verify or access saved evidence. The draft is kept.");
        return false;
      }
    });
  }
  async function remove(d) {
    if (editing === d.id) { reportDraft(d.id, "Remove the Record form preview to cancel that edit first."); return; }
    await withDraftOperation(d.id, async () => {
      try {
        const stored = await get("drafts", d.id);
        if (!stored) { await reload(); return; }
        if (revision(stored) !== revision(d) || stored.saveAttempt?.token !== d.saveAttempt?.token) {
          reportDraft(d.id, "Draft changed in another tab. Reload before discarding.");
          return;
        }
        // Including records in Trash. A referenced photo is never deleted by a draft discard.
        if (!TerraJournal.fieldRecord(d.id)) {
          await TerraPhotos.discardFieldStage(d.id, stored.photo, () => assertUnreferenced(d.id));
        }
        await dropDraft(d.id, stored);
      } catch { reportDraft(d.id, "Couldn't safely discard staged evidence. Draft kept; retry or review the journal."); }
    });
  }
  // Hand a draft to the full Record form for detailed edits; it leaves the inbox when saved.
  let editing = null, editingSource = null, transferring = false;
  async function editInForm(d, card) {
    const before = fieldFormSnapshot(), priorPhoto = previewFile;
    await edits.get(d.id)?.writing;
    if (approving.has(d.id) || edits.has(d.id)) return;
    if (!await currentDraft(d).catch(() => false)) {
      reportDraft(d.id, "Draft changed or unavailable. Reload before editing.");
      return;
    }
    if (fieldFormSnapshot() !== before || priorPhoto !== previewFile || !matchesCard(d, card) || edits.has(d.id)) {
      reportDraft(d.id, "The form or draft changed. Review it before retrying.");
      return;
    }
    editing = d.id;
    editingSource = sourceVersion(d);
    transferring = true;
    if (typeof TerraAgent !== "undefined") TerraAgent.reset();
    const group = card.querySelector(".draft-group").value, privacy = card.querySelector(".draft-privacy").value;
    $("organism-choice").value = GROUP_LABEL[group]; $("organism-choice").dispatchEvent(new Event("input", { bubbles: true }));
    $("name").value = card.querySelector(".draft-name").value;
    $("date").value = (d.capturedAt ?? today()).slice(0, 10); $("date").dispatchEvent(new Event("input", { bubbles: true }));
    $("notes").value = card.querySelector(".draft-notes").value;
    const p = d.location ? privacyOf(d) : "hidden";
    TerraMaps.resetObservation();
    $("project-observation").value = "";
    $("privacy").value = p; $("privacy").dispatchEvent(new Event("change", { bubbles: true }));
    if (d.location && p !== "hidden") {
      const r = toRecord(d, { id: "x", name: "x", group, notes: "", privacy: p, today: today(), GEO: TerraData.GEO, GEO_CELL: TerraData.GEO_CELL }).location;
      try { if (r.kind === "point") TerraMaps.observation.select(r.x, r.y); else if (r.kind === "region") TerraMaps.observation.select(r.x1, r.y1, r.x2, r.y2); } catch { /* Pick on the map. */ }
    }
    const transfer = new DataTransfer(); transfer.items.add(new File([d.photo], "field-photo.jpg", { type: "image/jpeg" }));
    $("save-photos").checked = true;
    try { $("photo").files = transfer.files; $("photo").dispatchEvent(new Event("change", { bubbles: true })); }
    finally { transferring = false; }
    $("field-status").textContent = "Draft copied to the form below. It stays in the inbox until its record and photo are saved.";
    $("organism-choice").scrollIntoView({ block: "center", behavior: "smooth" });
  }
  function cancelEdit(silent = false) {
    if (!editing || transferring) return;
    editing = null;
    editingSource = null;
    if (!silent) $("field-status").textContent = "Field edit ended. The original draft is still in the inbox.";
  }
  // ---------- iNaturalist ----------
  const readToken = () => { try { const t = JSON.parse(localStorage.getItem(INAT_KEY)); return tokenFresh(t) ? t : null; } catch { return null; } };
  async function previewInat(record) {
    const f = inatFields(record), dl = $("inat-preview-fields"), dialog = $("inat-preview");
    let photos = 0;
    try { photos = Math.min(4, (await TerraPhotos.forObservation(record.id)).length); } catch { /* No photos stored. */ }
    const where = { exact: "Exact (public)", approximate: "Obscured (shown as an area, not a point)", hidden: "Private" }[f.privacy] ?? f.privacy;
    const noCoordinates = f.privacy !== "hidden" && record.location?.space === locationRules.SPACE
      ? "Schematic map (not geographic) · no coordinates"
      : `${where} · no coordinates`;
    const rows = [["Name", f.name], ["Scientific name", f.scientificName || "None (stays a name guess)"], ["Date observed", f.date],
      ["Location", f.lat != null ? `${where} · ${f.lat.toFixed(3)}, ${f.lon.toFixed(3)} ±${f.accuracy.toLocaleString("en")} m` : noCoordinates],
      ["Photos", `${photos}`], ["Your notes", f.notes || "(none yet: add some in your journal before posting)"]];
    dl.replaceChildren(...rows.flatMap(([k, v]) => [el("dt", "", k), el("dd", k === "Your notes" ? "inat-preview-notes" : "", v)]));
    if (typeof dialog.showModal === "function") { if (!dialog.open) dialog.showModal(); } else dialog.setAttribute("open", "");
    return null;
  }
  async function postToInat(record) {
    if (!INAT_LIVE) return previewInat(record);
    if (!navigator.locks) {
      TerraScreens.toast("Posting requires a secure browser with cross-tab locks.");
      return null;
    }
    try {
      return await navigator.locks.request(publicationKey(record.id), () => publish(record));
    } catch {
      TerraScreens.toast("Could not verify local storage or publication status. Check iNaturalist before retrying.");
      return null;
    }
  }

  async function publish(record) {
    const t = readToken();
    if (!t) { TerraScreens.toast("Add a fresh iNaturalist token first (Record → Agent inbox → iNaturalist).", { href: "#record", label: "Add token" }); return null; }
    const key = publicationKey(record.id);
    const receipt = JSON.parse(localStorage.getItem(key) || "null");
    if (receipt?.sending) {
      TerraScreens.toast("Publication status unknown. Check your iNaturalist account before submitting again.");
      return null;
    }
    if (record.inat && !receipt) return record.inat;
    const photos = await TerraPhotos.forObservation(record.id);
    const current = TerraJournal.fieldRecord(record.id);
    if (!current || current.deletedAt || !TerraJournal.sameFieldRecord(current, record)) {
      TerraScreens.toast("Journal changed. Reload before publishing.");
      return null;
    }
    const total = Math.min(4, photos.length);
    if (receipt && (!Number.isSafeInteger(receipt.id) || receipt.id <= 0 ||
        (current.inat && current.inat.id !== receipt.id) || receipt.total !== total ||
        !Number.isInteger(receipt.uploaded) || receipt.uploaded < 0 || receipt.uploaded > total)) {
      TerraScreens.toast("Publication receipt or saved photos changed. Check iNaturalist.");
      return null;
    }
    let progress = receipt;
    if (!receipt || receipt.uploaded < total) {
      if (receipt && !confirm(`Check iNaturalist observation ${receipt.id} first. Retry ${total - receipt.uploaded} unconfirmed photo(s) only if missing?`)) return null;
      if (!receipt && photos.length > total && !confirm("iNaturalist accepts only the first four photos here. Post with those four?")) return null;
      const form = new FormData();
      const offset = receipt?.uploaded ?? 0;
      const fields = receipt ? { date: record.date, privacy: record.privacy, resumeId: receipt.id } : inatFields(record);
      form.append("observation", JSON.stringify(fields));
      for (const p of photos.slice(offset, total)) {
        const blob = p.full ?? p.blob;
        if (!blob?.size) throw Error("Missing evidence");
        form.append("photos", blob, "photo.jpg");
      }
      // A lost creation response must never implicitly authorize a second create.
      if (!receipt) localStorage.setItem(key, JSON.stringify({ sending: true }));
      let result;
      try {
        result = await api("/api/inat/observations", { method: "POST", body: form, headers: { "X-iNat-Token": t.token } });
      } catch (e) {
        if (!receipt && ["posting_disabled", "bad_token", "no_token", "bad_date", "bad_location", "bad_privacy", "bad_image", "quota"].includes(e.code))
          localStorage.removeItem(key);
        TerraScreens.toast(`${e.message} Check iNaturalist before retrying.`);
        return null;
      }
      if (!Number.isSafeInteger(result?.id) || result.id <= 0 || (receipt && result.id !== receipt.id) ||
          !Number.isInteger(result.photos) || result.photos < 0 || result.photos > total - offset) throw Error("Invalid receipt");
      progress = { id: result.id, uploaded: offset + result.photos, total, posted: receipt?.posted ?? today() };
      localStorage.setItem(key, JSON.stringify(progress));
    }
    const link = { id: progress.id, url: `https://www.inaturalist.org/observations/${progress.id}`, posted: progress.posted };
    const complete = progress.uploaded === total;
    if (!TerraJournal.update(record.id, { inat: link })) {
      TerraScreens.toast("Posted, but the journal link could not be saved. Retry to recover the link.", { href: link.url, label: "Open" });
      return null;
    }
    if (complete) localStorage.removeItem(key);
    TerraScreens.toast(complete ? `Posted “${record.name}” to iNaturalist with ${total} photo(s).`
      : `Observation posted. ${progress.uploaded} of ${total} photos confirmed. Check iNaturalist before retrying photos in Journal.`,
      { href: link.url, label: "Open" });
    return link;
  }

  // ---------- rendering ----------
  const statusText = { queued: "Queued", working: "Agent working…", waiting: "Waiting for connection", ready: "Ready to review" };
  function render() {
    const s = activeSession();
    $("field-idle").hidden = Boolean(s); $("field-active").hidden = !s;
    if (s) $("field-meta").textContent = `${s.name} · started ${new Date(s.started).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })} · ${drafts.filter(d => d.sessionId === s.id).length} photo${drafts.filter(d => d.sessionId === s.id).length === 1 ? "" : "s"} · ${privacyOf(s)} · analysis ${s.analysisConsent === true ? "on" : "off"} · nearby ${s.nearbyConsent === true && privacyOf(s) !== "hidden" ? "on" : "off"}`;
    const strip = $("field-strip"); strip.replaceChildren();
    for (const d of drafts.filter(x => s && x.sessionId === s.id)) {
      const li = el("li", `field-thumb ${d.status}`); li.dataset.draft = d.id;
      const img = el("img"); img.src = thumbUrl(d); img.alt = ""; li.append(img, el("span", "field-chip", statusText[d.status] ?? d.status));
      strip.append(li);
    }
    const ready = drafts.filter(d => d.status === "ready"), pending = drafts.filter(d => d.status !== "ready");
    $("inbox-count").textContent = drafts.length ? `${ready.length} ready${pending.length ? ` · ${pending.length} in progress` : ""}` : "";
    $("inbox-approve-all").hidden = ready.length < 2;
    // Keep your place if a re-render lands while you're typing (another photo finished, say).
    const a = document.activeElement, keep = a?.closest?.(".draft-card") ? { id: a.closest(".draft-card").dataset.draft, cls: a.className.split(" ")[0], start: a.selectionStart, end: a.selectionEnd } : null;
    const list = $("inbox-list"); list.replaceChildren();
    if (!drafts.length) list.append(el("p", "inbox-empty", "No drafts yet. Start a field session and add photos; the agent's drafts land here for you to approve, edit or delete."));
    for (const d of drafts) list.append(card(d));
    if (keep?.cls) {
      const t = list.querySelector(`.draft-card[data-draft="${CSS.escape(keep.id)}"] .${CSS.escape(keep.cls)}`);
      if (t) { t.focus(); try { if (keep.start != null) t.setSelectionRange(keep.start, keep.end); } catch { /* Not a text field. */ } }
    }
    const home = $("home-drafts");
    if (home) { home.hidden = !ready.length; home.textContent = `✦ ${ready.length} agent draft${ready.length === 1 ? "" : "s"} to review`; }
    renderToken();
  }
  // Dictation with the browser's speech recognition, where available (Chrome, Safari; needs HTTPS on
  // phones). Your phone keyboard's mic works everywhere too. Words are appended as you speak them.
  const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  let listening = null;
  function dictateButton(notes) {
    if (!Speech) return null;
    const b = el("button", "note-mic");
    b.innerHTML = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>'; b.type = "button"; b.setAttribute("aria-label", "Dictate notes"); b.setAttribute("aria-pressed", "false");
    b.addEventListener("click", () => {
      if (listening) { listening.stop(); return; }
      let rec;
      try { rec = new Speech(); } catch { b.hidden = true; return; }
      rec.lang = navigator.language || "en-US"; rec.interimResults = false; rec.continuous = true;
      rec.onresult = e => {
        for (let i = e.resultIndex; i < e.results.length; i++) if (e.results[i].isFinal) {
          const said = e.results[i][0].transcript.trim(); if (!said) continue;
          const v = notes.value; notes.value = `${v}${v && !/\s$/.test(v) ? " " : ""}${said}`.slice(0, 2000);
          notes.dispatchEvent(new Event("input"));
        }
      };
      const done = () => { listening = null; b.classList.remove("on"); b.setAttribute("aria-pressed", "false"); };
      rec.onend = done;
      rec.onerror = e => { done(); if (e.error === "not-allowed" || e.error === "service-not-allowed") TerraScreens.toast("Microphone not available here. Use your keyboard's mic instead."); };
      try { rec.start(); listening = rec; b.classList.add("on"); b.setAttribute("aria-pressed", "true"); } catch { done(); }
    });
    return b;
  }
  function card(d) {
    const c = el("article", `draft-card ${d.status}`); c.dataset.draft = d.id;
    const img = el("img", "draft-photo"); img.src = thumbUrl(d); img.alt = "Your photo";
    const body = el("div", "draft-body");
    const when = d.capturedAt ? new Date(d.capturedAt).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "";
    const view = reviewView(d);
    const where = privacyOf(d) === "hidden" ? "Location hidden" : d.location ? `${d.location.lat.toFixed(3)}, ${d.location.lon.toFixed(3)} (${d.location.source === "photo" ? "from photo" : "from device"})` : "No location";
    body.append(el("p", "draft-meta", `${when} · ${where}`));
    if (d.status !== "ready") { showUnsaved(d, body); body.append(el("p", "draft-state", d.error ? `${statusText[d.status]}: ${d.error}` : statusText[d.status])); c.append(img, body); return c; }
    // After a committed save, the receipt represents the already-saved full-form values.
    // Do not invite unsaved edits or another post while only inbox cleanup remains.
    let savedReceipt = false;
    try { savedReceipt = Boolean(d.saveAttempt?.record && receiptMatches(d) && TerraJournal.sameFieldRecord(d.saveAttempt.record, TerraJournal.fieldRecord(d.id))); }
    catch { /* Unreadable journal: normal actions will fail closed. */ }
    if (savedReceipt) {
      body.append(el("p", "draft-state", "Journal record saved. Verify the retained photo and finish inbox cleanup."));
      const button = el("button", "primary-button draft-approve", "Finish saved draft cleanup");
      button.type = "button"; button.disabled = approving.has(d.id);
      button.addEventListener("click", () => approve(d, c));
      body.append(button, el("p", "draft-status", ""));
      body.lastChild.setAttribute("role", "status");
      c.append(img, body);
      return c;
    }
    // Guesses
    if (d.guesses.length) {
      const g = el("div", "draft-guesses"); g.setAttribute("role", "group"); g.setAttribute("aria-label", "Agent guesses");
      d.guesses.forEach((x, i) => {
        const b = el("button", `draft-guess${i === d.chosen ? " chosen" : ""}`, `${x.commonName || x.scientificName}${typeof x.score === "number" ? ` · ${pct(x.score)}` : ""}`);
        b.type = "button"; b.setAttribute("aria-pressed", String(i === d.chosen)); b.addEventListener("click", () => choose(d, i)); g.append(b);
      });
      body.append(g);
    }
    if (view.nearby?.common?.length && (!d.guesses.length || d.group !== "plant")) {
      const g = el("div", "draft-guesses"); g.append(el("small", "", "Common near here:"));
      for (const x of d.nearby.common.slice(0, 6)) { const b = el("button", "draft-guess", x.commonName || x.name); b.type = "button"; b.addEventListener("click", () => choose(d, null, x.name)); g.append(b); }
      body.append(g);
    }
    const row = el("div", "draft-fields");
    const name = el("input", "draft-name"); name.value = d.typedName ?? d.nameFromAgent ?? ""; name.addEventListener("input", () => { d.typedName = name.value; saveDraft(d); }); name.placeholder = "Name (or leave blank for Unknown)"; name.maxLength = 120; name.setAttribute("aria-label", "Name");
    const group = el("select", "draft-group"); group.setAttribute("aria-label", "Group");
    for (const [v, label] of Object.entries(GROUP_LABEL)) group.append(new Option(label, v, false, v === d.group));
    group.addEventListener("change", async () => { d.group = group.value; d.status = "queued"; d.species = null; d.nearby = null; if (await saveDraft(d)) { render(); run(); } });
    const privacy = el("select", "draft-privacy"); privacy.setAttribute("aria-label", "Location privacy");
    for (const [v, label] of [["approximate", "Approximate location"], ["exact", "Exact location"], ["hidden", "Hide location"]]) privacy.append(new Option(label, v, false, v === (d.location ? privacyOf(d) : "hidden")));
    if (!d.location) privacy.disabled = true;
    privacy.addEventListener("change", async () => {
      if (approving.has(d.id)) return;
      d.privacy = privacy.value;
      // Keep the requested restriction visible even if persistence fails.
      const saved = saveDraft(d);
      render();
      await saved;
    });
    row.append(name, group, privacy);
    body.append(row);
    const write = el("details", "draft-writeup"); write.open = true;
    write.append(el("summary", "", "Agent write-up (stays in TERRA)"), el("p", "", reviewWriteUp(d)?.summary ?? ""));
    body.append(write);
    // Your notes: the agent asks, you answer. Tap a question to add its line, then type or dictate.
    const notes = el("textarea", "draft-notes"); notes.rows = 3; notes.maxLength = 2000; notes.placeholder = "Your field notes, in your own words. Tap a question above to start."; notes.setAttribute("aria-label", "Your notes");
    notes.value = d.notes ?? "";
    const grow = () => { notes.style.height = "auto"; notes.style.height = `${Math.min(notes.scrollHeight + 2, 320)}px`; };
    notes.addEventListener("input", () => { d.notes = notes.value; grow(); saveDraft(d); });
    requestAnimationFrame(grow);
    const asks = el("div", "note-prompts"); asks.setAttribute("role", "group"); asks.setAttribute("aria-label", "Questions for your notes");
    asks.append(el("small", "note-prompts-label", "The agent asks:"));
    for (const p of notePrompts(view)) {
      const b = el("button", "note-prompt", p.ask); b.type = "button"; b.dataset.label = p.label;
      b.addEventListener("click", () => {
        const r = addPromptLine(notes.value, p.label);
        notes.value = r.text; notes.dispatchEvent(new Event("input")); notes.focus(); notes.setSelectionRange(r.cursor, r.cursor);
        b.classList.add("used");
      });
      if (notes.value.split("\n").some(l => l.startsWith(`${p.label}:`))) b.classList.add("used");
      asks.append(b);
    }
    const noteRow = el("div", "note-row"); noteRow.append(notes);
    const mic = dictateButton(notes); if (mic) noteRow.append(mic);
    body.append(asks, noteRow, el("p", "note-hint", "Only your words become notes. The write-up above stays in TERRA."));
    const actions = el("div", "draft-actions");
    const btn = (text, cls, fn) => { const b = el("button", cls, text); b.type = "button"; b.addEventListener("click", fn); actions.append(b); return b; };
    btn("Approve", "primary-button draft-approve", () => approve(d, c));
    const postBtn = btn("Approve & post to iNaturalist", "secondary-button draft-post", () => approve(d, c, { post: true }));
    postBtn.hidden = INAT_LIVE && !readToken();
    btn("Edit in full form", "secondary-button draft-edit", () => editInForm(d, c));
    btn("Delete", "text-button draft-delete", () => remove(d));
    body.append(actions, el("p", edits.get(d.id)?.error ? "draft-detail" : "draft-status", ""));
    body.lastChild.setAttribute("role", "status");
    showUnsaved(d, body);
    c.append(img, body);
    if (approving.has(d.id) && !edits.has(d.id)) for (const control of c.querySelectorAll("button, input, select, textarea")) control.disabled = true;
    return c;
  }
  function renderToken() {
    const panel = document.querySelector(".inat-connect"); if (panel) panel.hidden = !INAT_LIVE;
    const t = readToken();
    $("inat-state").textContent = t ? `Connected (token saved ${new Date(t.saved).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}; it expires after 24 hours).` : "Not connected. Posting to iNaturalist needs your personal API token.";
    $("inat-forget").hidden = !t;
  }

  // ---------- wiring ----------
  $("field-start").addEventListener("click", async () => {
    const session = { id: uid(), name: `Field session · ${new Date().toLocaleDateString([], { month: "short", day: "numeric" })}`, started: new Date().toISOString(), ended: null,
      group: $("field-group").value, privacy: $("field-privacy").value, useDevice: $("field-device").checked, analysisConsent: $("field-analysis-consent").checked, nearbyConsent: $("field-nearby-consent").checked };
    try { await put("sessions", session); } catch { $("field-status").textContent = "Couldn't start a session: browser storage is blocked."; return; }
    $("field-analysis-consent").checked = false;
    $("field-nearby-consent").checked = false;
    $("field-device").checked = false;
    await reload();
    $("field-status").textContent = "Session started. Add photos as you go; the agent drafts each one.";
  });
  $("field-end").addEventListener("click", async () => {
    const s = activeSession(); if (!s) return;
    await put("sessions", { ...s, ended: new Date().toISOString() });
    await reload();
    $("field-status").textContent = "Session ended. Your drafts are in the agent inbox below.";
  });
  $("field-photos").addEventListener("change", event => { addPhotos(event.target.files); event.target.value = ""; });
  $("field-group-active").addEventListener("change", async () => {
    const s = activeSession();
    if (!s) return;
    s.group = $("field-group-active").value;
    try {
      await put("sessions", { ...s });
      // Keep the inherited completion render; reload preserves the active worker.
      await reload();
    } catch { await reload(); $("field-status").textContent = "Couldn't save the field group."; }
  });
  $("inbox-approve-all").addEventListener("click", async () => {
    for (const d of drafts.filter(x => x.status === "ready")) { const c = document.querySelector(`.draft-card[data-draft="${d.id}"]`); if (c) await approve(d, c); }
  });
  $("inat-save").addEventListener("click", () => {
    const token = $("inat-token").value.trim();
    if (!/^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/.test(token)) { $("inat-state").textContent = "That doesn't look like an iNaturalist API token (it's a long code with two dots)."; return; }
    try { localStorage.setItem(INAT_KEY, JSON.stringify({ token, saved: Date.now() })); } catch { $("inat-state").textContent = "Couldn't save the token (storage blocked)."; return; }
    $("inat-token").value = ""; render();
  });
  $("inat-forget").addEventListener("click", () => { try { localStorage.removeItem(INAT_KEY); } catch { /* Nothing saved. */ } render(); });
  window.addEventListener("online", run);
  reload().then(run);
  return Object.freeze({ season, compose, toRecord, inatFields, tokenFresh, notePrompts, addPromptLine, postToInat, readToken, GROUP_LABEL, INAT_LIVE, reload, run, flushEdits, editingId: () => editing, isTransferring: () => transferring, cancelEdit, withDraftOperation, stageField, commitField, finishSavedDraft });
})();
if (typeof module !== "undefined") module.exports = TerraField;
