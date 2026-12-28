from unittest import TestCase

from terra_foundation.custody_model import Model, Closed, Addition


class Interface(TestCase):
    def setUp(self):
        self.m = Model()
        self.scope = (1, 2)
        self.g = self.m.seed(self.scope, "a")
        self.m.grant(self.scope, 1, "add", 100)

    def test_extra_stream(self):
        m = self.m
        ticket = m.issue(self.scope, "a", "add", 1)
        terms = Addition(1, "obs", 1, "point", (), ("a",))
        m.confirm_add(ticket, terms)
        self.assertRaises(Closed, m.admit, ticket, stream=True, terms=terms)
        m.admit(ticket, terms=terms)

    def test_extra_work(self):
        key = (1, 2, 1)
        self.assertRaises(Closed, self.m.step, key, self.g, "reserved", work=False)
        self.assertNotIn(key, self.m.intents.value)
        self.m.step(key, self.g, "reserved")

    def test_extra_operation(self):
        m = self.m
        for stage in ("eligible", "authorized", "deleting"):
            claim = m.dispose(m.current(), "a", stage)
        m.reconcile_absence(m.current(), claim, confirmed_absent=True)
        self.assertRaises(Closed, m.dispose, m.current(), "a", "absent", claim=claim, operation=1)
        m.dispose(m.current(), "a", "absent", claim=claim)

    def test_effective(self):
        m = self.m
        m.seed(self.scope, "child", ("a",))
        m.marker("a", (1, 2, 3), "withdraw")
        self.assertTrue(m.denied("child"))
        self.assertFalse(m.directly_denied("child"))

    def test_shape(self):
        m = self.m
        before = m.current()
        for fn, args in [(m.cutover, (None,)), (m.release, (None,)),
                         (m.issue, (self.scope, "a", [], 1))]:
            with self.subTest(fn=fn):
                self.assertRaises(Closed, fn, *args)
                self.assertEqual(m.current(), before)
