"""Bounded synthetic custody driver. No filesystem, image codecs or remote I/O."""
from dataclasses import dataclass, field, replace
from hashlib import sha256
from uuid import UUID, uuid4

from .custody_model import Cell, Closed, Model, Unknown, require, scoped
from .processing import Processing


@dataclass(frozen=True)
class Cost:
    compressed: int
    pixels: int
    memory: int
    scratch: int
    ticks: int
    output: int
    slots: int = 1
    abandoned: int = 2
    replicas: int = 0


# Tiny bounds permit deterministic saturation without allocating real camera files.
FILE = Cost(4102, 4096, 16396, 8204, 65, 4102, replicas=8204)


def scale(cost, count):
    return Cost(**{k: v * count for k, v in vars(cost).items()})


def dimensions(width, height):
    require(all(type(n) is int and 1 <= n <= 255 for n in (width, height)))
    pixels = width * height
    require(pixels <= FILE.pixels)
    return pixels


def fixture(width=2, height=2, shade=17):
    """Generated single-plane test raster. No metadata extension points."""
    count = dimensions(width, height)
    require(type(shade) is int and 0 <= shade <= 255)
    return b"SIM1" + bytes((width, height)) + bytes([shade]) * count


def inspect(data):
    require(type(data) is bytes and 6 < len(data) <= FILE.compressed)
    require(data[:4] == b"SIM1")
    n = dimensions(data[4], data[5])
    require(len(data) == 6 + n)
    return Cost(len(data), n, 4*n+12, 2*len(data), 1+(n+63)//64,
                len(data), replicas=2*len(data))


@dataclass(frozen=True)
class Plan:
    digest: bytes = field(repr=False)
    cost: Cost
    policy: str = "sim1-v1"


def preview(data, *, warned, confirmed):
    # Caller models explicit selection after a visible-content warning.
    require(warned is True and confirmed is True)
    cost = inspect(data)
    return Plan(sha256(data).digest(), cost)


