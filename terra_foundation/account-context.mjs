// Internal model only. No browser registration, cookie access or persistent store.
// Revalidate against the server after login, account change or page restoration.
export function accountContext() {
  if (arguments.length) throw new TypeError('Presentation callbacks are unsupported');
  let view = [], sequence = 0;
  let generation = 0, current = null, lastScope = null, pendingLogout = null;
  const requests = new Set();

  function lock() {
    const epoch = ++generation;
    view = [];
    current = null;
    const stale = [...requests];
    requests.clear();
    for (const controller of stale) controller.abort();
    return epoch;
  }

  async function activate(validate) {
    if (pendingLogout) return false;
    const started = lock();
    if (started !== generation) return false;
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
    if (started !== generation) return false;
    lastScope = current = Object.freeze({ actor, workspace, context });
    return true;
  }

  // Capture before scheduling work. A lease never acquires a later account.
  // Only immutable text enters the model. No caller receives a view writer.
  function capture() {
    const scope = current;
    return async function request(send, options = {}) {
      if (!scope || current !== scope) return false;
      if (arguments.length > 2 || !options || typeof options !== 'object')
        throw new TypeError('Expected data preparation options');
      const { prepare = value => value } = options;
      if (scope !== current) return false;
      const ticket = ++sequence;
      const controller = new AbortController();
      const stale = () => scope !== current || ticket !== sequence || controller.signal.aborted;
      requests.add(controller);
      try {
        const data = await send(scope, controller.signal);
        if (stale()) return false;
        const text = await prepare(data, controller.signal);
        if (stale()) return false;
        if (typeof text !== 'string') throw new TypeError('Expected text');
        view = [text];
        return true;
      } catch (error) {
        if (stale()) return false;
        throw error;
      } finally {
        requests.delete(controller);
      }
    };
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

  return Object.freeze({ lock, activate, capture, snapshot: () => Object.freeze([...view]), logout });
}
