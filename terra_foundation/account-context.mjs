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
    const identity = await validate();
    if (started !== generation || pendingLogout || !identity) return false;
    const { actor, workspace, context } = identity;
    if (![actor, workspace, context].every(x => typeof x === 'string' && x.trim())) return false;
    lastScope = current = Object.freeze({ actor, workspace, context });
    return true;
  }

  async function request(send, present) {
    const scope = current;
    if (!scope) return false;
    const controller = new AbortController();
    requests.add(controller);
    try {
      const response = await send(scope, controller.signal);
      if (current !== scope || controller.signal.aborted) return false;
      present(response);
      return true;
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
    if (await revoke(scope) !== true || pendingLogout !== scope) return false;
    lastScope = pendingLogout = null;
    return true;
  }

  return Object.freeze({ lock, activate, request, logout });
}
