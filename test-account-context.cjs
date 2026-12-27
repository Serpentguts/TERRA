const { test } = require('node:test');
const assert = require('node:assert/strict');
const a = { actor: 'a', workspace: 'one', context: 'session-a' };
const b = { actor: 'b', workspace: 'two', context: 'session-b' };
async function setup() {
  const { accountContext } = await import('./terra_foundation/account-context.mjs');
  const state = accountContext();
  assert.equal(await state.activate(async () => a), true);
  return { state };
}

test('switch clears projections and suppresses late responses even if transport ignores abort', async () => {
  const { state } = await setup();
  let release, signal;
  await state.capture()(async () => 'A');
  assert.deepEqual(state.snapshot(), ['A']);
  const old = state.capture()((scope, s) => {
    assert.deepEqual(scope, a);
    signal = s;
    return new Promise(resolve => { release = resolve; });
  });
  await state.activate(async () => b);
  assert.ok(signal.aborted);
  assert.deepEqual(state.snapshot(), []);
  release('old');
  assert.equal(await old, false);
  await state.capture()(async scope => scope.actor);
  assert.deepEqual(state.snapshot(), ['b']);
});

test('suspended page must validate again and a late login cannot replace a new account', async () => {
  const { state } = await setup();
  state.lock();
  assert.equal(await state.capture()(assert.fail, assert.fail), false);
  let release;
  const pending = state.activate(() => new Promise(resolve => { release = resolve; }));
  await state.activate(async () => b);
  release(a);
  assert.equal(await pending, false);
  assert.ok(await state.capture()(async scope => scope.actor));
  assert.deepEqual(state.snapshot(), ['b']);
});

test('offline logout fences account switching and sends nothing until acknowledged', async () => {
  const { state } = await setup();
  state.lock();
  await assert.rejects(state.logout(async () => { throw Error('offline'); }), /offline/);
  assert.equal(await state.activate(assert.fail), false);
  assert.equal(await state.capture()(assert.fail, assert.fail), false);
  assert.equal(await state.logout(async scope => scope.context === a.context), true);
  assert.equal(await state.activate(async () => b), true);
});
