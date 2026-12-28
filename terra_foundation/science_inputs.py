"""Typed references only. No evidence ingestion, decisions, inference or XP."""
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from .observation_store import Revision


@dataclass(frozen=True)
class VersionedRef:
    """Opaque identifier and immutable generation in a future domain table."""
    id: UUID
    version: int

    def __post_init__(self):
        if type(self.id) is not UUID or type(self.version) is not int or self.version < 1:
            raise ValueError("Expected versioned reference")


@dataclass(frozen=True)
class MeasurementRef:
    measurement: VersionedRef
    unit_definition: VersionedRef
    uncertainty_model: VersionedRef | None


@dataclass(frozen=True)
class ObservationInputs:
    source: Revision
    evidence: tuple[VersionedRef, ...] = ()
    sampling_event: VersionedRef | None = None
    protocol: VersionedRef | None = None
    measurements: tuple[MeasurementRef, ...] = ()
    spatial_units: tuple[VersionedRef, ...] = ()


class EcologicalInputs(Protocol):
    """Future internal resolver under current authorization and ordered source locks.

    A site, plot or landscape claim needs its own scope, method and decision.
    A source revision or measurement carries no implied scientific approval.
    """
    def resolve(self, *, sources: tuple[Revision, ...], scale: VersionedRef,
                method: VersionedRef) -> tuple[ObservationInputs, ...]:
        ...
