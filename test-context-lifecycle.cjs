// Execute from the candidate worktree with node --test <this file>.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const A={actor:'A',workspace:'w',context:'first'};
const B={actor:'B',workspace:'w',context:'second'};
function gate(){
  let open;
  const promise=new Promise(resolve=>{open=resolve});
  return {promise,open};
}
async function setup(){
  const {accountContext}=await import('./terra_foundation/account-context.mjs');
  const view=[];
  const state=accountContext();
  await state.activate(async()=>A);
  return {view,state};
}
for(const variant of ['ordinary promise return','detached callback']){
 test(variant+' cannot paint A over B',async()=>{
  const {view,state}=await setup();
  const pause=gate();
  let paint;
  function present(value){
    paint=pause.promise.then(()=>view.push(value));
    if(variant==='ordinary promise return')return paint;
  }
  const lease=state.capture();
  await assert.rejects(lease(assert.fail,present),TypeError);
  assert.equal(paint,undefined);
  const continuation=()=>pause.promise.then(()=>lease(assert.fail));
  const pending=variant==='ordinary promise return'
    ? Promise.resolve().then(continuation) : continuation();
  await state.activate(async()=>B);
  await state.capture()(async()=>B.actor);
  pause.open();assert.equal(await pending,false);
  assert.deepEqual(view,[]);
  assert.deepEqual(state.snapshot(),['B']);
 });
}
test('original async presenter is rejected before its delayed side effect',async()=>{
 const {state,view}=await setup();
 let called=false;
 await assert.rejects(state.capture()(async()=>A.actor,async value=>{called=true;await Promise.resolve();view.push(value)}),TypeError);
 assert.equal(called,false);
});
test('A to B to A suppresses delayed transport failure',async()=>{
 const {state}=await setup(), pause=gate();
 const op=state.capture()(async()=>{await pause.promise;throw Error('old')});
 await state.activate(async()=>B);await state.activate(async()=>A);
 pause.open();assert.equal(await op,false);
});
test('late validation failure after switching is ignored',async()=>{
 const {state}=await setup(),pause=gate();
 const validation=state.activate(async()=>{await pause.promise;throw Error('late')});
 await state.activate(async()=>B);pause.open();assert.equal(await validation,false);
});
test('failed logout cannot approve another account',async()=>{
 const {state}=await setup();
 assert.equal(await state.logout(async()=>false),false);
 assert.equal(await state.activate(assert.fail),false);
});
test('lock during prepare blocks final presentation',async()=>{
 const {state}=await setup(),pause=gate(),entered=gate();
 const op=state.capture()(async()=>A.actor,{prepare:async x=>{entered.open();await pause.promise;return x}});
 await entered.promise;state.lock();pause.open();assert.equal(await op,false);
});
test('only newest prepared text commits and the snapshot cannot be mutated', async()=>{
  const {state}=await setup(), pause=gate();
  const request=state.capture();
  const first=request(async()=>{await pause.promise;return 'obsolete'});
  assert.equal(await request(async()=>'latest'),true);
  pause.open();
  assert.equal(await first,false);
  assert.throws(()=>state.snapshot().push('poison'),TypeError);
  await assert.rejects(request(async()=>({mutable:true})),TypeError);
  assert.deepEqual(state.snapshot(),['latest']);
});

test('a detached error handler cannot write after A to B to A', async()=>{
  const {state}=await setup(), pause=gate(), entered=gate();
  const request=state.capture();
  const task=request(async()=>{throw Error('old')}).catch(async error=>{
    entered.open();
    await pause.promise;
    return request(async()=>error.message);
  });
  await entered.promise;
  await state.activate(async()=>B);
  await state.activate(async()=>A);
  await state.capture()(async()=>'new');
  pause.open();
  assert.equal(await task,false);
  assert.deepEqual(state.snapshot(),['new']);
});
