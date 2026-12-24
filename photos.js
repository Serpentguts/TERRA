"use strict";

// Observation photos, kept only in this browser (IndexedDB, which holds far more than the
// journal's localStorage). Each photo is re-encoded as JPEG, which drops all file metadata
// including any GPS location, and stored twice: a viewing copy (longest side 1280px) and a
// square thumbnail for grids. Nothing is uploaded. Journal backups don't include photos yet.
const TerraPhotos = (() => {
  const DB = "terra-photos", STORE = "photos", MAX_PER_OBSERVATION = 6;
  let opening = null;
  function open() {
    if (opening) return opening;
    opening = new Promise((resolve, reject) => {
      if (!("indexedDB" in window)) { reject(Error("unavailable")); return; }
      const request = indexedDB.open(DB, 1);
      request.onupgradeneeded = () => {
        const store = request.result.createObjectStore(STORE, { keyPath: "id" });
        store.createIndex("observationId", "observationId");
      };
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error ?? Error("unavailable"));
      request.onblocked = () => reject(Error("blocked"));
    });
    opening.catch(() => { opening = null; });
    return opening;
  }
  const done = tx => new Promise((resolve, reject) => { tx.oncomplete = resolve; tx.onerror = tx.onabort = () => reject(tx.error ?? Error("failed")); });
  const all = request => new Promise((resolve, reject) => { request.onsuccess = () => resolve(request.result); request.onerror = () => reject(request.error); });

  async function encode(file) {
    const url = URL.createObjectURL(file);
    try {
      const img = new Image();
      img.src = url;
      await img.decode();
      const draw = (w, h, sx, sy, sw, sh) => {
        const canvas = document.createElement("canvas");
        canvas.width = w; canvas.height = h;
        const ctx = canvas.getContext("2d");
        ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, w, h);
        ctx.drawImage(img, sx, sy, sw, sh, 0, 0, w, h);
        return new Promise((resolve, reject) => canvas.toBlob(blob => blob ? resolve(blob) : reject(Error("encode")), "image/jpeg", 0.82));
      };
      const { naturalWidth: w, naturalHeight: h } = img;
      if (!w || !h) throw Error("decode");
      const scale = Math.min(1, 1280 / Math.max(w, h)), side = Math.min(w, h), thumb = Math.min(360, side);
      return {
        full: await draw(Math.round(w * scale), Math.round(h * scale), 0, 0, w, h),
        thumb: await draw(thumb, thumb, (w - side) / 2, (h - side) / 2, side, side)
      };
    } finally { URL.revokeObjectURL(url); }
  }
  // Save up to four photos for an observation. Returns how many were saved.
  async function save(observationId, files, field = null, pending = null) {
    if (!files.length) return 0;
    if (files.length > MAX_PER_OBSERVATION) throw Error("Too many photos");
    const encoded = [];
    // One failed view must fail the entire batch before any evidence is committed.
    for (const file of files) {
      if (!(file instanceof Blob) || !file.type.startsWith("image/")) throw Error("Invalid photo");
      encoded.push(await encode(file));
    }
    const db = await open();
    const tx = db.transaction(STORE, "readwrite");
    const store = tx.objectStore(STORE);
    // For a field attempt, recheck the journal immediately before staging. The caller
    // holds the draft lock; ordinary journal photos do not carry an attempt marker.
    if (field) field.check();
    try {
      encoded.forEach((photo, index) => {
        const row = { id: `${observationId}:${index}`, observationId, index, ...photo,
          ...(field ? { fieldAttempt: field.attempt } : {}), savedAt: new Date().toISOString() };
        if (pending && index === 0) row.pending = { record: pending, count: encoded.length };
        if (pending) store.add(row);
        else store.put(row);
      });
    } catch (error) { tx.abort(); throw error; }
    await done(tx);
    document.dispatchEvent(new CustomEvent("terra:photos-changed", { detail: { observationId } }));
    return encoded.length;
  }
  // The first photo and recovery receipt commit together. Remove only the
  // receipt once the separate journal write has succeeded.
  async function pendingSaves() {
    const db = await open();
    const rows = await all(db.transaction(STORE).objectStore(STORE).getAll());
    return rows.filter(r => r.index === 0 && r.pending?.record?.id === r.observationId).map(r => r.pending);
  }
  // Serialize receipt validation, the synchronous journal write and receipt consumption
  // with other photo transactions, including recovery requests from other tabs.
  async function commitSave(id, commit) {
    const db = await open();
    const tx = db.transaction(STORE, "readwrite"), store = tx.objectStore(STORE);
    const result = done(tx), req = store.index("observationId").getAll(id);
    let failure;
    req.onsuccess = () => {
      try {
        const rows = req.result.sort((a, b) => a.index - b.index);
        commit(rows); // Must be synchronous; no await across the transaction.
        if (rows[0]?.pending) {
          delete rows[0].pending;
          store.put(rows[0]);
        }
      } catch (error) {
        failure = error;
        tx.abort();
      }
    };
    try { await result; }
    catch (error) { throw failure ?? error; }
  }
  async function forObservation(observationId) {
    const db = await open();
    const rows = await all(db.transaction(STORE).objectStore(STORE).index("observationId").getAll(observationId));
    return rows.sort((a, b) => a.index - b.index);
  }
  // First thumbnail for each observation id, for grids and lists.
  async function covers(ids) {
    const db = await open();
    const rows = await all(db.transaction(STORE).objectStore(STORE).getAll());
    const wanted = new Set(ids), map = new Map();
    for (const row of rows.sort((a, b) => a.index - b.index)) if (wanted.has(row.observationId) && !map.has(row.observationId)) map.set(row.observationId, row.thumb);
    return map;
  }
  // How many photos each observation has, for exports.
  async function counts() {
    const db = await open();
    const rows = await all(db.transaction(STORE).objectStore(STORE).getAll());
    const map = new Map();
    for (const row of rows) map.set(row.observationId, (map.get(row.observationId) ?? 0) + 1);
    return map;
  }
  async function remove(observationIds) {
    if (!observationIds.length) return;
    const db = await open();
    // Find the keys first, then delete in one transaction without waiting in between.
    const ids = new Set(observationIds);
    const rows = await all(db.transaction(STORE).objectStore(STORE).getAll());
    const tx = db.transaction(STORE, "readwrite");
    for (const row of rows) if (ids.has(row.observationId)) tx.objectStore(STORE).delete(row.id);
    await done(tx);
    document.dispatchEvent(new CustomEvent("terra:photos-changed", { detail: {} }));
  }
  // Only remove identified, unreferenced field staging rows. No orphan sweep: a row without
  // proof of origin may be valid historical evidence. For an older unmarked row, compare
  // the re-encoded evidence byte-for-byte before allowing explicit draft deletion.
  const equalBlob = async (a, b) => {
    if (!(a instanceof Blob) || !(b instanceof Blob) || a.size !== b.size) return false;
    const [x, y] = await Promise.all([a.arrayBuffer(), b.arrayBuffer()]);
    const u = new Uint8Array(x), v = new Uint8Array(y);
    return u.every((byte, i) => byte === v[i]);
  };
  async function discardFieldStage(id, photo, checkUnreferenced) {
    const rows = await forObservation(id);
    if (!rows.length) { checkUnreferenced(); return; }
    // On insecure/older browsers with no cross-tab lock, keep staged evidence and
    // ask the user to retry in a secure supported context rather than race another tab.
    if (!navigator.locks) throw Error("Cross-tab protection unavailable");
    if (rows.length !== 1 || rows[0].id !== `${id}:0` || rows[0].index !== 0) throw Error("Unrecognized field evidence");
    const row = rows[0];
    if (!row.fieldAttempt) {
      const original = await encode(photo);
      if (!(await equalBlob(row.full, original.full)) || !(await equalBlob(row.thumb, original.thumb))) throw Error("Unverified historical photo");
    }
    const db = await open();
    const tx = db.transaction(STORE, "readwrite"), store = tx.objectStore(STORE);
    const completion = done(tx);
    // Re-read the exact row inside the write transaction. A fresh journal check must
    // succeed before deletion; never interpret corrupt/blocked storage as an empty journal.
    const req = store.get(row.id);
    req.onsuccess = () => {
      try {
        checkUnreferenced();
        const current = req.result;
        if (!current || current.observationId !== id || current.savedAt !== row.savedAt || current.fieldAttempt !== row.fieldAttempt ||
            current.full?.size !== row.full?.size || current.thumb?.size !== row.thumb?.size) throw Error("Evidence changed");
        store.delete(row.id);
      } catch { tx.abort(); }
    };
    await completion;
    document.dispatchEvent(new CustomEvent("terra:photos-changed", { detail: { observationId: id } }));
  }
  return Object.freeze({ save, pendingSaves, commitSave, forObservation, covers, counts, remove, discardFieldStage, MAX_PER_OBSERVATION });
})();
