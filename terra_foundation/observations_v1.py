"""Frozen additive account metadata for 0005_observation_commands."""
import sqlalchemy as sa


def define(metadata):
    sa.Table("observation_heads", metadata,
             sa.Column("observation_id", sa.Uuid, sa.ForeignKey("observation_owners.observation_id"),
                       primary_key=True),
             sa.Column("workspace", sa.Uuid, nullable=False),
             sa.Column("revision", sa.BigInteger, nullable=False),
             sa.Column("withdrawn", sa.Boolean, nullable=False),
             sa.CheckConstraint("revision > 0", name="positive_observation_revision"))
    sa.Table("observation_operations", metadata,
             sa.Column("actor", sa.Uuid, sa.ForeignKey("identity_principals.id"), primary_key=True),
             sa.Column("workspace", sa.Uuid, primary_key=True),
             sa.Column("operation", sa.Uuid, primary_key=True))
    # A revision doubles as a minimal completion receipt and immutable input reference.
    sa.Table("observation_revisions", metadata,
             sa.Column("observation_id", sa.Uuid, sa.ForeignKey("observation_heads.observation_id"),
                       primary_key=True),
             sa.Column("revision", sa.BigInteger, primary_key=True),
             sa.Column("actor", sa.Uuid, nullable=False),
             sa.Column("workspace", sa.Uuid, nullable=False),
             sa.Column("operation", sa.Uuid, nullable=False),
             sa.Column("action", sa.String(12), nullable=False),
             sa.Column("consent_event", sa.Uuid, unique=True),
             sa.Column("committed", sa.DateTime(timezone=True), nullable=False),
             sa.ForeignKeyConstraint(["actor", "workspace", "operation"],
                                     ["observation_operations." + k for k in
                                      ("actor", "workspace", "operation")]),
             sa.UniqueConstraint("actor", "workspace", "operation"),
             sa.CheckConstraint("(revision = 1 AND action = 'create') OR "
                                "(revision > 1 AND action IN ('edit','privacy','withdraw'))",
                                name="observation_revision_action"))
