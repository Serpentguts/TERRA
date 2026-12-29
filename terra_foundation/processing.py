"""Synthetic processing ledger. All calls serialized by the owning model lock."""
from copy import deepcopy
from uuid import uuid4

from .custody_model import Cell, Unknown, require


class Processing:
    """Independent witnessed debits. Never a grant or a way to refresh worker authority."""
    window = 180
    # One prepaid pass each for intake, quarantine, render (2) and promotion (2).
    passes = {"upload": 1, "quarantine": 1, "render": 2, "promote": 2, "status": 1}

    def __init__(self, max_ticks):
        self.state = Cell(dict(clock=0, totals={}, prepaid=set(), rejected={}, charges={}))
        self.anchor = self.state.head
        self.limits = {
            "principal": (36 * max_ticks, 12 * max_ticks),
            "workspace": (36 * max_ticks, 12 * max_ticks),
            "system": (48 * max_ticks, 16 * max_ticks),
        }

    def check(self, clock):
        require(not self.state.offline and self.state.head == self.anchor)
        require(type(clock) is int and clock >= self.state.value["clock"])

    def _record(self, clock, ledger):
        ledger["clock"] = clock
        self.state.value = ledger
        self.state.head = self.anchor = uuid4()
        if self.state.lose_reply:
            self.state.lose_reply = False
            raise Unknown()

    def _charge(self, ledger, clock, key, pool, ticks):
        for level, who in (("principal", key[0]), ("workspace", key[1]), ("system", None)):
            bucket = (clock // self.window, level, who, pool)
            total = ledger["totals"].get(bucket, 0) + ticks
            require(total <= self.limits[level][pool])
            ledger["totals"][bucket] = total

    def capacity(self, clock, key, plan):
        self.check(clock)
        self._charge(deepcopy(self.state.value), clock, key, 0, 6 * plan.cost.ticks)

    def spend(self, clock, key, job, phase, image=()):
        """Debit before processing. Replays cannot spend the same prepaid pass twice."""
        self.check(clock)
        ledger = deepcopy(self.state.value)
        stage = (key, job.source, phase)
        tick = job.plan.cost.ticks
        if phase == "upload":
            require(stage not in ledger["prepaid"])
            self._charge(ledger, clock, key, 0, 6 * tick)
        else:
            require((key, job.source, "upload") in ledger["prepaid"])
            require(ledger["rejected"].get(stage) != image)
            if phase == "status" or stage in ledger["prepaid"]:
                self._charge(ledger, clock, key, 1, self.passes[phase] * tick)
        ledger["prepaid"].add(stage)
        charges = ledger["charges"]
        charges[key, phase] = charges.get((key, phase), 0) + self.passes[phase] * tick
        self._record(clock, ledger)

    def reject(self, clock, key, job, phase, image):
        self.check(clock)
        ledger = deepcopy(self.state.value)
        ledger["rejected"][key, job.source, phase] = image
        self._record(clock, ledger)
