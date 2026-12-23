"""Versioned digital XP eligibility; independent of evidence assessment."""
from dataclasses import dataclass
from .validation import ReviewStatus


@dataclass(frozen=True)
class Award:
    policy_version: str
    xp: int


def award_for_review(status: ReviewStatus) -> Award | None:
    # Placeholder development policy. No blockchain, collectibles, or existing local XP changes.
    if status == ReviewStatus.VERIFIED:
        return Award("verified-observation-v1", 10)
    return None
