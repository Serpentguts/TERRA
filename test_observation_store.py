"""Only migrated disposable PostgreSQL. No public endpoints or real identity."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
import os
from threading import Barrier, Event
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

import test_identity as f

if f.HAS_DB_DEPS:
    import sqlalchemy as sa
    from terra_foundation import identity as a, observation_store as st, services
    from terra_foundation.schema import observations, reviews, rewards
    from terra_foundation.validation import ReviewStatus


@unittest.skipUnless(f.HAS_DB_DEPS and os.getenv("TERRA_RUN_DB_TESTS") == "1", "Disposable DB only")
class ObservationCommands(unittest.TestCase):
    find_actor = f.IdentityDB.find_actor
    seed = f.IdentityDB.seed

    def setUp(self):
        f.IdentityDB.setUp(self)
        self.grant(self.actor, self.workspace)
        self.confirmed = {}
        self.store = st.Store(self.engine, trusted_origin=f.ORIGIN, synthetic_approvals=self.confirmed.get)
        self.facts = st.Facts(date(2025, 1, 1), "plant", " Grass ", "private\r\nnotes")
        self.create = st.Command(uuid4(), "create", facts=self.facts, privacy="hidden")
        self.point = st.Point.from_decimal(Decimal("12.50000"), Decimal("45.0"))
        self.exact = replace(self.create, privacy="exact", point=self.point)

    def grant(self, actor, workspace):
        with self.engine.begin() as c:
            c.execute(a.grants.insert().values(actor=actor, workspace=workspace, resource=workspace,
                role="owner", revoked=False, expires=a._now(c) + timedelta(hours=1)))

    def login(self, subject=None, workspace=None):
        session = a.login(self.engine, f.fixture(subject or self.subject), workspace or self.workspace)
        return a.RequestContext(session.token, session.csrf, session.context, session.workspace, f.ORIGIN)

    def approve(self, cmd):
        with self.engine.connect() as c:
            now = a._now(c)
        event = uuid4()
        self.confirmed[event] = st.Approval(event, self.actor, self.workspace, self.request.context,
                                            cmd.normalized(), now, now + timedelta(minutes=4))
        return event

    def submit(self, cmd, event=None, req=None):
        return self.store.submit(req or self.request, cmd, consent_event=event)

    def change(self, ref, action, **kw):
        return st.Command(uuid4(), action, ref.observation_id, ref.revision, **kw)

    def read(self, ref):
        return self.store.read(self.request, ref.observation_id)

    def race(self, commands):
        requests = [self.login() for _ in commands]
        gate = Barrier(len(commands), timeout=15)

        def attempt(i):
            gate.wait()
            try:
                return self.submit(commands[i], req=requests[i])
            except st.Conflict as exc:
                return type(exc)

        with ThreadPoolExecutor(len(commands)) as pool:
            return list(pool.map(attempt, range(len(commands))))

    def test_four_simultaneous_creates_and_lost_response(self):
        results = self.race([self.create] * 4)
        self.assertEqual(len(set(results)), 1)
        self.assertEqual(self.store.lookup(self.request, self.create.operation), results[0])
        self.assertEqual(self.submit(replace(self.create, facts=self.facts.normalized())), results[0])
        self.assertEqual(self.read(results[0].result).facts, self.facts.normalized())
        self.assertEqual(results[0].result.revision, 1)

    def test_simultaneous_conflicting_creates(self):
        other = replace(self.create, facts=replace(self.facts, notes="different"))
        results = self.race([self.create, other])
        self.assertEqual(results.count(st.Conflict), 1)
        winner = 1 - results.index(st.Conflict)
        self.assertEqual(self.read(results[winner].result).facts,
                         (self.create, other)[winner].facts.normalized())
        with self.assertRaises(st.Conflict):
            self.submit(replace(self.create, privacy="approximate"))

    def test_edit_race_and_changed_intent(self):
        ref = self.submit(self.create).result
        edits = [self.change(ref, "edit", facts=replace(self.facts, notes=x)) for x in ("one", "two")]
        result = self.race(edits)
        self.assertEqual(result.count(st.Stale), 1)
        i = 1 - result.index(st.Stale)
        self.assertEqual(self.submit(edits[i]), result[i])
        self.assertEqual(self.read(ref).ref.revision, 2)
        with self.assertRaises(st.Conflict):
            self.submit(replace(edits[i], expected=2))
        with self.assertRaises(st.Conflict):
            self.submit(replace(edits[i], operation=self.create.operation))
        with self.assertRaises(st.Conflict):
            self.submit(self.create)

    def test_owner_and_workspace_isolation(self):
        ref = self.submit(self.create).result
        for req in (self.login(str(uuid4())), self.login(workspace=uuid4())):
            self.grant(self.find_actor(req), req.workspace)
            with self.assertRaises(a.Denied):
                self.store.read(req, ref.observation_id)
            with self.assertRaises(a.Denied):
                self.store.lookup(req, self.create.operation)
            for change in (self.change(ref, "withdraw"), self.change(ref, "edit", facts=self.facts),
                           self.change(ref, "privacy", privacy="approximate")):
                with self.assertRaises(a.Denied):
                    self.submit(change, req=req)
            self.assertNotEqual(self.submit(self.create, req=req).result, ref)
        self.assertEqual(self.read(ref).ref, ref)

    def test_explicit_workspace_grant_and_csrf(self):
        with self.assertRaises(a.Denied):
            self.submit(self.create, req=replace(self.request, csrf="incorrect"))
        with self.engine.begin() as c:
            a.revoke_grant(c, self.actor, self.workspace, self.workspace, "owner")
        with self.assertRaises(a.Denied):
            self.submit(self.create, req=self.login())

    def test_location_terms_and_replay(self):
        event = self.approve(self.exact)
        proof = self.confirmed[event]
        for changed in (dict(actor=uuid4()), dict(workspace=uuid4()), dict(context=uuid4()),
                        dict(purpose="export"), dict(destination="other"), dict(event=uuid4()),
                        dict(expires=proof.issued + timedelta(minutes=6)),
                        dict(issued=proof.issued - timedelta(minutes=2), expires=proof.issued)):
            self.confirmed[event] = replace(proof, **changed)
            with self.assertRaises(a.Denied):
                self.submit(self.exact, event)
        self.confirmed[event] = proof
        for cmd in (replace(self.exact, operation=uuid4()),
                    replace(self.exact, facts=replace(self.facts, notes="changed")),
                    replace(self.exact, point=st.Point(self.point.x + 1, self.point.y)),
                    replace(self.exact, point=st.Point(self.point.y, self.point.x))):
            with self.assertRaises(a.Denied):
                self.submit(cmd, event)
        with self.assertRaises(a.Denied):
            self.submit(self.exact, event, self.login())
        with self.assertRaises(a.Denied):
            st.Store(self.engine, trusted_origin=f.ORIGIN).submit(self.request, self.exact,
                                                                 consent_event=event)
        receipt = self.submit(self.exact, event)
        self.assertEqual(self.read(receipt.result).point, self.point)
        self.confirmed.clear()
        self.assertEqual(self.submit(self.exact, event), receipt)
        with self.assertRaises(st.Conflict):
            self.submit(self.exact, uuid4())

    def test_reused_event_even_with_inconsistent_fixture(self):
        event = self.approve(self.exact)
        receipt = self.submit(self.exact, event)
        other = replace(self.exact, operation=uuid4())
        self.confirmed[event] = replace(self.confirmed[event], intent=other.normalized())
        with self.assertRaises(st.Conflict):
            self.submit(other, event)
        with self.assertRaises(a.Denied):
            self.store.lookup(self.request, other.operation)
        self.assertEqual(self.read(receipt.result).ref, receipt.result)

    def test_exact_race_single_consumption(self):
        event = self.approve(self.exact)
        gate = Barrier(2, timeout=10)

        def run(_):
            gate.wait()
            return self.submit(self.exact, event)

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(len(set(pool.map(run, range(2)))), 1)
        with self.engine.connect() as c:
            self.assertEqual(c.scalar(sa.select(sa.func.count()).select_from(st.revisions).where(
                st.revisions.c.consent_event == event)), 1)

    def test_privacy_fence(self):
        event = self.approve(self.exact)
        ref = self.submit(self.exact, event).result
        hide = self.change(ref, "privacy", privacy="hidden")
        newer = self.submit(hide).result
        self.assertIsNone(self.read(ref).point)
        for stale in (self.change(ref, "edit", facts=self.facts),
                      self.change(ref, "privacy", privacy="exact", point=self.point)):
            with self.assertRaises(st.Stale):
                self.submit(stale)
        with self.assertRaises(st.Conflict):
            self.submit(self.exact, event)
        restore = self.change(newer, "privacy", privacy="exact", point=self.point)
        with self.assertRaises(a.Denied):
            self.submit(restore, event)
        with self.assertRaises(a.Denied):
            self.submit(restore)
        self.assertEqual(self.submit(restore, self.approve(restore)).result.revision, 3)

    def test_withdrawal_is_terminal(self):
        event = self.approve(self.exact)
        ref = self.submit(self.exact, event).result
        withdraw = self.change(ref, "withdraw")
        tombstone = self.submit(withdraw)
        self.assertEqual(self.submit(withdraw), tombstone)
        self.assertEqual(self.store.lookup(self.request, withdraw.operation), tombstone)
        with self.assertRaises(a.Denied):
            self.read(ref)
        with self.assertRaises(st.Conflict):
            self.submit(self.exact, event, self.login())
        with self.assertRaises(st.Conflict):
            self.submit(self.change(tombstone.result, "edit", facts=self.facts))
        with self.engine.connect() as c:
            row = c.execute(sa.select(observations.c.location, observations.c.notes,
                                      observations.c.privacy).where(
                observations.c.id == ref.observation_id)).one()
            self.assertEqual(tuple(row), (None, "", "hidden"))

    def test_retired_receipt(self):
        self.submit(self.create)
        with self.engine.begin() as c:
            c.execute(st.revisions.update().where(st.revisions.c.actor == self.actor).values(
                committed=a._now(c) - timedelta(days=91)))
        self.assertIsNone(self.store.lookup(self.request, self.create.operation).result)
        with self.assertRaises(st.Conflict):
            self.submit(self.create)

    def test_rollback_including_audit_and_consent(self):
        event = self.approve(self.exact)
        original = a._record

        def fail(*args):
            original(*args)
            raise RuntimeError("synthetic interruption")

        with patch.object(a, "_record", fail), self.assertRaises(RuntimeError):
            self.submit(self.exact, event)
        with self.engine.connect() as c:
            for table in (a.owners, st.operations, st.revisions):
                self.assertIsNone(c.scalar(sa.select(table.c.actor).where(table.c.actor == self.actor)))
            self.assertIsNone(c.scalar(sa.select(a.audit.c.id).where(
                a.audit.c.actor == self.actor, a.audit.c.action.like("observation%"))))
        self.assertEqual(self.submit(self.exact, event).result.revision, 1)

    def test_science_and_legacy_boundaries(self):
        ref = self.submit(self.create).result
        with self.engine.begin() as c:
            self.assertEqual(a.observation_owner(c, ref.observation_id), self.actor)
            with self.assertRaises(ValueError):
                services.record_review(c, observation_id=ref.observation_id, reviewer_ref="review",
                    status=ReviewStatus.PENDING_REVIEW, rationale="synthetic", as_of=date.today())
            for table in (reviews, rewards):
                self.assertIsNone(c.scalar(sa.select(table.c.id).where(
                    table.c.observation_id == ref.observation_id)))
            legacy = services.create_observation(c, owner_ref=str(self.actor), client_id=str(uuid4()),
                observed_on=date.today(), organism_group="plant", organism_name="legacy",
                notes="", privacy="hidden")
        with self.assertRaises(a.Denied):
            self.store.read(self.request, legacy)

    def test_bad_values(self):
        for value in ("NaN", "180.00001", "1.000001"):
            with self.assertRaises(ValueError):
                st.Point.from_decimal(Decimal(value), Decimal("0"))
        for cmd in (replace(self.create, point=self.point), replace(self.exact, point=None),
                    replace(self.create, expected=True), replace(self.create, action="verify"),
                    replace(self.create, facts=replace(self.facts, notes="x" * 2001))):
            with self.assertRaises(ValueError):
                self.submit(cmd)

    def _wait_blocked(self, pid):
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            with self.engine.connect() as c:
                if c.scalar(sa.text("SELECT cardinality(pg_blocking_pids(:pid)) > 0"), {"pid": pid}):
                    return
            time.sleep(.01)
        self.fail("operation did not reach expected PostgreSQL lock")

    def _behind_writer(self, cmd, competing, event=None):
        # Stop after all writes but before commit. Confirm the other backend
        # actually blocks, then allow commit. Do not coordinate by sleep length.
        entered, resume, started = Event(), Event(), Event()
        original = a._record
        backend = []

        def hold(c, actor, action, outcome):
            original(c, actor, action, outcome)
            if action == "observation_edit_own" and not entered.is_set():
                backend.append(c.scalar(sa.text("select pg_backend_pid()")))
                entered.set()
                if not resume.wait(25):
                    self.fail("writer never released")

        def wait():
            started.set()
            return competing()

        with patch.object(a, "_record", hold), ThreadPoolExecutor(2) as pool:
            first = pool.submit(self.submit, cmd, event)
            try:
                self.assertTrue(entered.wait(12))
                second = pool.submit(wait)
                self.assertTrue(started.wait(10))
                deadline = time.monotonic() + 12
                while time.monotonic() < deadline:
                    with self.engine.connect() as c:
                        if c.scalar(sa.text("SELECT EXISTS(SELECT FROM pg_stat_activity "
                                            "WHERE :pid = ANY(pg_blocking_pids(pid)))"),
                                    {"pid": backend[0]}):
                            break
                    time.sleep(.01)
                else:
                    self.fail("second backend did not block on writer")
            finally:
                resume.set()
            return first.result(15), second

    def test_reader_waiting_for_restriction_never_sees_old_point(self):
        ref = self.submit(self.exact, self.approve(self.exact)).result
        other = self.login()
        result, pending = self._behind_writer(self.change(ref, "privacy", privacy="hidden"),
            lambda: self.store.read(other, ref.observation_id))
        view = pending.result()
        self.assertEqual(view.ref, result.result)
        self.assertEqual(view.privacy, "hidden")
        self.assertIsNone(view.point)

    def test_restriction_before_waiting_edit(self):
        ref = self.submit(self.exact, self.approve(self.exact)).result
        other = self.login()
        edit = self.change(ref, "edit", facts=replace(self.facts, notes="stale"))
        result, pending = self._behind_writer(self.change(ref, "privacy", privacy="hidden"),
            lambda: self.submit(edit, req=other))
        with self.assertRaises(st.Stale):
            pending.result()
        view = self.read(ref)
        self.assertEqual(view.ref, result.result)
        self.assertEqual(view.facts, self.facts.normalized())
        self.assertIsNone(view.point)

    def test_withdrawal_before_waiting_create_retry(self):
        ref = self.submit(self.create).result
        other = self.login()
        result, pending = self._behind_writer(self.change(ref, "withdraw"),
            lambda: self.submit(self.create, req=other))
        with self.assertRaises(st.Conflict):
            pending.result()
        with self.assertRaises(a.Denied):
            self.read(ref)
        self.assertEqual(result.result.revision, 2)

    def _revoke(self, c, grant):
        if grant:
            return a.revoke_grant(c, self.actor, self.workspace, self.workspace, "owner")
        return a.revoke_session(c, self.actor, self.request.context)

    def _writer_first(self, grant):
        def revoke():
            with self.engine.begin() as c:
                return self._revoke(c, grant)
        result, pending = self._behind_writer(self.create, revoke)
        self.assertTrue(pending.result())
        for op in (lambda: self.submit(self.create), lambda: self.read(result.result),
                   lambda: self.store.lookup(self.request, self.create.operation)):
            with self.assertRaises(a.Denied):
                op()
        with self.engine.connect() as c:
            self.assertEqual(a.observation_owner(c, result.result.observation_id), self.actor)

    def test_writer_before_logout(self):
        self._writer_first(False)

    def test_writer_before_permission_revocation(self):
        self._writer_first(True)

    def _revocation_first(self, grant):
        entered = Event()
        backend = []
        original = a._guard

        def observe(c, actor, **kw):
            if not kw.get("exclusive"):
                backend.append(c.scalar(sa.text("select pg_backend_pid()")))
                entered.set()
            return original(c, actor, **kw)

        with ThreadPoolExecutor(1) as pool, patch.object(a, "_guard", observe):
            with self.engine.begin() as c:
                self.assertTrue(self._revoke(c, grant))
                pending = pool.submit(self.submit, self.create)
                self.assertTrue(entered.wait(10))
                self._wait_blocked(backend[0])
            with self.assertRaises(a.Denied):
                pending.result(12)
        with self.engine.connect() as c:
            self.assertIsNone(c.scalar(sa.select(st.operations.c.operation).where(
                st.operations.c.actor == self.actor)))

    def test_logout_before_writer(self):
        self._revocation_first(False)

    def test_permission_revocation_before_writer(self):
        self._revocation_first(True)

    def test_late_expiry_rolls_back(self):
        clock = a._now
        write = st._fields
        advanced = Event()

        def after_lock(cmd):
            advanced.set()
            return write(cmd)

        with patch.object(st, "_fields", after_lock), patch.object(a, "_now",
                lambda c: clock(c) + (timedelta(minutes=31) if advanced.is_set() else timedelta())):
            with self.assertRaises(a.Denied):
                self.submit(self.create)
        with self.assertRaises(a.Denied):
            self.store.lookup(self.request, self.create.operation)

    def test_privacy_command_bound_to_target_revision_and_scope(self):
        first = self.submit(self.create).result
        other = self.submit(replace(self.create, operation=uuid4())).result
        cmd = self.change(first, "privacy", privacy="exact", point=self.point)
        event = self.approve(cmd)
        with self.assertRaises(a.Denied):
            self.submit(replace(cmd, target=other.observation_id), event)
        newer = self.submit(self.change(first, "edit", facts=self.facts)).result
        with self.assertRaises(a.Denied):
            self.submit(replace(cmd, expected=newer.revision), event)
        self.assertIsNone(self.read(first).point)
        self.assertIsNone(self.read(other).point)

    def test_revision_metadata_and_audit_minimized(self):
        ref = self.submit(self.exact, self.approve(self.exact)).result
        hide = self.change(ref, "privacy", privacy="hidden")
        done = self.submit(hide)
        self.assertEqual(self.submit(hide), done)
        with self.engine.connect() as c:
            rows = c.execute(sa.select(st.revisions).where(
                st.revisions.c.actor == self.actor).order_by(st.revisions.c.revision)).mappings().all()
            self.assertEqual([r["action"] for r in rows], ["create", "privacy"])
            self.assertEqual(set(rows[0]), {"actor", "workspace", "operation", "action",
                "observation_id", "revision", "consent_event", "committed"})
            outcomes = c.execute(sa.select(a.audit.c.outcome).where(
                a.audit.c.actor == self.actor, a.audit.c.action == "observation_edit_own")).scalars().all()
            self.assertCountEqual(outcomes, ["allowed", "allowed", "replay"])
            self.assertNotIn("notes", repr(rows))
            self.assertNotIn("12.5", repr(self.exact))

    def test_private_modules_and_routes_unavailable(self):
        with f.app.test_client() as client:
            for path in ("observation_store.py", "observations_v1.py", "science_inputs.py"):
                self.assertEqual(client.get("/terra_foundation/" + path).status_code, 404)
            for path in ("observations", "operations", "location-consents"):
                url = "/api/v1/" + path
                self.assertEqual(client.get(url).status_code, 404)
                self.assertIn(client.post(url).status_code, (404, 405))
                self.assertIn(client.patch(url + "/" + str(uuid4())).status_code, (404, 405))

    def test_extension_references_require_current_revision(self):
        from terra_foundation.science_inputs import VersionedRef, MeasurementRef, ObservationInputs
        ref = self.submit(self.create).result
        def version():
            return VersionedRef(uuid4(), 1)
        sample = ObservationInputs(ref, (version(),), version(), version(),
            (MeasurementRef(version(), version(), version()),), (version(), version()))
        self.assertTrue(self.store.is_current(self.request, sample.source))
        next_ref = self.submit(self.change(ref, "edit", facts=self.facts)).result
        self.assertFalse(self.store.is_current(self.request, sample.source))
        self.assertTrue(self.store.is_current(self.request, next_ref))
        self.submit(self.change(next_ref, "withdraw"))
        with self.assertRaises(a.Denied):
            self.store.is_current(self.request, next_ref)
        with self.assertRaises(ValueError):
            VersionedRef(uuid4(), 0)

    def test_lookup_during_uncommitted_create(self):
        other = self.login()
        entered, resume = Event(), Event()
        original = a._record

        def pause(c, actor, action, outcome):
            original(c, actor, action, outcome)
            if outcome == "allowed" and action == "observation_edit_own":
                entered.set()
                if not resume.wait(15):
                    self.fail("missing release")

        with patch.object(a, "_record", pause), ThreadPoolExecutor(1) as pool:
            pending = pool.submit(self.submit, self.create)
            try:
                self.assertTrue(entered.wait(10))
                with self.assertRaises(a.Denied):
                    self.store.lookup(other, self.create.operation)
            finally:
                resume.set()
            done = pending.result(10)
        self.assertEqual(self.store.lookup(other, self.create.operation), done)
        self.assertEqual(self.submit(self.create, req=other), done)

    def test_point_precision_independent_of_decimal_context(self):
        from decimal import localcontext
        with localcontext() as ctx:
            ctx.prec = 3
            point = st.Point.from_decimal(Decimal("-179.99999"), Decimal("-0.00000"))
        self.assertEqual(point, st.Point(-17999999, 0))
        cmd = replace(self.exact, point=point)
        receipt = self.submit(cmd, self.approve(cmd))
        self.assertEqual(self.read(receipt.result).point, point)
