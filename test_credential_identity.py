"""Independent synthetic review. Only run on disposable DB."""
import os, unittest
from dataclasses import replace
from threading import Barrier
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
import test_identity as f, test_binding_changes as b
if f.HAS_DB_DEPS:
    from terra_foundation import identity as a
    import sqlalchemy as sa

@unittest.skipUnless(f.HAS_DB_DEPS and os.getenv('TERRA_RUN_DB_TESTS')=='1','disposable only')
class CredentialIdentity(unittest.TestCase):
    setUp=f.IdentityDB.setUp
    find_actor=f.IdentityDB.find_actor
    seed=f.IdentityDB.seed
    use=f.IdentityDB.use
    ceremony=b.BindingChanges.ceremony
    change=b.BindingChanges.change
    signin=b.BindingChanges.signin

    def active(self):
        with self.engine.connect() as c:
            return c.execute(sa.select(a.bindings.c.subject).where(a.bindings.c.actor==self.actor,
                  a.bindings.c.revoked.is_(False))).scalars().all()

    def pair(self):
        second=str(uuid4())
        self.change(self.ceremony(second))
        sessions=[self.signin(self.subject),self.signin(second,"second.invalid")]
        req=[replace(self.request,token=x.token,context=x.context,csrf=x.csrf) for x in sessions]
        return second, sessions, req

    def test_reciprocal(self):
        second,sessions,req=self.pair()
        barrier=Barrier(2,timeout=10)
        def attempt(i):
            proof=self.ceremony(second,req=req[i]).consume()
            if i: proof=replace(proof,current=proof.proposed,proposed=proof.current)
            class Both:
                def consume(self):
                    barrier.wait()
                    return replace(proof,retire=True)
            try:
                return a.change_binding(self.engine,req[i],trusted_origin=f.ORIGIN,
                    ceremony=Both(),replace=False,retire=True)
            except a.Denied:
                return None
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(attempt,[0,1]))
        self.assertCountEqual(results,[self.actor,None])
        i=results.index(self.actor)
        self.assertEqual(self.active(),[second if i==0 else self.subject])
        for r in req:
            with self.assertRaises(a.Denied): self.use(r)
        creds=[(self.subject,"fixture.invalid"),(second,"second.invalid")]
        with self.assertRaises(a.Denied): self.signin(*creds[i])
        self.assertEqual(self.find_actor(self.signin(*creds[1-i])),self.actor)
        with self.engine.connect() as c:
            self.assertEqual(c.execute(sa.select(a.audit.c.outcome).where(
                a.audit.c.actor==self.actor,a.audit.c.action=='retire')).scalars().all(),['allowed'])

    def test_rollback(self):
        second,_,req=self.pair()
        proof=replace(self.ceremony(second,req=req[0]).consume(),retire=True)
        with self.engine.begin() as c:
            a._change(c,req[0],f.ORIGIN,proof,False,True)
            c.rollback()
        self.assertCountEqual(self.active(),[second,self.subject])
        for r in req:self.assertEqual(self.use(r),self.actor)
        with self.engine.connect() as c:
            self.assertIsNone(c.scalar(sa.select(a.audit.c.id).where(
                a.audit.c.actor==self.actor,a.audit.c.action=='retire')))

    def test_fresh_race(self):
        second=str(uuid4())
        self.change(self.ceremony(second,True),replacing=True)
        gate=Barrier(2,timeout=10)
        def login(_):
            gate.wait()
            try:return a.login(self.engine,f.fixture(second,'second.invalid'),self.workspace,self.session)
            except a.Denied:return None
        with ThreadPoolExecutor(2) as pool:
            valid=list(filter(None,pool.map(login,[0,1])))
        self.assertEqual(len(valid),1)
        self.assertEqual(self.find_actor(valid[0]),self.actor)
        with self.assertRaises(a.Denied): self.use()

    def assert_denied_retirement(self, req, proof):
        class Dual:
            def consume(self):
                return replace(proof, retire=True)

        def snapshot(c):
            return (c.execute(sa.select(a.bindings).where(
                a.bindings.c.actor == self.actor).order_by(
                a.bindings.c.issuer, a.bindings.c.subject)).all(),
                c.execute(sa.select(a.sessions).where(
                    a.sessions.c.actor == self.actor).order_by(a.sessions.c.context)).all())

        denied = sa.select(sa.func.count()).select_from(a.audit).where(
            a.audit.c.actor.is_(None), a.audit.c.action == "binding_change",
            a.audit.c.outcome == "denied")
        allowed = sa.select(sa.func.count()).select_from(a.audit).where(
            a.audit.c.actor == self.actor, a.audit.c.action == "retire",
            a.audit.c.outcome == "allowed")
        with self.engine.connect() as c:
            before = snapshot(c)
            counts = c.scalar(denied), c.scalar(allowed)
        with self.assertRaises(a.Denied):
            a.change_binding(self.engine, req, trusted_origin=f.ORIGIN,
                             ceremony=Dual(), replace=False, retire=True)
        with self.engine.connect() as c:
            self.assertEqual(snapshot(c), before)
            self.assertEqual(c.scalar(denied), counts[0] + 1)
            self.assertEqual(c.scalar(allowed), counts[1])
        self.assertEqual(self.use(req), self.actor)

    def test_same_key_different_adapter_record(self):
        class ProviderIdentity(a.Identity):
            pass

        base = self.ceremony(self.subject).consume()
        alternate = f.fixture(self.subject).authenticate()
        proof = replace(base, proposed=ProviderIdentity(alternate.issuer, alternate.subject))
        self.assert_denied_retirement(self.request, proof)
        self.assertEqual(len(self.active()), 1)
        self.assertEqual(self.use(), self.actor)

    def test_same_subject_different_issuer_is_distinct(self):
        self.change(self.ceremony(self.subject))
        session = self.signin(self.subject, "second.invalid")
        req = replace(self.request, token=session.token, context=session.context, csrf=session.csrf)
        ceremony = self.ceremony(self.subject, req=req)

        class Retirement:
            def consume(self):
                return replace(ceremony.consume(), retire=True)

        self.assertEqual(a.change_binding(self.engine, req, trusted_origin=f.ORIGIN,
                         ceremony=Retirement(), replace=False, retire=True), self.actor)
        with self.assertRaises(a.Denied):
            self.signin(self.subject)
        self.assertEqual(self.find_actor(self.signin(self.subject, "second.invalid")), self.actor)

    def test_retired_alternate_cannot_replace_survivor(self):
        candidate = str(uuid4())
        self.change(self.ceremony(candidate, True), replacing=True)
        session = self.signin(candidate, "second.invalid")
        req = replace(self.request, token=session.token, context=session.context, csrf=session.csrf)
        proof = self.ceremony(candidate, req=req).consume()
        self.assert_denied_retirement(req, replace(proof, current=proof.proposed,
                                                  proposed=proof.current))
        self.assertEqual(self.active(), [candidate])

    def test_missing_foreign_and_suspended_alternate(self):
        candidate = str(uuid4())
        self.assert_denied_retirement(self.request, self.ceremony(candidate).consume())
        foreign = self.find_actor(self.signin(candidate, "second.invalid"))
        self.assertNotEqual(foreign, self.actor)
        self.assert_denied_retirement(self.request, self.ceremony(candidate).consume())
        with self.engine.begin() as c:
            a.suspend(c, foreign)
        self.assert_denied_retirement(self.request, self.ceremony(candidate).consume())
        self.assertEqual(self.active(), [self.subject])

    def test_distinct_subject_same_issuer_never_calls_adapter_equality(self):
        class ProviderIdentity(a.Identity):
            def __eq__(self, other):
                raise AssertionError("credential comparisons must use persisted keys")

        subject = str(uuid4())
        base = self.ceremony(subject, True).consume()
        alternate = f.fixture(subject).authenticate()

        class Replacement:
            def consume(self):
                return replace(base, proposed=ProviderIdentity(alternate.issuer, alternate.subject))

        self.change(Replacement(), replacing=True)
        self.assertEqual(self.active(), [subject])
        self.assertEqual(self.find_actor(self.signin(subject)), self.actor)
        with self.assertRaises(a.Denied):
            self.signin(self.subject)
