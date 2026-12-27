"""Frozen additional metadata for 0003_bindings."""
import sqlalchemy as sa


def define(metadata):
    def actor():
        return sa.Column("actor", sa.Uuid(), sa.ForeignKey("identity_principals.id"), nullable=False)

    sa.Table("identity_bindings", metadata,
             sa.Column("issuer", sa.String(256), primary_key=True),
             sa.Column("subject", sa.String(255), primary_key=True),
             actor(), sa.Column("revoked", sa.Boolean, nullable=False),
             sa.CheckConstraint("length(trim(issuer)) > 0 AND length(trim(subject)) > 0",
                                name="nonempty_identity_binding"))
    sa.Table("observation_owners", metadata,
             sa.Column("observation_id", sa.Uuid(), sa.ForeignKey("observations.id"), primary_key=True),
             actor())
