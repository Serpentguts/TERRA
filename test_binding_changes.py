"""Synthetic PostgreSQL identity ceremonies. No HTTP routes or provider credentials."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
import os
from threading import Barrier
import unittest
from uuid import uuid4

import test_identity as fixtures

if fixtures.HAS_DB_DEPS:
    import sqlalchemy as sa
    from terra_foundation import identity as auth
    from terra_foundation.schema import observations


class Ceremony:
    def __init__(self, existing, candidate, req, when, replacing=False):
        self.existing = existing
        self.candidate = candidate
        self.req = req
        self.when = when
        self.replacing = replacing

    def consume(self):
        return auth.VerifiedChange(self.existing.authenticate(), self.candidate.authenticate(),
                                   self.req.context, self.req.workspace, self.replacing, self.when)


@unittest.skipUnless(fixtures.HAS_DB_DEPS and os.environ.get("TERRA_RUN_DB_TESTS") == "1",
                     "Requires migrated disposable DB")
class BindingChanges(unittest.TestCase):
    setUp = fixtures.IdentityDB.setUp
    find_actor = fixtures.IdentityDB.find_actor
    use = fixtures.IdentityDB.use
    seed = fixtures.IdentityDB.seed

    def ceremony(self, subject, replacing=False, old=None, req=None):
        with self.engine.connect() as c:
            now = auth._now(c)
        return Ceremony(fixtures.fixture(old or self.subject),
                        fixtures.fixture(subject, "second.invalid"),
                        req or self.request, now, replacing)

    def change(self, ceremony, req=None, replacing=False):
        return auth.change_binding(self.engine, req or self.request,
            trusted_origin=fixtures.ORIGIN, ceremony=ceremony, replace=replacing)

    def signin(self, subject, issuer="fixture.invalid"):
        return auth.login(self.engine, fixtures.fixture(subject, issuer), self.workspace)

    def test_link_preserves_principal_and_revokes_sessions(self):
        candidate = str(uuid4())
        other_session = self.signin(self.subject)
        proof = self.ceremony(candidate)
        self.assertEqual(self.change(proof), self.actor)
        with self.assertRaises(auth.Denied):
            self.change(proof)
        with self.assertRaises(auth.Denied):
            self.use()
        with self.engine.connect() as c:
            self.assertTrue(c.scalar(sa.select(auth.sessions.c.revoked).where(
                auth.sessions.c.context == other_session.context)))
        for session in (self.signin(self.subject), self.signin(candidate, "second.invalid")):
            self.assertEqual(self.find_actor(session), self.actor)

    def test_replace_preserves_record_and_ownership(self):
        key = self.resource.id
        candidate = str(uuid4())
        with self.engine.begin() as c:
            c.execute(observations.insert().values(id=key, owner_ref="legacy", client_id=str(key),
                observed_on=auth._now(c).date(), organism_group="plant",
                organism_name="grass", notes="untouched", privacy="hidden"))
            with self.assertRaises(auth.Denied):
                auth.observation_owner(c, key)
            c.execute(auth.owners.insert().values(observation_id=key, actor=self.actor))
            query = sa.select(observations).where(observations.c.id == key)
            before = c.execute(query).one()
        self.change(self.ceremony(candidate, True), replacing=True)
        with self.assertRaises(auth.Denied):
            self.signin(self.subject)
        with self.assertRaises(auth.Denied):
            self.use()
        fresh = self.signin(candidate, "second.invalid")
        self.assertEqual(self.find_actor(fresh), self.actor)
        with self.engine.connect() as c:
            self.assertEqual(c.execute(query).one(), before)
            self.assertEqual(auth.observation_owner(c, key), self.actor)
        self.assertEqual(self.use(replace(self.request, token=fresh.token, csrf=fresh.csrf,
                                          context=fresh.context)), self.actor)
        with self.assertRaises(sa.exc.DBAPIError), self.engine.begin() as c:
            c.execute(auth.owners.update().where(auth.owners.c.observation_id == key)
                      .values(actor=uuid4()))

    def test_collision_does_not_move_or_retire_existing_binding(self):
        other = self.signin(self.subject, "second.invalid")
        with self.assertRaises(auth.Denied):
            self.change(self.ceremony(self.subject, True), replacing=True)
        self.assertEqual(self.use(), self.actor)
        self.assertNotEqual(self.find_actor(other), self.actor)

    def test_reject_changed_intent_scope_and_expiry(self):
        candidate = str(uuid4())
        for req in (replace(self.request, context=uuid4()), replace(self.request, workspace=uuid4()),
                    replace(self.request, origin="https://other.invalid"),
                    replace(self.request, csrf="bad"), replace(self.request, token="bad")):
            with self.assertRaises(auth.Denied):
                self.change(self.ceremony(candidate), req)
        with self.assertRaises(auth.Denied):
            self.change(self.ceremony(candidate), replacing=True)
        for delta in (-301, 300):
            proof = self.ceremony(candidate)
            proof.when += timedelta(seconds=delta)
            with self.assertRaises(auth.Denied):
                self.change(proof)
        with self.engine.connect() as c:
            self.assertIsNone(auth._binding(c, auth.Identity("second.invalid", candidate)))

    def test_both_proofs_required_and_no_victim_session_substitution(self):
        victim = str(uuid4())
        self.signin(victim)
        for which in ("existing", "candidate"):
            proof = self.ceremony(str(uuid4()))
            getattr(proof, which).claims["nonce"] = "wrong"
            with self.assertRaises(auth.Denied):
                self.change(proof)
        with self.assertRaises(auth.Denied):
            self.change(self.ceremony(str(uuid4()), old=victim))
        self.assertEqual(self.use(), self.actor)

    def test_revoked_session_cannot_link(self):
        proof = self.ceremony(str(uuid4()))
        with self.engine.begin() as c:
            auth.revoke_session(c, self.actor, self.session.context)
        with self.assertRaises(auth.Denied):
            self.change(proof)

    def test_retired_binding_cannot_be_reclaimed(self):
        replacement = str(uuid4())
        self.change(self.ceremony(replacement, True), replacing=True)
        actor = str(uuid4())
        fresh = self.signin(actor)
        req = replace(self.request, token=fresh.token, context=fresh.context, csrf=fresh.csrf)
        proof = self.ceremony(self.subject, old=actor, req=req)
        proof.candidate = fixtures.fixture(self.subject)
        with self.assertRaises(auth.Denied):
            self.change(proof, req)

    def test_competing_linkers_have_one_winner(self):
        candidate, second = str(uuid4()), str(uuid4())
        other = self.signin(second)
        other_req = replace(self.request, token=other.token, csrf=other.csrf, context=other.context)
        barrier = Barrier(2, timeout=10)

        def attempt(pair):
            req, old = pair
            proof = self.ceremony(candidate, old=old, req=req)
            barrier.wait()
            try:
                return self.change(proof, req)
            except auth.Denied:
                return None

        with ThreadPoolExecutor(2) as pool:
            winners = list(filter(None, pool.map(attempt, [(self.request, self.subject),
                                                            (other_req, second)])))
        self.assertEqual(winners, [self.find_actor(self.signin(candidate, "second.invalid"))])

    def test_replayed_revocation_preserves_fresh_session(self):
        with self.engine.begin() as c:
            self.assertTrue(auth.revoke_grant(c, self.actor, self.workspace, self.resource.id, "owner"))
        fresh = self.signin(self.subject)
        with self.engine.begin() as c:
            self.assertFalse(auth.revoke_grant(c, self.actor, self.workspace, self.resource.id, "owner"))
            self.assertFalse(auth.revoke_session(c, self.actor, self.session.context))
            self.assertFalse(c.scalar(sa.select(auth.sessions.c.revoked).where(
                auth.sessions.c.context == fresh.context)))

    def test_retired_credential_is_not_fresh_authority(self):
        candidate = str(uuid4())
        self.change(self.ceremony(candidate, True), replacing=True)
        fresh = self.signin(candidate, "second.invalid")
        req = replace(self.request, token=fresh.token, context=fresh.context, csrf=fresh.csrf)
        with self.assertRaises(auth.Denied):
            self.change(self.ceremony(str(uuid4()), req=req), req)
        self.assertEqual(self.use(req), self.actor)

    def test_login_waiting_on_replacement_rechecks_retirement(self):
        import time
        from threading import Event
        started = Event()
        worker = []
        proof = self.ceremony(str(uuid4()), True).consume()

        def login():
            with self.engine.begin() as other:
                worker.append(other.scalar(sa.text("SELECT pg_backend_pid()")))
                started.set()
                return auth._issue(other, fixtures.fixture(self.subject).authenticate(),
                                   self.workspace, None)

        with ThreadPoolExecutor(1) as pool:
            with self.engine.begin() as c:
                auth._guard(c, self.actor, exclusive=True)
                task = pool.submit(login)
                self.assertTrue(started.wait(10))
                deadline = time.monotonic() + 10
                while not c.scalar(sa.text(
                        "SELECT pg_backend_pid() = ANY(pg_blocking_pids(:worker))"),
                        {"worker": worker[0]}):
                    if time.monotonic() > deadline:
                        self.fail("login did not reach the principal guard")
                auth._change(c, self.request, fixtures.ORIGIN, proof, True)
            with self.assertRaises(auth.Denied):
                task.result(timeout=10)
