const assert=require('node:assert/strict');
const {test}=require('node:test');
async function setup(){
 const {accountContext}=await import('./terra_foundation/account-context.mjs');
 const s=accountContext();
 const go=actor=>s.activate(()=>({actor,workspace:'w',context:'same'}));
 await go('A');
 return {s,go};
}
for(const fail of [false,true])test('deferred prepare after repeated switches, failure='+fail,async()=>{
 const {s,go}=await setup(), lease=s.capture();
 let release,enter;
 const entered=new Promise(r=>enter=r);
 const old=lease(()=> 'secret',{prepare:x=>new Promise((ok,no)=>{
   release=()=>fail?no(Error(x)):ok(x);enter();
 })});
 await entered;
 for(const account of ['B','A','B','A'])await go(account);
 await s.capture()(()=> 'new');
 release();
 assert.equal(await old,false);
 assert.equal(await lease(assert.fail),false);
 assert.deepEqual(s.snapshot(),['new']);
});
test('reentrant switch from abort never restores earlier activation',async()=>{
 const {s,go}=await setup();
 let done,finish;
 const p=s.capture()((_,signal)=>new Promise(resolve=>{
   finish=resolve;signal.addEventListener('abort',()=>{done=go('C')});
 }));
 assert.equal(await go('B'),false);
 assert.equal(await done,true);
 finish('stale');assert.equal(await p,false);
 await s.capture()(x=>x.actor);
 assert.deepEqual(s.snapshot(),['C']);
});
test('detached work after page lock and restore',async()=>{
 const {s,go}=await setup(),old=s.capture();
 s.lock();await go('A');await s.capture()(()=> 'restored');
 assert.equal(await Promise.resolve().then(()=>old(()=> 'secret')),false);
 assert.deepEqual(s.snapshot(),['restored']);
});
