"""Synthetic database safety checks. Only use a migrated disposable database."""
import logging
import os
import traceback
import unittest
from dataclasses import replace
from datetime import timedelta
from unittest.mock import patch

import test_observation_store as t

if t.f.HAS_DB_DEPS:
    import sqlalchemy as sa
    import psycopg
    from terra_foundation import identity as a, observation_store as st
    from terra_foundation.schema import observations


@unittest.skipUnless(t.f.HAS_DB_DEPS and os.getenv("TERRA_RUN_DB_TESTS") == "1",
                     "Requires a migrated disposable database")
class Checks(unittest.TestCase):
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

    def diagnostic(self,level):
        marker='private-review-canary'
        cmd=replace(self.exact,facts=replace(self.facts,notes=marker),point=st.Point(1234567,4567890))
        with self.assertLogs('sqlalchemy.engine',level=level) as captured:
            ref=self.submit(cmd,self.approve(cmd)).result
            self.assertEqual(self.read(ref).facts.notes,marker)
            self.store.lookup(self.request,cmd.operation)
        hits=[any(field in line for line in captured.output) for field in
              (marker,'12.34567','45.6789')]
        self.assertFalse(any(hits))

    def test_statement_log(self):self.diagnostic(logging.INFO)
    def test_row_log(self):self.diagnostic(logging.DEBUG)

    def test_definite_rollback_at_commit(self):
        states=[]
        def setup(c):
            c.exec_driver_sql("CREATE TEMP TABLE review_unique (i int UNIQUE DEFERRABLE INITIALLY DEFERRED) ON COMMIT DROP")
            c.exec_driver_sql("INSERT INTO review_unique VALUES (1),(1)")
        def capture(ctx):
            states.append(getattr(ctx.original_exception,'sqlstate',None))
        sa.event.listen(self.store.engine,'begin',setup)
        sa.event.listen(self.engine,'handle_error',capture)
        try:
            with self.assertRaises(st.StorageFailure) as caught:self.submit(self.create)
        finally:
            sa.event.remove(self.store.engine,'begin',setup)
            sa.event.remove(self.engine,'handle_error',capture)
        with self.assertRaises(a.Denied):self.store.lookup(self.request,self.create.operation)
        self.assertIn('23505',states)
        self.assertFalse(caught.exception.retryable)
        self.assertFalse(caught.exception.uncertain)

    def test_loss_after_withdraw(self):
        ref=self.submit(self.exact,self.approve(self.exact)).result
        withdraw=self.change(ref,'withdraw')
        commit=self.engine.dialect.do_commit
        def lost(c):
            commit(c)
            raise psycopg.OperationalError('private-error-canary')
        with patch.object(self.engine.dialect,'do_commit',lost):
            with self.assertRaises(st.StorageFailure) as caught:self.submit(withdraw)
        self.assertTrue(caught.exception.uncertain)
        self.assertFalse(caught.exception.retryable)
        self.assertIsNone(caught.exception.__context__)
        fresh=self.login()
        done=self.store.lookup(fresh,withdraw.operation)
        self.assertEqual(done.result.revision,2)
        self.assertEqual(self.submit(withdraw,req=fresh),done)
        with self.assertRaises(a.Denied):self.read(ref)
        with self.engine.connect() as c:
            self.assertIsNone(c.scalar(sa.select(observations.c.location).where(observations.c.id==ref.observation_id)))
            self.assertEqual(c.scalar(sa.select(sa.func.count()).select_from(st.revisions).where(
                st.revisions.c.observation_id==ref.observation_id)),2)

    def test_nested_error_with_sql(self):
        def fail(*args):
            try:raise psycopg.DataError('synthetic-private-inner')
            except psycopg.Error as e:
                raise sa.exc.StatementError('synthetic-private-detail','synthetic-private-query',
                    {'notes':'synthetic-private-notes'},e) from e
        with patch.object(a,'_record',fail):
            try:self.submit(self.create)
            except st.StorageFailure as e:
                self.assertIsNone(e.__context__)
                self.assertIsNone(e.__cause__)
                self.assertFalse('synthetic-private' in ''.join(traceback.format_exception(e)))
                self.assertFalse(e.retryable or e.uncertain)
            else:self.fail('missing storage exception')
        with self.assertRaises(a.Denied):self.store.lookup(self.request,self.create.operation)

    def test_expired_after_owner_lock(self):
        ref=self.submit(self.create).result
        hide=self.change(ref,'privacy',privacy='approximate')
        updated=self.submit(hide)
        commands=[self.create,hide,replace(hide,privacy='hidden'),self.change(ref,'withdraw')]
        clock=a._now
        owner=st._owner_row
        expired=False
        def locked(*args):
            nonlocal expired
            row=owner(*args)
            expired=True
            return row
        def now(c):return clock(c)+(timedelta(minutes=31) if expired else timedelta())
        for cmd in commands:
            expired=False
            with patch.object(a,'_now',now),patch.object(st,'_owner_row',locked):
                with self.assertRaises(a.Denied) as caught:self.submit(cmd)
                self.assertIsNone(caught.exception.__context__)
                self.assertTrue(expired)
        self.assertEqual(self.read(ref).ref,updated.result)

    def test_valid_conflict_is_still_stale(self):
        ref=self.submit(self.create).result
        self.submit(self.change(ref,'edit',facts=self.facts))
        with self.assertRaises(st.Stale):self.submit(self.change(ref,'withdraw'))
        with self.engine.connect() as c:
            self.assertEqual(c.scalar(sa.select(st.heads.c.revision).where(
                st.heads.c.observation_id==ref.observation_id)),2)

    def test_confirmed_transient_rollback(self):
        with patch.object(a,'_record',side_effect=psycopg.errors.SerializationFailure('private')):
            with self.assertRaises(st.StorageFailure) as caught:self.submit(self.create)
        self.assertTrue(caught.exception.retryable)
        self.assertFalse(caught.exception.uncertain)
        with self.assertRaises(a.Denied):self.store.lookup(self.request,self.create.operation)
        self.assertEqual(self.submit(self.create).result.revision,1)
    def test_lookup_uses_only_receipt_and_head_metadata(self):
        event = self.approve(self.exact)
        receipt = self.submit(self.exact, event)
        sql = []

        def capture(conn, cursor, statement, parameters, context, many):
            sql.append(statement.lower())

        sa.event.listen(self.store.engine, "before_cursor_execute", capture)
        try:
            self.assertEqual(self.store.lookup(self.request, receipt.operation), receipt)
        finally:
            sa.event.remove(self.store.engine, "before_cursor_execute", capture)
        statements = " ".join(sql)
        self.assertIn("observation_revisions", statements)
        self.assertIn("observation_heads", statements)
        self.assertIn("observation_owners", statements)
        self.assertIn("for update of observation_heads", statements)
        for forbidden in ("observations.", "from observations ", "join observations ",
                          "consent_event", "st_x(", "st_y(", "organism_name", "notes"):
            self.assertNotIn(forbidden, statements)

    def test_debug_toggle_with_existing_connection_and_replay(self):
        marker = "private-connection-canary"
        command = replace(self.exact, facts=replace(self.facts, notes=marker))
        event = self.approve(command)
        done = self.submit(command, event)
        with self.assertLogs("sqlalchemy.engine", level=logging.INFO) as captured:
            with self.engine.connect() as c:
                logger = logging.getLogger("sqlalchemy.engine")
                logger.setLevel(logging.DEBUG)
                note = c.scalar(sa.select(observations.c.notes).where(
                    observations.c.id == done.result.observation_id))
                self.assertEqual(note, marker)
                self.assertEqual(self.submit(command, event), done)
                self.assertEqual(self.store.lookup(self.request, command.operation), done)
                self.assertEqual(self.read(done.result).facts.notes, marker)
        self.assertTrue(any("SELECT" in line for line in captured.output))
        self.assertFalse(any(marker in line for line in captured.output))
        self.assertFalse(any(record.levelno == logging.DEBUG for record in captured.records))

    def test_commit_classification_matrix(self):
        for state, retry, unknown in (
                ("23505", False, False), ("23503", False, False), ("22003", False, False),
                ("40001", True, False), ("40P01", True, False), ("55P03", True, False),
                ("40003", False, True), ("08007", False, True), (None, False, True)):
            with self.subTest(state=state):
                driver = psycopg.Error("private-driver-canary")
                with patch.object(type(driver), "sqlstate", state):
                    wrapped = sa.exc.StatementError("private-detail", "private-sql", {}, driver)
                    outcome = st._failure(wrapped, committing=True)
                    self.assertEqual((outcome.retryable, outcome.uncertain), (retry, unknown))
                    self.assertFalse(st._failure(wrapped, committing=False).uncertain)
                    self.assertNotIn("private", repr(outcome))
                    if not retry:
                        self.assertIsNone(outcome.sqlstate)

    def test_unprotected_engine_rejected(self):
        raw = sa.create_engine(self.engine.url, hide_parameters=True)
        try:
            with self.assertRaises(ValueError):
                st.Store(raw, trusted_origin=t.f.ORIGIN)
        finally:
            raw.dispose()

    def test_error_logging_with_debug(self):
        marker = "private-failure-canary"
        command = replace(self.exact, facts=replace(self.facts, notes=marker))
        event = self.approve(command)

        def timeout(c):
            c.exec_driver_sql("SET LOCAL lock_timeout = '250ms'")

        sa.event.listen(self.store.engine, "begin", timeout)
        try:
            with self.engine.begin() as lock:
                lock.exec_driver_sql("LOCK TABLE observations IN SHARE MODE")
                with self.assertLogs("sqlalchemy.engine", level=logging.DEBUG) as logs:
                    with self.assertRaises(st.StorageFailure) as error:
                        self.submit(command, event)
                self.assertTrue(error.exception.retryable)
                self.assertFalse(any(marker in line for line in logs.output))
        finally:
            sa.event.remove(self.store.engine, "begin", timeout)
        with self.assertRaises(a.Denied):
            self.store.lookup(self.request, command.operation)
        self.assertEqual(self.submit(command, event).result.revision, 1)
