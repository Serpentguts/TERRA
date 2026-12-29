"""SQLAlchemy Core tables for private observations, evidence, reviews and rewards."""
import sqlalchemy as sa
from geoalchemy2 import Geometry

from .associations_v1 import define as define_associations
from .bindings_v1 import define as define_bindings
from .custody_v1 import define as define_custody
from .identity_v1 import define as define_identity
from .observations_v1 import define as define_commands

metadata = sa.MetaData()
observations = sa.Table(
    "observations", metadata,
    sa.Column("id", sa.Uuid(), primary_key=True),
    sa.Column("owner_ref", sa.String(128), nullable=False),
    sa.Column("client_id", sa.String(128), nullable=True),
    sa.Column("observed_on", sa.Date(), nullable=False),
    sa.Column("organism_group", sa.String(40), nullable=False),
    sa.Column("organism_name", sa.String(120), nullable=False),
    sa.Column("notes", sa.Text(), nullable=False, server_default=""),
    sa.Column("privacy", sa.String(16), nullable=False),
    sa.Column("location", Geometry("POINT", srid=4326, spatial_index=False)),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.UniqueConstraint("owner_ref", "client_id", name="uq_observation_owner_client"),
    sa.CheckConstraint("privacy IN ('exact', 'approximate', 'hidden')", name="ck_observation_privacy"),
    sa.CheckConstraint("privacy = 'exact' OR location IS NULL", name="ck_observation_private_location"),
    sa.CheckConstraint("location IS NULL OR (NOT ST_IsEmpty(location) AND ST_X(location) BETWEEN -180 AND 180 AND ST_Y(location) BETWEEN -90 AND 90)", name="ck_observation_coordinates"),
)
sa.Index("ix_observations_location", observations.c.location, postgresql_using="gist")
evidence = sa.Table(
    "observation_evidence", metadata,
    sa.Column("id", sa.Uuid(), primary_key=True),
    sa.Column("observation_id", sa.Uuid(), sa.ForeignKey("observations.id"), nullable=False, index=True),
    sa.Column("kind", sa.String(16), nullable=False),
    sa.Column("reference", sa.Text(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.CheckConstraint("kind IN ('photo', 'audio', 'field_note')", name="ck_evidence_kind"),
)
reviews = sa.Table(
    "scientific_reviews", metadata,
    sa.Column("id", sa.Uuid(), primary_key=True),
    sa.Column("sequence", sa.BigInteger(), sa.Identity(), nullable=False, unique=True),
    sa.Column("observation_id", sa.Uuid(), sa.ForeignKey("observations.id"), nullable=False),
    sa.Column("reviewer_ref", sa.String(128), nullable=False),
    sa.Column("status", sa.String(24), nullable=False),
    sa.Column("rationale", sa.Text(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.UniqueConstraint("id", "observation_id", name="uq_review_observation"),
    sa.CheckConstraint("status IN ('needs_evidence', 'pending_review', 'verified', 'rejected')", name="ck_review_status"),
)
sa.Index("ix_scientific_reviews_observation_id", reviews.c.observation_id)
rewards = sa.Table(
    "reward_ledger", metadata,
    sa.Column("id", sa.Uuid(), primary_key=True),
    sa.Column("observation_id", sa.Uuid(), nullable=False),
    sa.Column("review_id", sa.Uuid(), nullable=False),
    sa.Column("policy_version", sa.String(32), nullable=False),
    sa.Column("xp", sa.Integer(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.ForeignKeyConstraint(["review_id", "observation_id"], ["scientific_reviews.id", "scientific_reviews.observation_id"], name="fk_reward_review_observation"),
    sa.UniqueConstraint("observation_id", "policy_version", name="uq_reward_observation_policy"),
    sa.CheckConstraint("xp > 0", name="ck_reward_positive_xp"),
)

define_identity(metadata)
define_bindings(metadata)
metadata.tables["identity_sessions"].append_column(
    sa.Column("discard_until", sa.DateTime(timezone=True), nullable=True))
define_commands(metadata)
define_custody(metadata)
define_associations(metadata)
