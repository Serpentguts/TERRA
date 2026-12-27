// Internal model only. No browser registration, cookie access or persistent store.
// Revalidate against the server after login, account change or page restoration.
export function accountContext(clearView) {
  let generation = 0, current = null, lastScope = null, pendingLogout = null;
  const requests = new Set();

  function lock() {
    generation++;
    current = null;
    const stale = [...requests];
    requests.clear();
    for (const controller of stale) controller.abort();
    clearView();
  }

  async function activate(validate) {
    if (pendingLogout) return false;
    lock();
    const started = generation;
    let identity;
    try {
      identity = await validate();
    } catch (error) {
      if (started !== generation) return false;
      throw error;
    }
    if (started !== generation || pendingLogout || !identity) return false;
    const { actor, workspace, context } = identity;
    if (![actor, workspace, context].every(x => typeof x === 'string' && x.trim())) return false;
    lastScope = current = Object.freeze({ actor, workspace, context });
    return true;
  }

  // send and prepare must be side-effect free with respect to the UI.
  // Only the final synchronous presenter may write to the private view.
  async function request(send, present, prepare = value => value) {
    const scope = current;
    if (!scope) return false;
    if (typeof present !== 'function' || present.constructor?.name !== 'Function')
      throw new TypeError('A synchronous presenter is required');
    const started = generation;
    const controller = new AbortController();
    const stale = () => started !== generation || current !== scope || controller.signal.aborted;
    requests.add(controller);
    try {
      const response = await send(scope, controller.signal);
      if (stale()) return false;
      const prepared = await prepare(response, controller.signal);
      if (stale()) return false;
      present(prepared);
      return true;
    } catch (error) {
      if (stale()) return false;
      throw error;
    } finally {
      requests.delete(controller);
    }
  }

  async function logout(revoke) {
    const scope = pendingLogout ?? lastScope;
    pendingLogout = scope;
    lock();
    if (!scope) return false;
    // A failed or disconnected logout stays fenced until explicit acknowledgement.
    let acknowledged;
    try {
      acknowledged = await revoke(scope);
    } catch (error) {
      if (pendingLogout !== scope) return false;
      throw error;
    }
    if (acknowledged !== true || pendingLogout !== scope) return false;
    lastScope = pendingLogout = null;
    return true;
  }

  return Object.freeze({ lock, activate, request, logout });
}