def validate(plan):
    require(type(plan) is Plan and type(plan.digest) is bytes and len(plan.digest) == 32)
    require(type(plan.policy) is str and plan.policy == "sim1-v1")
    c = plan.cost
    require(type(c) is Cost and all(type(v) is int for v in vars(c).values()))
    n = c.pixels
    require(0 < n <= FILE.pixels and c == Cost(n+6, n, 4*n+12, 2*(n+6),
                                                  1+(n+63)//64, n+6, replicas=2*(n+6)))


@dataclass(frozen=True)
class Lineage:
    source: UUID
    derivative: UUID
    method: str = "synthetic-raster-render/1"
    parameters: str = "identity-gray/1"
    operator: str = "synthetic-worker"
    calibration: str = "not-applicable"
    uncertainty: str = "unknown"
    client_processing: str = "unverified"
    time_precision: str = "none"
    complete: bool = True


@dataclass(frozen=True)
class Object:
    version: UUID
    data: bytes = field(repr=False)
    custody: str = "transient-quarantine"
    # New adapter images (including fixture repairs) get a new negative-cache token.
    image: UUID = field(default_factory=uuid4, init=False, compare=False, repr=False)


class MemoryAdapter(Cell):
    """Fixture adapter. A missing entry is not an absence attestation."""
    def __init__(self):
        super().__init__({})

    def create(self, version, data, kind):
        require(version not in self.value)
        return self, {**self.value, version: Object(version, data, kind)}

    def verify(self, version, plan, kind):
        obj = self.value.get(version)
        require(type(obj) is Object and type(obj.version) is UUID and obj.version == version)
        require(obj.custody == kind and inspect(obj.data) == plan.cost)
        require(sha256(obj.data).digest() == plan.digest)
        return obj.data


RAW = "transient-quarantine"
DERIVED = "private-derivative"


@dataclass(frozen=True)
class Job:
    asset: object
    plan: Plan
    deadline: int
    epochs: tuple
    uploader: tuple
    state: str = "reserved"
    source: UUID = None
    output: UUID = None
    lease: UUID = None
    until: int = 0
    lineage: Lineage = None
    attempts: int = 0
    inspections: int = 0
    transferred: int = 0
    hash_ticks: int = 0


class Acquisition(Model):
    """One serialized simulator. All actions require fresh, purpose-specific tickets."""
    actions = ("upload", "inspect", "inventory")

    def __init__(self, adapter=MemoryAdapter):
        super().__init__()
        self.processing = Processing(FILE.ticks)
        self.jobs = Cell({})
        self.store = adapter()
        self.orphans = Cell({})
        self.cells += (self.jobs, self.store, self.orphans)
        self.witness = Cell(self._heads())
        self.anchor = self.witness.head
        self.workers = {}
        self.limits = dict(principal=scale(FILE, 6), workspace=scale(FILE, 6),
                           system=scale(FILE, 8))

    def current(self):
        with self.lock:
            try:
                self.processing.check(self.clock)
            except Closed:
                self.approvals.clear()
                raise
            return super().current()

    def _verified(self, key, job, phase, *versions):
        # Meter metadata never substitutes for an actual immutable-generation reread.
        image = tuple(self.store.value[v].image for v, _ in versions)
        self.processing.spend(self.clock, key, job, phase, image)
        try:
            return tuple(self.store.verify(v, job.plan, kind) for v, kind in versions)
        except Closed:
            self.processing.reject(self.clock, key, job, phase, image)
            raise

    def _inventory(self):
        """Trusted simulator cross-check, never an owner-visible listing."""
        expected = set(self.orphans.value)
        for job in self.jobs.value.values():
            if job.state in ("written", "quarantined", "inspecting", "candidate", "ready",
                             "render_failed", "uncertain_output"):
                expected.add(job.source)
            if job.state in ("candidate", "ready"):
                expected.add(job.output)
        require(expected == self.store.value.keys())
        for version, obj in self.store.value.items():
            require(type(obj) is Object and obj.version == version)

    def _legacy_eligible(self, asset):
        super()._legacy_eligible(asset)
        dependencies = self._dependencies(asset)
        # There is no reviewed link or delivery contract for these generations.
        require(not any(j.asset in dependencies for j in self.jobs.value.values()))

    def _epochs(self, work):
        snap = work.authority
        return self._policy_vector(work, (work.asset,)), snap.recovery, snap.mapping

    def _guard(self, work, key, action):
        require(self._issued(work) and work.authority == self.current())
        require(work.scope == scoped(key)[:2] and work.purpose == action)
        require(self.clock < work.expiry and work.nonce not in self.primary.value["used"])
        require(not self.denied(work.asset) and self._available(work.asset))
        self._inventory()
        job = self.jobs.value.get(key)
        require(job is None or job.asset == work.asset)
        if job and action != "inventory":
            require(job.epochs == self._epochs(work))
            if job.state != "ready":
                require(self.primary.value["grants"].get((work.scope, "upload")) == job.uploader)
                require(self.clock < job.uploader[2])
        return job

    def _save(self, snap, key, job, *changes, worker=None):
        try:
            self._commit(snap, (self.jobs, {**self.jobs.value, key: job}), *changes)
        finally:
            # Only our own committed transition (including lost reply) advances a lease.
            if worker and self.jobs.value.get(key) == job:
                self.workers[key] = worker, self.current()

    def _job_costs(self, jobs):
        return [job.plan.cost for job in jobs]

    def _budget(self, key, cost, *, residue=None):
        for name, index in (("principal", 0), ("workspace", 1), ("system", None)):
            charges = self._job_costs(j for k, j in self.jobs.value.items()
                       if k != key and j.state != "released" and (index is None or k[index] == key[index]))
            charges += [v[1] for v in (self.orphans.value if residue is None else residue).values()
                        if index is None or v[0][index] == key[index]]
            for resource, limit in vars(self.limits[name]).items():
                require(sum(getattr(c, resource) for c in charges + [cost]) <= limit)

    def reserve(self, work, key, plan):
        with self.lock:
            job = self._guard(work, key, "upload")
            validate(plan)
            if job:
                require(job.plan == plan and job.state != "released")
                return self.status(work, key)[0]
            # A legacy member or its source cannot be reclassified by a later reservation.
            db = self.primary.value
            symbolic = db["legacy"] | {db["versions"][g].asset.value
                                        for _, g in self.registry.value.values()}
            require(all(work.asset not in self._dependencies(a) for a in symbolic))
            require(not any(j.asset == work.asset and j.state != "released"
                            for j in self.jobs.value.values()))
            self._budget(key, plan.cost)
            job = Job(work.asset, plan, self.clock + 180, self._epochs(work),
                      self.primary.value["grants"][work.scope, "upload"])
            self._save(work.authority, key, job, self._reserve(key, ("acquire", work.asset)))
            return job.state

    def claim(self, work, key):
        with self.lock:
            require(self._issued(work) and work.purpose in ("upload", "inspect"))
            job = self._guard(work, key, work.purpose)
            upload = work.purpose == "upload"
            require(job and job.state == ("reserved" if upload else "quarantined"))
            require(self.clock < job.deadline)
            if upload:
                require(job.attempts < 6)
                self.processing.capacity(self.clock, key, job.plan)
            else:
                require(job.inspections < 5)
            lease = uuid4()
            job = replace(job, lease=lease, attempts=job.attempts + int(upload),
                          inspections=job.inspections + int(not upload),
                          until=min(job.deadline, job.uploader[2], work.expiry, self.clock + job.plan.cost.ticks + 2),
                          state="uploading" if upload else "inspecting",
                          source=uuid4() if upload else job.source,
                          output=None if upload else uuid4())
            self._save(work.authority, key, job, worker=work)
            return lease

    def _worker(self, key, lease):
        snap = self.current()
        self._inventory()
        job = self.jobs.value.get(scoped(key))
        require(job and type(lease) is UUID and job.lease == lease and self.clock < job.until)
        require(key in self.workers)
        work, checkpoint = self.workers[key]
        require(checkpoint == snap and self._issued(work) and self.clock < work.expiry)
        require(not self.denied(job.asset) and self._available(job.asset))
        return job, work, snap

    def upload(self, key, lease, chunks):
        with self.lock:
            job, work, snap = self._worker(key, lease)
            require(job.state == "uploading" and type(chunks) is tuple and 0 < len(chunks) <= 64)
            size = 0
            for chunk in chunks:
                require(type(chunk) is bytes and chunk)
                size += len(chunk)
                require(size <= job.plan.cost.compressed)
            # The bounded tuple permits a size-only preflight before hashing any bytes.
            cost = job.plan.cost
            require(size == cost.compressed)
            charged = replace(job, transferred=job.transferred + size,
                              hash_ticks=job.hash_ticks + cost.ticks)
            require(charged.transferred <= job.attempts * cost.compressed
                    and charged.hash_ticks <= job.attempts * cost.ticks)
            self.processing.spend(self.clock, key, job, "upload")
            data = b"".join(chunks)
            try:
                require(sha256(data).digest() == job.plan.digest)
                require(inspect(data) == cost)
                change = self.store.create(job.source, data, RAW)
            except Unknown:
                # No inference of absence or retry of an uncertain adapter write.
                self._save(snap, key, replace(charged, state="uncertain", lease=None))
                raise
            except Closed:
                # Fence even on response loss. Reconcile before spending a fresh lease.
                self._save(snap, key, replace(charged, state="failed", lease=None,
                                              source=None, until=self.clock))
                raise
            self._save(snap, key, replace(charged, state="written"),
                       change, worker=work)

    def quarantine(self, key, lease):
        with self.lock:
            job, _, snap = self._worker(key, lease)
            require(job.state == "written")
            self._verified(key, job, "quarantine", (job.source, RAW))
            self._save(snap, key, replace(job, state="quarantined", lease=None))

    def render(self, key, lease):
        with self.lock:
            job, work, snap = self._worker(key, lease)
            require(job.state == "inspecting")
            data, = self._verified(key, job, "render", (job.source, RAW))
            # No ancillary fields are copied. Identity transform on a single synthetic plane.
            output = b"SIM1" + bytes((data[4], data[5])) + data[6:]
            require(inspect(output) == job.plan.cost)
            try:
                change = self.store.create(job.output, output, DERIVED)
            except Unknown:
                self._save(snap, key, replace(job, state="uncertain_output", lease=None))
                raise
            except Closed:
                self._save(snap, key, replace(job, state="render_failed", until=self.clock))
                raise
            self._save(snap, key, replace(job, state="candidate"), change, worker=work)

    def promote(self, work, key, lease):
        with self.lock:
            job = self._guard(work, key, "promote")
            _, _, snap = self._worker(key, lease)
            require(job.state == "candidate")
            self._verified(key, job, "promote", (job.source, RAW), (job.output, DERIVED))
            self._save(snap, key, replace(job, state="ready", lease=None,
                                          lineage=Lineage(job.source, job.output)))

    def status(self, work, key):
        with self.lock:
            require(self._issued(work) and work.purpose in ("upload", "inspect"))
            job = self._guard(work, key, work.purpose)
            require(job and job.state != "released")
            if job.state == "ready":
                self._verified(key, job, "status", (job.output, DERIVED))
            phase = "inspect" if job.output else "upload"
            return job.state, job.lease if work.purpose == phase else None

    def reconcile(self, work, key):
        """Fence expired attempts. Preserve all written residue, including unknown writes."""
        with self.lock:
            job = self._guard(work, key, "inventory")
            require(job and job.state not in ("ready", "uncertain", "uncertain_output"))
            if job.state == "released":
                return
            require(self.clock >= job.until and job.asset not in self.holds.value)
            inspecting = job.output is not None or job.state == "quarantined"
            exhausted = job.inspections >= 5 if inspecting else job.attempts >= 6
            stopped = (self.clock >= min(job.deadline, job.uploader[2]) or exhausted
                       or job.epochs != self._epochs(work)
                       or self.primary.value["grants"].get((work.scope, "upload")) != job.uploader)
            require(stopped or job.lease is not None or job.state == "failed")
            orphans = self.orphans.value.copy()
            keep_source = not stopped and job.output is not None
            for version in (None if keep_source else job.source, job.output):
                if version is None:
                    continue
                if version in self.store.value:
                    # Retain charge until separately verified absence. Never delete here.
                    length = job.plan.cost.compressed
                    output = length if version == job.output else 0
                    orphans[version] = key, Cost(length, 0, 0, length, 0, output, 0, 1, length)
                else:
                    # Only a never-written lease can be refunded on a missing entry.
                    require(job.state in ("uploading", "inspecting", "render_failed"))
                    require(version == (job.output or job.source))
            if not stopped:
                self._budget(key, job.plan.cost, residue=orphans)
            state = "released" if stopped else ("quarantined" if keep_source else "reserved")
            self._save(work.authority, key, replace(job, state=state, lease=None, output=None,
                                                   source=job.source if keep_source else None),
                       (self.orphans, orphans))

    def dispose(self, expected, asset, target, *, claim=None, operation=None):
        with self.lock:
            label = self._asset(asset)
            require(not any(j.asset == label for j in self.jobs.value.values()))
            return super().dispose(expected, label, target, claim=claim, operation=operation)
