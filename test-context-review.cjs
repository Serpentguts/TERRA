const { test } = require('node:test');
const assert = require('node:assert/strict');
const A = {actor:'alpha', workspace:'one', context:'first'};
const B = {actor:'beta', workspace:'two', context:'second'};
async function setup() {
  const {accountContext} = await import('./terra_foundation/account-context.mjs');
  const view = [];
  const state = accountContext();
  await state.activate(async()=>A);
  return {state,view};
}
test('pending offline logout cannot be cleared by lock',async()=>{
  const {state} = await setup();
  assert.equal(await state.logout(async()=>false), false);
  state.lock();
  assert.equal(await state.activate(async()=>B), false);
});
test('stale errors stay out of the new account view',async()=>{
  const {state,view}=await setup();
  let fail;
  const task=state.capture()(()=>new Promise((resolve,reject)=>{fail=reject}));
  await state.activate(async()=>B);
  fail(Error('synthetic A error'));
  assert.equal(await task,false);
  assert.deepEqual(state.snapshot(),[]);
});
test('asynchronous presentation cannot paint A after switch to B',async()=>{
  const {state,view}=await setup();
  let release, entered;
  const ready = new Promise(resolve=>{entered=resolve});
  const task=state.capture()(async()=>A.actor,{prepare: async value=>{
    await new Promise(resolve=>{release=resolve; entered()});
    return value;
  }});
  await ready;
  await state.activate(async()=>B);
  release();
  assert.equal(await task,false);
  assert.deepEqual(state.snapshot(),[]);
});
test('delayed validation is cancelled by logout',async()=>{
  const {state}=await setup();
  let release;
  const validation=state.activate(()=>new Promise(resolve=>{release=resolve}));
  assert.equal(await state.logout(async()=>true),true);
  release(B);
  assert.equal(await validation,false);
});

test('reject async presenter before sending', async()=>{
  const {state,view}=await setup();
  await assert.rejects(state.capture()(assert.fail,async value=>view.push(value)),TypeError);
  assert.deepEqual(state.snapshot(),[]);
});
test('current failures still propagate and old preparation errors are discarded',async()=>{
  const {state}=await setup();
  await assert.rejects(state.capture()(async()=>{throw Error('current')}),/current/);
  let reject, started;
  const ready=new Promise(resolve=>{started=resolve});
  const task=state.capture()(async()=>A,{prepare:()=>new Promise((_,fail)=>{reject=fail;started()})});
  await ready;
  await state.activate(async()=>A);
  reject(Error('obsolete'));
  assert.equal(await task,false);
});
