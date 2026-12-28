"""Trusted internal transaction boundary; intentionally not exposed via Flask.

Callers must establish identity, authorization, reviewer qualifications and evidence
integrity before using these functions. No automatic submission of local journal data.
"""
from datetime import date
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Connection
from geoalchemy2.elements import WKTElement

from .schema import observations, evidence, reviews, rewards, metadata
from .validation import assess_evidence, ReviewStatus
from .reward_policy import award_for_review


def _legacy_only(conn, observation_id):
    # Legacy review and reward paths have no revision or withdrawal checks.
    heads = metadata.tables["observation_heads"]
    if conn.scalar(sa.select(heads.c.observation_id).where(heads.c.observation_id == observation_id)):
        raise ValueError("Account observations require revision-aware services")


def create_observation(conn: Connection, *, owner_ref: str, client_id: str, observed_on: date,
                       organism_group: str, organism_name: str, notes: str, privacy: str,
                       coordinates: tuple[float, float] | None = None) -> UUID:
    """Idempotent client reference per owner; never overwrites existing observations.

    Coordinates are WGS84 longitude, latitude. Never pass schematic map positions.
    Approximate locations are withheld until a region model is implemented.
    """
    if not owner_ref.strip() or not client_id.strip() or not organism_group.strip() or not organism_name.strip():
        raise ValueError("Owner, client ID, organism group and name are required")
    if privacy not in {"hidden", "approximate", "exact"}:
        raise ValueError("Unknown privacy level")
    if coordinates is not None:
        if privacy != "exact":
            raise ValueError("Only exact observations may store a point")
        lon, lat = coordinates
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise ValueError("Invalid WGS84 coordinates")
        point = WKTElement(f"POINT({lon} {lat})", srid=4326)
    else:
        point = None
    stmt = insert(observations).values(id=uuid4(), owner_ref=owner_ref, client_id=client_id,
                                      observed_on=observed_on, organism_group=organism_group,
                                      organism_name=organism_name, notes=notes, privacy=privacy, location=point)
    existing_or_new = conn.execute(stmt.on_conflict_do_nothing(
        constraint="uq_observation_owner_client").returning(observations.c.id)).scalar_one_or_none()
    if existing_or_new is not None:
        return existing_or_new
    existing = conn.execute(sa.select(observations.c.id).where(
        observations.c.owner_ref == owner_ref, observations.c.client_id == client_id)).scalar_one()
    _legacy_only(conn, existing)
    return existing


def record_review(conn: Connection, *, observation_id: UUID, reviewer_ref: str,
                  status: ReviewStatus, rationale: str, as_of: date) -> UUID:
    """Append a trusted reviewer decision; a verified decision requires review-ready evidence."""
    status = ReviewStatus(status)
    if not reviewer_ref.strip() or not rationale.strip():
        raise ValueError("Reviewer and rationale are required")
    # Serialize review/award operations per observation.
    obs = conn.execute(sa.select(observations).where(observations.c.id == observation_id)
                       .with_for_update()).mappings().one()
    _legacy_only(conn, observation_id)
    if status == ReviewStatus.VERIFIED:
        refs = conn.execute(sa.select(evidence.c.kind, evidence.c.reference).where(
            evidence.c.observation_id == observation_id))
        kinds = tuple(kind for kind, reference in refs if reference.strip())
        readiness = assess_evidence(organism_name=obs["organism_name"], observed_on=obs["observed_on"],
                                    evidence_kinds=kinds, as_of=as_of)
        if readiness.status != ReviewStatus.PENDING_REVIEW:
            raise ValueError("Observation does not meet minimum evidence requirements")
    review_id = uuid4()
    conn.execute(reviews.insert().values(id=review_id, observation_id=observation_id,
                                       reviewer_ref=reviewer_ref, status=status.value, rationale=rationale))
    return review_id


def grant_review_reward(conn: Connection, *, review_id: UUID) -> UUID | None:
    """Issue at most one XP award per observation and policy, only for a verified review.

    Rewards never modify science records. Retractions/adjustments are future work;
    only the latest review can authorize a new award.
    """
    review = conn.execute(sa.select(reviews).where(reviews.c.id == review_id)).mappings().one()
    obs_id = review["observation_id"]
    conn.execute(sa.select(observations.c.id).where(observations.c.id == obs_id).with_for_update()).one()
    _legacy_only(conn, obs_id)
    latest = conn.execute(sa.select(reviews.c.id).where(reviews.c.observation_id == obs_id)
                          .order_by(reviews.c.sequence.desc()).limit(1)).scalar_one()
    if latest != review_id:
        return None
    award = award_for_review(ReviewStatus(review["status"]))
    if award is None:
        return None
    stmt = insert(rewards).values(id=uuid4(), observation_id=obs_id, review_id=review_id,
                                 policy_version=award.policy_version, xp=award.xp)
    return conn.execute(stmt.on_conflict_do_nothing(
        constraint="uq_reward_observation_policy").returning(rewards.c.id)).scalar_one_or_none()
