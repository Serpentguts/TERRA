"""Run from the candidate root in a disposable migrated DB only, with TERRA_RUN_DB_TESTS=1."""
import os,unittest
from dataclasses import replace
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
import test_identity as fixtures
from terra_foundation import identity as auth
import sqlalchemy as sa

@unittest.skipUnless(os.environ.get('TERRA_RUN_DB_TESTS')=='1','disposable only')
class Review(unittest.TestCase):
    setUp=fixtures.IdentityDB.setUp
    find_actor=fixtures.IdentityDB.find_actor
    use=fixtures.IdentityDB.use
    seed=fixtures.IdentityDB.seed
    wait_for_block=fixtures.IdentityDB.wait_for_block

    def test_parallel_identity_resolution(self):
        subject=str(uuid4())
        def login(_):
            return self.find_actor(auth.login(self.engine, fixtures.fixture(subject),self.workspace))
        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(len(set(pool.map(login,range(4)))),1)

    def test_suspension_wins(self):
        with ThreadPoolExecutor(1) as pool:
            with self.engine.begin() as c:
                auth.suspend(c,self.actor)
                task=pool.submit(self.use)
                self.wait_for_block(c)
            with self.assertRaises(auth.Denied):
                task.result(timeout=10)
        with self.assertRaises(auth.Denied):
            auth.login(self.engine,fixtures.fixture(self.subject),self.workspace)

    def test_rotation_one_winner(self):
        def rotate(_):
            try:
                auth.login(self.engine,fixtures.fixture(self.subject),self.workspace,self.session)
                return True
            except auth.Denied:
                return False
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(rotate,range(2))),1)

    def test_switch_after_suspension(self):
        with self.engine.begin() as c:
            auth.suspend(c,self.actor)
        # A fresh independently authenticated B should be able to replace a dead A.
        other=auth.login(self.engine,fixtures.fixture(str(uuid4())),self.workspace,self.session)
        self.assertNotEqual(self.find_actor(other),self.actor)

    def test_provider_transition_requires_explicit_link(self):
        second=auth.login(self.engine,fixtures.fixture(self.subject,'second.invalid'),self.workspace)
        self.assertNotEqual(self.find_actor(second),self.actor)
        req=replace(self.request,token=second.token,csrf=second.csrf,context=second.context)
        with self.assertRaises(auth.Denied):
            self.use(req)

    def test_wrong_context_does_not_resolve(self):
        with self.assertRaises(auth.Denied):
            auth.execute(self.engine,replace(self.request,context=uuid4()),trusted_origin=fixtures.ORIGIN,
                action=auth.Action.READ_OWN,resolve=lambda c:self.fail(),operation=lambda *a:self.fail())

    def test_reviewer_role_overlap(self):
        self.seed("reviewer")
        self.seed("coordinator")
        r=replace(self.resource,owner=uuid4(),assigned=self.actor,independent=True,
                  qualified=True,consented=True)
        with self.assertRaises(auth.Denied):
            self.use(resource=r,action=auth.Action.REVIEW)

    def test_null_scope_rejected(self):
        with self.assertRaises(sa.exc.IntegrityError),self.engine.begin() as c:
            c.execute(auth.grants.update().where(auth.grants.c.actor==self.actor).values(workspace=None))

    def test_invalid_authority_change_does_not_revoke_unrelated_session(self):
        with self.engine.begin() as c:
            auth.revoke_grant(c,self.actor,uuid4(),uuid4(),'owner')
        self.assertEqual(self.use(),self.actor)

    def test_audit_outcome_on_unknown_session(self):
        with self.engine.begin() as c:
            auth.revoke_session(c,self.actor,uuid4())
        with self.engine.connect() as c:
            events=c.execute(sa.select(auth.audit.c.outcome).where(auth.audit.c.actor==self.actor,
                auth.audit.c.action=='session')).scalars().all()
        self.assertNotIn('revoked',events)

if __name__=='__main__':
    unittest.main(verbosity=2)
