"""Run ONLY against a disposable migrated test database from the candidate root."""
import os, unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier,Event
from uuid import uuid4
from dataclasses import replace
import test_binding_changes as bc
import test_identity as f
if f.HAS_DB_DEPS:
    import sqlalchemy as sa
    from terra_foundation import identity as a
    from terra_foundation.schema import observations

@unittest.skipUnless(f.HAS_DB_DEPS and os.environ.get("TERRA_RUN_DB_TESTS")=="1","disposable only")
class Independent(unittest.TestCase):
    setUp=f.IdentityDB.setUp
    seed=f.IdentityDB.seed
    use=f.IdentityDB.use
    find_actor=f.IdentityDB.find_actor
    ceremony=bc.BindingChanges.ceremony
    signin=bc.BindingChanges.signin
    change=bc.BindingChanges.change

    def test_provider_failure_does_not_modify(self):
        class Offline:
            def consume(self):
                raise TimeoutError("simulated outage")
        with self.engine.connect() as c:
            errors = sa.select(sa.func.count()).select_from(a.audit).where(
                a.audit.c.actor.is_(None), a.audit.c.action == "binding_change",
                a.audit.c.outcome == "error")
            before = c.scalar(errors)
            with self.assertRaises(TimeoutError):
                self.change(Offline())
            self.assertEqual(c.scalar(errors), before + 1)
        self.assertEqual(self.use(),self.actor)
        self.assertEqual(self.find_actor(self.signin(self.subject)),self.actor)

    def test_concurrent_replacements_from_two_sessions(self):
        two=self.signin(self.subject)
        req=replace(self.request,token=two.token,context=two.context,csrf=two.csrf)
        barrier=Barrier(2,timeout=10)
        def change(req):
            candidate=str(uuid4())
            proof=self.ceremony(candidate,True,req=req)
            barrier.wait()
            try:
                self.change(proof,req,True)
                return candidate
            except a.Denied:
                return None
        with ThreadPoolExecutor(2) as workers:
            winners=list(filter(None,workers.map(change,[req,self.request])))
        self.assertEqual(len(winners),1)
        with self.engine.connect() as c:
            self.assertEqual(c.scalar(sa.select(sa.func.count()).select_from(a.bindings)
                .where(a.bindings.c.actor==self.actor,a.bindings.c.revoked.is_(False))),1)
        self.assertEqual(self.find_actor(self.signin(winners[0],"second.invalid")),self.actor)
        for r in (req,self.request):
            with self.assertRaises(a.Denied): self.use(r)

    def test_revocation_wins_during_ceremony(self):
        proof=self.ceremony(str(uuid4()),True).consume()
        arrived=Event();go=Event()
        class Paused:
            def consume(self):
                arrived.set()
                if not go.wait(10):raise TimeoutError()
                return proof
        with ThreadPoolExecutor(1) as pool:
            task=pool.submit(self.change,Paused(),self.request,True)
            try:
                self.assertTrue(arrived.wait(10))
                with self.engine.begin() as c:
                    a.revoke_session(c,self.actor,self.session.context)
            finally:go.set()
            with self.assertRaises(a.Denied):task.result(10)
        with self.engine.connect() as c:
            self.assertIsNone(a._binding(c,proof.proposed))
            self.assertFalse(a._binding(c,proof.current)['revoked'])

    def test_replacement_rollback_leaves_old_identity(self):
        proof=self.ceremony(str(uuid4()),True).consume()
        with self.engine.connect() as c:
            with c.begin() as tx:
                a._change(c,self.request,f.ORIGIN,proof,True)
                tx.rollback()
            self.assertIsNone(a._binding(c,proof.proposed))
            self.assertFalse(a._binding(c,proof.current)['revoked'])
        self.assertEqual(self.use(),self.actor)

    def test_retired_after_replacement_and_no_new_grant(self):
        candidate=str(uuid4())
        self.change(self.ceremony(candidate,True),replacing=True)
        for i in range(2):
            with self.assertRaises(a.Denied):self.signin(self.subject)
        fresh=self.signin(candidate,'second.invalid')
        self.assertEqual(self.find_actor(fresh),self.actor)
        with self.engine.connect() as c:
            self.assertEqual(c.scalar(sa.select(sa.func.count()).select_from(a.grants)
                .where(a.grants.c.actor==self.actor)),1)

    def test_no_op_audit_and_sessions(self):
        with self.engine.begin() as c:
            self.assertFalse(a.revoke_session(c,self.actor,uuid4()))
            self.assertFalse(a.revoke_grant(c,self.actor,self.workspace,uuid4(),'owner'))
            rows=c.execute(sa.select(a.audit.c.outcome).where(a.audit.c.actor==self.actor,
                a.audit.c.action.in_(['session','grant']))).scalars().all()
            self.assertEqual(rows,['unchanged','unchanged'])
        self.assertEqual(self.use(),self.actor)

    def test_switch_from_suspended_no_grant_inheritance(self):
        with self.engine.begin() as c:a.suspend(c,self.actor)
        new=a.login(self.engine,f.fixture(str(uuid4())),self.workspace,self.session)
        self.assertNotEqual(self.find_actor(new),self.actor)
        with self.assertRaises(a.Denied):
            self.use(replace(self.request,token=new.token,context=new.context,csrf=new.csrf))
        with self.assertRaises(a.Denied):self.use()

    def test_existing_fixture_routes_not_served(self):
        with f.app.test_client() as client:
            for name in ('test_binding_changes.py','test_identity_review.py','test-context-review.cjs',
                         'test_identity_lifecycle.py','test-context-lifecycle.cjs',
                         'terra_foundation/bindings_v1.py','api/v1/login','api/v1/link'):
                self.assertIn(client.get('/'+name).status_code,(403,404))

    def test_cross_principal_proof_collision(self):
        other=self.signin('other-'+self.subject)
        with self.assertRaises(a.Denied):
            self.change(self.ceremony(str(uuid4()),True,old='other-'+self.subject),replacing=True)
        self.assertEqual(self.use(),self.actor)
        self.assertNotEqual(self.find_actor(other),self.actor)

    def test_fresh_login_after_replacement_with_previous_handle(self):
        candidate=str(uuid4())
        self.change(self.ceremony(candidate,True),replacing=True)
        fresh=a.login(self.engine,f.fixture(candidate,'second.invalid'),self.workspace,self.session)
        self.assertEqual(self.find_actor(fresh),self.actor)
        with self.assertRaises(a.Denied):self.use()

    def test_link_then_retire_same_principal(self):
        candidate=str(uuid4())
        self.change(self.ceremony(candidate))
        verified=self.signin(candidate,'second.invalid')
        self.assertEqual(self.find_actor(verified),self.actor)
        req=replace(self.request,token=verified.token,csrf=verified.csrf,context=verified.context)
        self.retire(candidate, req)
        with self.assertRaises(a.Denied):self.signin(self.subject)
        self.assertEqual(self.find_actor(self.signin(candidate,'second.invalid')),self.actor)

    def retire(self, candidate, req, *, old=None):
        ceremony = self.ceremony(candidate, req=req, old=old)

        class Retirement:
            def consume(self):
                return replace(ceremony.consume(), retire=True)

        return a.change_binding(self.engine, req, trusted_origin=f.ORIGIN,
                                ceremony=Retirement(), replace=False, retire=True)

    def test_unlinked_foreign_and_unconfirmed_retirement_denied(self):
        other = str(uuid4())
        with self.assertRaises(a.Denied):
            self.retire(other, self.request)
        self.signin(other, "second.invalid")
        with self.assertRaises(a.Denied):
            self.retire(other, self.request)
        with self.assertRaises(a.Denied):
            a.change_binding(self.engine, self.request, trusted_origin=f.ORIGIN,
                             ceremony=self.ceremony(other), replace=False, retire=True)
        self.assertEqual(self.use(), self.actor)

    def test_retire_once_and_consume_discard_once(self):
        candidate = str(uuid4())
        self.change(self.ceremony(candidate))
        sessions = [self.signin(candidate, "second.invalid") for _ in range(2)]
        requests = [replace(self.request, token=x.token, csrf=x.csrf, context=x.context)
                    for x in sessions]
        barrier = Barrier(2)

        def attempt(req):
            barrier.wait(5)
            try:
                return self.retire(candidate, req)
            except a.Denied:
                return None

        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(attempt, requests))
        self.assertCountEqual(results, [self.actor, None])
        for req in requests:
            with self.assertRaises(a.Denied):
                self.use(req)
        previous = sessions[results.index(self.actor)]
        def fresh():
            return a.login(self.engine, f.fixture(candidate, "second.invalid"),
                           self.workspace, previous)
        session = fresh()
        self.assertNotEqual(session.context, previous.context)
        self.assertEqual(self.find_actor(session), self.actor)
        with self.assertRaises(a.Denied):
            fresh()
        with self.engine.connect() as c:
            self.assertEqual(c.execute(sa.select(a.audit.c.outcome).where(
                a.audit.c.actor == self.actor, a.audit.c.action == "retire")).scalars().all(),
                ["allowed"])

    def test_last_method_and_expired_discard(self):
        proof = self.ceremony(str(uuid4())).consume()
        with self.assertRaises(a.Denied), self.engine.begin() as c:
            a._change(c, self.request, f.ORIGIN,
                      replace(proof, proposed=proof.current, retire=True), False, True)
        self.assertEqual(self.use(), self.actor)
        candidate = str(uuid4())
        self.change(self.ceremony(candidate, True), replacing=True)
        with self.engine.begin() as c:
            c.execute(a.sessions.update().where(a.sessions.c.context == self.session.context)
                      .values(discard_until=a._now(c)))
        with self.assertRaises(a.Denied):
            a.login(self.engine, f.fixture(candidate, "second.invalid"), self.workspace, self.session)
        self.assertEqual(self.find_actor(self.signin(candidate, "second.invalid")), self.actor)

    def test_failed_fresh_login_cannot_consume_or_reactivate(self):
        candidate = str(uuid4())
        self.change(self.ceremony(candidate, True), replacing=True)

        class Offline:
            def authenticate(self):
                raise TimeoutError("synthetic unavailable")

        with self.assertRaises(TimeoutError):
            a.login(self.engine, Offline(), self.workspace, self.session)
        with self.assertRaises(a.Denied):
            a.login(self.engine, f.fixture(candidate, "second.invalid"), uuid4(), self.session)
        with self.assertRaises(a.Denied):
            self.use()
        fresh = a.login(self.engine, f.fixture(candidate, "second.invalid"),
                        self.workspace, self.session)
        self.assertEqual(self.find_actor(fresh), self.actor)
        self.assertNotEqual(fresh.token, self.session.token)
        self.assertNotEqual(fresh.csrf, self.session.csrf)
        with self.assertRaises(a.Denied):
            self.use()
