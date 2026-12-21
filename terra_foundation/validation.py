"""Scientific evidence triage, not species identification or reward calculation."""
from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class ReviewStatus(StrEnum):
    NEEDS_EVIDENCE = "needs_evidence"
    PENDING_REVIEW = "pending_review"
    VERIFIED = "verified"
    REJECTED = "rejected"


@dataclass(frozen=True)
class Assessment:
    status: ReviewStatus
    reasons: tuple[str, ...]


def assess_evidence(*, organism_name: str, observed_on: date, evidence_kinds: tuple[str, ...],
                    as_of: date) -> Assessment:
    """Check minimum review readiness; no automated path to VERIFIED.

    Location is not required: private/sensitive observations remain eligible.
    Evidence references must be verified separately by a trusted reviewer.
    """
    reasons = []
    if not organism_name.strip():
        reasons.append("organism_name_required")
    if observed_on > as_of:
        reasons.append("future_observation_date")
    if not any(kind in {"photo", "audio", "field_note"} for kind in evidence_kinds):
        reasons.append("evidence_required")
    return Assessment(ReviewStatus.NEEDS_EVIDENCE if reasons else ReviewStatus.PENDING_REVIEW,
                      tuple(reasons))
