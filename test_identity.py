"""Synthetic-only tests. The Flask app never imports or registers this adapter."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
import os
import time
import unittest
from uuid import uuid4

from server import app
from test_foundation import HAS_DB_DEPS

if HAS_DB_DEPS:
    import sqlalchemy as sa
    from terra_foundation import identity as auth
    from terra_foundation.db import build_engine

ORIGIN = "https://accounts.invalid"


class Synthetic:
    """Single-use adapter for an explicitly isolated test app only."""

    def __init__(self, config, subject, issuer="fixture.invalid"):
        if (type(config) is not dict or set(config) != {"TESTING", "TERRA_SYNTHETIC", "ENV"}
                or config["TESTING"] is not True or config["TERRA_SYNTHETIC"] is not True
                or config["ENV"] != "test"):
            raise RuntimeError("test fixture disabled")
        self.identity = auth.Identity(issuer, subject)
        # Fake validation outcomes, never a token parser or a provider SDK.
        self.claims = {"issuer": issuer, "audience": "terra-test",
                       "state": "bound", "nonce": "single-use", "expires": 101}
        self.used = False

    def authenticate(self):
        if self.used:
            raise auth.Denied()
        self.used = True
        if (self.identity.issuer not in {"fixture.invalid", "second.invalid"}
                or self.claims.get("issuer") != self.identity.issuer
                or self.claims.get("audience") != "terra-test"
                or self.claims.get("state") != "bound"
                or self.claims.get("nonce") != "single-use"
                or self.claims.get("expires", 0) <= 100):
            raise auth.Denied()
        return self.identity


def fixture(subject, issuer="fixture.invalid"):
    return Synthetic({"TESTING": True, "TERRA_SYNTHETIC": True, "ENV": "test"}, subject, issuer)


class Exposure(unittest.TestCase):
    def test_no_authentication_surface(self):
        for config in ({}, app.config, {"TESTING": True},
                       {"TESTING": True, "TERRA_SYNTHETIC": True, "ENV": "production"}):
            with self.assertRaises(RuntimeError):
                Synthetic(config, "alice")
        with app.test_client() as client:
            for path in ("/api/v1/session", "/api/mock-login", "/test_identity.py",
                         "/terra_foundation/identity.py", "/terra_foundation/account-context.mjs"):
                self.assertIn(client.get(path).status_code, (403, 404))
                self.assertIn(client.post(path).status_code, (403, 404, 405))


@unittest.skipUnless(HAS_DB_DEPS and os.environ.get("TERRA_RUN_DB_TESTS") == "1",
                     "Only run against a migrated disposable database")
class IdentityDB(unittest.TestCase):
    def setUp(self):
        self.engine = build_engine()
        self.addCleanup(self.engine.dispose)
        self.workspace = uuid4()
        self.subject = str(uuid4())
        self.session = auth.login(self.engine, fixture(self.subject), self.workspace)
        self.request = auth.RequestContext(self.session.token, self.session.csrf,
                                           self.session.context, self.workspace, ORIGIN)
        self.actor = self.find_actor(self.session)
        self.resource = auth.Resource(uuid4(), self.workspace, self.actor)
        self.seed("owner")

    def find_actor(self, session):
        with self.engine.connect() as c:
            return c.scalar(sa.select(auth.sessions.c.actor).where(
                auth.sessions.c.context == session.context))

    def seed(self, role, lifetime=3600):
        # Test setup only. The runtime has no grant creation endpoint.
        with self.engine.begin() as c:
            c.execute(auth.grants.insert().values(actor=self.actor, workspace=self.workspace,
                resource=self.resource.id, role=role, revoked=False,
                expires=auth._now(c) + timedelta(seconds=lifetime)))

    def use(self, request=None, resource=None, action="default", operation=None):
        return auth.execute(self.engine, self.request if request is None else request,
            trusted_origin=ORIGIN, action=auth.Action.EDIT_OWN if action == "default" else action,
            resolve=lambda c: resource or self.resource,
            operation=operation or (lambda c, actor, r: actor))

    def test_invalid_provider_outcomes_never_create_session(self):
        def count():
            with self.engine.connect() as c:
                return c.scalar(sa.select(sa.func.count()).select_from(auth.sessions)
                                .where(auth.sessions.c.workspace == self.workspace))
        before = count()
        for key, value in (("issuer", "foreign.invalid"), ("audience", "other"),
                           ("state", "other"), ("nonce", "other"), ("expires", 100)):
            adapter = fixture(str(uuid4()))
            adapter.claims[key] = value
            with self.assertRaises(auth.Denied):
                auth.login(self.engine, adapter, self.workspace)
        self.assertEqual(count(), before)

    def test_immutable_issuer_subject(self):
        again = auth.login(self.engine, fixture(self.subject), self.workspace)
        other = auth.login(self.engine, fixture(self.subject, "second.invalid"), self.workspace)
        self.assertEqual(self.find_actor(again), self.actor)
        self.assertNotEqual(self.find_actor(other), self.actor)
        for values in (dict(id=uuid4()), dict(subject="substitute"), dict(issuer="changed")):
            with self.assertRaises(sa.exc.DBAPIError), self.engine.begin() as c:
                c.execute(auth.principals.update().where(auth.principals.c.id == self.actor)
                          .values(**values))

    def test_fixation_replay_and_rotation(self):
        adapter = fixture(self.subject)
        fresh = auth.login(self.engine, adapter, self.workspace, self.session)
        for name in ("token", "context", "csrf"):
            self.assertNotEqual(getattr(fresh, name), getattr(self.session, name))
        with self.assertRaises(auth.Denied):
            auth.login(self.engine, adapter, self.workspace)
        with self.assertRaises(auth.Denied):
            self.use()
        with self.assertRaises(auth.Denied):
            auth.login(self.engine, fixture(self.subject), self.workspace,
                       replace(fresh, token="caller-selected"))

    def test_cross_account_and_workspace(self):
        self.assertEqual(self.use(), self.actor)
        for change in (dict(owner=uuid4()), dict(workspace=uuid4()), dict(id=uuid4())):
            with self.assertRaises(auth.Denied):
                self.use(resource=replace(self.resource, **change))
        with self.assertRaises(auth.Denied):
            self.use(replace(self.request, workspace=uuid4()))

    def test_switch_rejects_old_queue_with_new_cookie(self):
        other = auth.login(self.engine, fixture(str(uuid4())), self.workspace, self.session)
        self.assertNotEqual(self.actor, self.find_actor(other))
        for req in (self.request, replace(self.request, token=other.token, csrf=other.csrf),
                    replace(self.request, token=other.token, csrf=other.csrf, context=other.context)):
            with self.assertRaises(auth.Denied):
                self.use(req)

    def test_csrf_and_origin(self):
        for change in (dict(csrf=""), dict(csrf="foreign"), dict(origin="null"),
                       dict(origin=ORIGIN + ".elsewhere"), dict(context=uuid4()),
                       dict(token="invalid")):
            with self.assertRaises(auth.Denied):
                self.use(replace(self.request, **change))

    def test_anonymous_and_privilege_escalation(self):
        with self.assertRaises(auth.Denied):
            auth.execute(self.engine, None, trusted_origin=ORIGIN, action=auth.Action.READ_OWN,
                         resolve=lambda c: self.fail(), operation=lambda *a: self.fail())
        for action in (None, "admin", "edit_own", auth.Action.CERTIFY,
                       auth.Action.ASSIGN, auth.Action.REVIEW):
            with self.assertRaises(auth.Denied):
                self.use(action=action, operation=lambda *a: self.fail())

    def test_independent_review(self):
        self.seed("reviewer")
        eligible = replace(self.resource, owner=uuid4(), independent=True,
                           qualified=True, consented=True, assigned=self.actor)
        self.assertEqual(self.use(resource=eligible, action=auth.Action.REVIEW), self.actor)
        for change in (dict(owner=self.actor), dict(qualified=False), dict(consented=False),
                       dict(independent=False), dict(assigned=uuid4()),
                       dict(contributors=frozenset([self.actor]))):
            with self.assertRaises(auth.Denied):
                self.use(resource=replace(eligible, **change), action=auth.Action.REVIEW)

    def test_expired_grant_and_separation(self):
        self.seed("reviewer", -1)
        self.seed("coordinator")
        self.seed("certifier")
        r = replace(self.resource, owner=uuid4(), assigned=self.actor,
                    qualified=True, consented=True, independent=True)
        with self.assertRaises(auth.Denied):
            self.use(resource=r, action=auth.Action.REVIEW)
        for action in (auth.Action.ASSIGN, auth.Action.CERTIFY):
            with self.assertRaises(auth.Denied):
                self.use(resource=replace(r, assigned=uuid4()), action=action)

    def test_no_self_appointment_or_dual_authority(self):
        self.seed("coordinator")
        proposed = replace(self.resource, owner=uuid4(), independent=True, assigned=uuid4())
        self.assertEqual(self.use(resource=proposed, action=auth.Action.ASSIGN), self.actor)
        with self.assertRaises(auth.Denied):
            self.use(resource=replace(proposed, assigned=self.actor), action=auth.Action.ASSIGN)
        self.seed("certifier")
        with self.assertRaises(auth.Denied):
            self.use(resource=proposed, action=auth.Action.ASSIGN)

    def test_expiry_after_resource_wait(self):
        from unittest.mock import patch
        with self.engine.connect() as c:
            before = auth._now(c)
        after = before + timedelta(minutes=31)
        with patch.object(auth, "_now", side_effect=[before, before, after, after]):
            with self.assertRaises(auth.Denied):
                self.use(operation=lambda *a: self.fail("expired operation"))

    def test_expiry_and_suspension(self):
        for column in ("idle_until", "expires"):
            with self.engine.begin() as c:
                c.execute(auth.sessions.update().where(auth.sessions.c.context == self.session.context)
                          .values(**{column: auth._now(c) - timedelta(seconds=1)}))
            with self.assertRaises(auth.Denied):
                self.use()
            self.session = auth.login(self.engine, fixture(self.subject), self.workspace)
            self.request = replace(self.request, token=self.session.token, csrf=self.session.csrf,
                                   context=self.session.context)
        with self.engine.begin() as c:
            auth.suspend(c, self.actor)
        with self.assertRaises(auth.Denied):
            self.use()
        with self.assertRaises(auth.Denied):
            auth.login(self.engine, fixture(self.subject), self.workspace)

    def test_audit_minimization_and_rollback(self):
        self.assertEqual(set(auth.audit.c.keys()), {"id", "occurred", "actor", "action", "outcome"})
        self.use()
        with self.assertRaises(auth.Denied):
            self.use(action="private note")
        with self.assertRaises(RuntimeError):
            self.use(operation=lambda *args: self._abort())
        with self.engine.connect() as c:
            rows = c.execute(sa.select(auth.audit).where(auth.audit.c.actor == self.actor)).all()
            self.assertEqual(sorted(r.action for r in rows), ["edit_own", "login"])
            self.assertTrue(c.scalar(sa.select(sa.func.count()).select_from(auth.audit).where(
                auth.audit.c.actor.is_(None), auth.audit.c.action == "unknown",
                auth.audit.c.outcome == "denied")))
            for private in (self.session.token, self.session.csrf, self.subject, "private note"):
                self.assertNotIn(private, repr(rows))

    @staticmethod
    def _abort():
        raise RuntimeError("synthetic rollback")

    def revoke(self, c, kind):
        if kind == "session":
            auth.revoke_session(c, self.actor, self.session.context)
        else:
            auth.revoke_grant(c, self.actor, self.workspace, self.resource.id, "owner")

    def wait_for_block(self, c):
        # Observe the actual PostgreSQL wait edge. No timing assumptions about worker startup.
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            if c.scalar(sa.text("SELECT EXISTS (SELECT 1 FROM pg_stat_activity "
                                "WHERE pg_backend_pid() = ANY(pg_blocking_pids(pid)))")):
                return
            c.execute(sa.text("SELECT pg_stat_clear_snapshot()"))
        self.fail("second transaction never blocked on the authority guard")

    def revoke_first(self, kind):
        with ThreadPoolExecutor(1) as pool:
            with self.engine.begin() as c:
                self.revoke(c, kind)
                waiting = pool.submit(self.use, operation=lambda *a: self.fail("stale write"))
                self.wait_for_block(c)
            with self.assertRaises(auth.Denied):
                waiting.result(timeout=10)
        if kind == "grant":
            fresh = auth.login(self.engine, fixture(self.subject), self.workspace)
            with self.assertRaises(auth.Denied):
                self.use(replace(self.request, token=fresh.token, csrf=fresh.csrf, context=fresh.context))

    def write_first(self, kind):
        def revoke():
            with self.engine.begin() as c:
                self.revoke(c, kind)

        with ThreadPoolExecutor(1) as pool:
            def protected(c, actor, resource):
                waiting = pool.submit(revoke)
                self.wait_for_block(c)
                return waiting
            self.use(operation=protected).result(timeout=10)
        with self.assertRaises(auth.Denied):
            self.use()

    def test_session_revocation_first(self):
        self.revoke_first("session")

    def test_grant_revocation_first(self):
        self.revoke_first("grant")

    def test_session_use_first(self):
        self.write_first("session")

    def test_grant_use_first(self):
        self.write_first("grant")
