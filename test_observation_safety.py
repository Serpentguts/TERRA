"""Synthetic Sprint 02.2 review cases. Only run against a disposable database."""
import os
import traceback
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from dataclasses import replace,asdict
from threading import Event, Barrier
from unittest.mock import patch
from uuid import uuid4
import test_observation_store as t

if t.f.HAS_DB_DEPS:
    import psycopg
    import sqlalchemy as sa
    from terra_foundation import identity as a, observation_store as st, services
    from terra_foundation.schema import observations, reviews, rewards
    from terra_foundation.validation import ReviewStatus


@unittest.skipUnless(t.f.HAS_DB_DEPS and os.getenv("TERRA_RUN_DB_TESTS") == "1",
                     "Requires a migrated disposable database")
class Independent(unittest.TestCase):
    base=t.ObservationCommands
    setUp=base.setUp
    find_actor=base.find_actor
    seed=base.seed
    grant=base.grant
    login=base.login
    approve=base.approve
    submit=base.submit
    read=base.read
    change=base.change
    _wait_blocked=base._wait_blocked

    def test_receipts_after_hide_withdraw(self):
        event=self.approve(self.exact)
        start=self.submit(self.exact,event)
        hidden=self.submit(self.change(start.result,"privacy",privacy="hidden"))
        end=self.submit(self.change(hidden.result,"withdraw"))
        for receipt in (start,hidden,end):
            self.assertEqual(self.store.lookup(self.request,receipt.operation),receipt)
            self.assertEqual(set(asdict(receipt)),{"operation","action","result"})
            self.assertEqual(set(asdict(receipt.result)),{"observation_id","revision"})
        with self.assertRaises(st.Conflict):self.submit(self.exact,event)
        with self.engine.connect() as c:
            for table in [a.audit,st.revisions,st.operations]:
                rows=c.execute(sa.select(table).where(table.c.actor==self.actor)).all()
                self.assertTrue(rows)
                for marker in ["private","Grass","12.50000",self.request.token,self.request.csrf]:
                    self.assertFalse(marker in repr(rows))
            row=c.execute(sa.select(observations).where(observations.c.id==start.result.observation_id)).mappings().one()
            self.assertIsNone(row["location"])
            self.assertEqual(row["notes"],"")
            self.assertNotEqual(row["organism_name"],"Grass")

    def test_same_operation_two_targets(self):
        first,second=[self.submit(replace(self.create,operation=uuid4())).result for _ in range(2)]
        cmd=self.change(first,"edit",facts=self.facts)
        updated=self.submit(cmd)
        with self.assertRaises(st.Conflict):self.submit(replace(cmd,target=second.observation_id))
        self.assertEqual(self.read(second).ref,second)
        self.assertEqual(self.store.lookup(self.request,cmd.operation),updated)

    def test_parallel_withdraw_edit(self):
        base=self.submit(self.create).result
        gate=Barrier(2,timeout=10)
        reqs=[self.login(),self.login()]
        commands=[self.change(base,"withdraw"),self.change(base,"edit",facts=self.facts)]
        def invoke(i):
            gate.wait()
            try:return self.submit(commands[i],req=reqs[i])
            except st.Conflict:return None
        with ThreadPoolExecutor(2) as pool:answers=list(pool.map(invoke,[0,1]))
        self.assertEqual(answers.count(None),1)
        winner=answers[1-answers.index(None)]
        self.assertEqual(winner.result.revision,2)
        with self.assertRaises(a.Denied):self.store.lookup(self.request,commands[answers.index(None)].operation)
        if answers[0]:
            with self.assertRaises(a.Denied):self.read(base)
        else:self.assertEqual(self.read(base).ref,winner.result)

    def test_legacy_collision_and_reward(self):
        ref=self.submit(self.create).result
        with self.engine.connect() as c:
            with self.assertRaises(ValueError):
                services.create_observation(c,owner_ref='account:'+str(ref.observation_id),
                    client_id=str(self.create.operation),observed_on=self.facts.observed_on,
                    organism_group='plant',organism_name='legacy',notes='other',privacy='hidden')
            rid=uuid4()
            c.execute(reviews.insert().values(id=rid,observation_id=ref.observation_id,
                    reviewer_ref='synthetic',status=ReviewStatus.VERIFIED.value,rationale='fixture'))
            with self.assertRaises(ValueError):services.grant_review_reward(c,review_id=rid)
            self.assertIsNone(c.scalar(sa.select(rewards.c.id).where(rewards.c.review_id==rid)))
            c.rollback()
        self.assertEqual(self.read(ref).facts,self.facts.normalized())

    def test_late_consent_expiry(self):
        event=self.approve(self.exact)
        calls=[]
        def resolve(e):
            calls.append(e)
            proof=self.confirmed[e]
            return proof if len(calls)==1 else replace(proof,expires=proof.issued)
        self.store.approvals=resolve
        with self.assertRaises(a.Denied):self.submit(self.exact,event)
        with self.assertRaises(a.Denied):self.store.lookup(self.request,self.exact.operation)
        self.store.approvals=self.confirmed.get
        self.assertEqual(self.submit(self.exact,event).result.revision,1)

    def test_delayed_receipt_after_grant_revocation(self):
        done=self.submit(self.create)
        with self.engine.begin() as c:
            a.revoke_grant(c,self.actor,self.workspace,self.workspace,"owner")
        fresh=self.login()
        with self.assertRaises(a.Denied):self.store.lookup(fresh,done.operation)
        with self.assertRaises(a.Denied):self.submit(self.create,req=fresh)

    def test_cross_workspace_approval(self):
        other=self.login(workspace=uuid4())
        self.grant(self.actor,other.workspace)
        event=self.approve(self.exact)
        with self.assertRaises(a.Denied):self.submit(self.exact,event,other)
        receipt=self.submit(self.exact,event)
        with self.assertRaises(a.Denied):self.store.lookup(other,receipt.operation)

    def test_expiry_before_stale_disclosure(self):
        ref=self.submit(self.create).result
        changed=self.submit(self.change(ref,'edit',facts=self.facts))
        stale=self.change(ref,'withdraw')
        entered,advance=Event(),Event()
        clock=a._now
        reader=st._owner_row
        pid=[]
        def observe(c,*args):
            pid.append(c.scalar(sa.text("select pg_backend_pid()")))
            entered.set()
            return reader(c,*args)
        def fake(c):
            return clock(c)+(timedelta(minutes=31) if advance.is_set() else timedelta())
        with patch.object(st,'_owner_row',observe),patch.object(a,'_now',fake),ThreadPoolExecutor(1) as pool:
            with self.engine.begin() as c:
                c.execute(sa.select(st.heads).where(st.heads.c.observation_id==ref.observation_id).with_for_update())
                pending=pool.submit(self.submit,stale)
                self.assertTrue(entered.wait(10))
                self._wait_blocked(pid[0])
                advance.set()
            try: pending.result(10)
            except (st.Conflict,a.Denied) as e:
                outcome=type(e)
                self.assertIsNone(e.__context__)
            else: outcome=None
        self.assertEqual(self.read(ref).ref,changed.result)
        self.assertIs(outcome,a.Denied)

    def test_database_error_redaction(self):
        marker='synthetic-private-field'
        cmd=replace(self.exact,facts=replace(self.facts,notes=marker),point=st.Point(1234567,4567890))
        event=self.approve(cmd)
        def timeout(conn):conn.exec_driver_sql("SET LOCAL lock_timeout = '250ms'")
        sa.event.listen(self.store.engine,'begin',timeout)
        try:
            with self.engine.begin() as c:
                c.execute(sa.text('LOCK TABLE observations IN SHARE MODE'))
                try:self.submit(cmd,event)
                except st.StorageFailure as e:
                    self.assertEqual(e.sqlstate, '55P03')
                    self.assertTrue(e.retryable)
                    self.assertFalse(e.uncertain)
                    self.assertTrue(self.store.engine.hide_parameters)
                    self.assert_safe(e, marker, '12.34567', '45.6789', 'INSERT INTO observations')
                    text=str(e)
                else:self.fail("expected controlled lock timeout")
        finally:sa.event.remove(self.store.engine,'begin',timeout)
        with self.assertRaises(a.Denied):self.store.lookup(self.request,cmd.operation)
        self.assertFalse(any(x in text for x in [marker,'12.34567','45.6789']))

    def assert_safe(self, error, *markers):
        text = "".join(traceback.format_exception(error)) + repr(error) + repr(vars(error))
        self.assertIsNone(error.__context__)
        self.assertIsNone(error.__cause__)
        for marker in markers:
            self.assertFalse(marker in text, "sensitive diagnostic")
        self.assertFalse(hasattr(error, "orig"))
        self.assertFalse(hasattr(error, "params"))

    def test_edit_timeout_sanitized_rollback_and_same_key_retry(self):
        ref = self.submit(self.create).result
        marker = "synthetic-edit-note"
        edit = self.change(ref, "edit", facts=replace(self.facts, notes=marker))

        def timeout(c):
            c.exec_driver_sql("SET LOCAL lock_timeout = '250ms'")

        sa.event.listen(self.store.engine, "begin", timeout)
        try:
            with self.engine.begin() as c:
                c.execute(sa.text("LOCK TABLE observations IN SHARE MODE"))
                try:
                    self.submit(edit)
                except st.StorageFailure as error:
                    self.assert_safe(error, marker, "UPDATE observations")
                    self.assertTrue(error.retryable)
                    self.assertFalse(error.uncertain)
                    self.assertEqual(error.sqlstate, "55P03")
                else:
                    self.fail("expected lock timeout")
        finally:
            sa.event.remove(self.store.engine, "begin", timeout)
        self.assertEqual(self.read(ref).ref, ref)
        with self.assertRaises(a.Denied):
            self.store.lookup(self.request, edit.operation)
        done = self.submit(edit)
        self.assertEqual(done.result.revision, 2)
        self.assertEqual(self.submit(edit), done)

    def test_lost_commit_acknowledgement_requires_lookup(self):
        event = self.approve(self.exact)
        dialect = self.engine.dialect
        commit = dialect.do_commit
        marker = "synthetic-driver-detail"

        def disconnect(connection):
            commit(connection)
            raise psycopg.OperationalError(marker)

        with patch.object(dialect, "do_commit", disconnect):
            try:
                self.submit(self.exact, event)
            except st.StorageFailure as error:
                self.assert_safe(error, marker)
                self.assertFalse(error.retryable)
                self.assertTrue(error.uncertain)
            else:
                self.fail("expected loss of acknowledgement")
        self.confirmed.clear()
        receipt = self.store.lookup(self.request, self.exact.operation)
        self.assertEqual(self.submit(self.exact, event), receipt)
        self.assertEqual(self.read(receipt.result).point, self.point)
        with self.engine.connect() as c:
            self.assertEqual(c.scalar(sa.select(sa.func.count()).select_from(st.revisions)
                .where(st.revisions.c.actor == self.actor)), 1)

    def test_driver_error_during_denial_audit(self):
        marker = "private-driver-detail"
        with patch.object(a, "_record", side_effect=psycopg.DataError(marker)):
            try:
                self.store.read(self.request, uuid4())
            except st.StorageFailure as error:
                self.assert_safe(error, marker)
                self.assertFalse(error.retryable)
                self.assertFalse(error.uncertain)
            else:
                self.fail("missing sanitized audit failure")

    def test_retry_allowlist(self):
        for code in ("55P03", "40001", "40P01", "23505", "08007", "57014", None):
            error = psycopg.Error("synthetic")
            wrapped = sa.exc.StatementError("test", "statement", {}, error)
            with patch.object(type(error), "sqlstate", code):
                failure = st._failure(wrapped, committing=False)
                self.assertEqual(failure.retryable, code in ("55P03", "40001", "40P01"))
                if not failure.retryable:
                    self.assertIsNone(failure.sqlstate)

    def test_grant_expiry_before_replay_and_conflicts(self):
        first = self.submit(self.create)
        withdraw = self.change(first.result, "withdraw")
        other = replace(self.create, operation=uuid4())
        second = self.submit(other)
        self.submit(self.change(second.result, "withdraw"))
        commands = (self.create, replace(self.create, privacy="approximate"), other,
                    self.change(second.result, "withdraw"))
        with self.engine.begin() as c:
            c.execute(a.grants.update().where(a.grants.c.actor == self.actor,
                a.grants.c.resource == self.workspace).values(expires=a._now(c)+timedelta(minutes=5)))
        clock = a._now
        reader = st._owner_row
        after = Event()

        def expire(*args):
            row = reader(*args)
            after.set()
            return row

        def fake(c):
            return clock(c) + (timedelta(minutes=6) if after.is_set() else timedelta())

        with self.engine.connect() as c:
            before = c.scalar(sa.select(sa.func.count()).select_from(a.audit).where(
                a.audit.c.action == "observation_edit_own", a.audit.c.outcome == "denied"))
        for command in commands:
            after.clear()
            with patch.object(st, "_owner_row", expire), patch.object(a, "_now", fake):
                try:
                    self.submit(command)
                except a.Denied as exc:
                    self.assertIsNone(exc.__context__)
                    self.assertTrue(after.is_set())
                else:
                    self.fail("grant expired")
        with self.engine.connect() as c:
            denied = c.scalar(sa.select(sa.func.count()).select_from(a.audit).where(
                a.audit.c.action == "observation_edit_own", a.audit.c.outcome == "denied"))
            self.assertEqual(denied, before + len(commands))
        self.assertEqual(self.read(first.result).ref, first.result)
        self.assertEqual(self.submit(withdraw).result.revision, 2)
