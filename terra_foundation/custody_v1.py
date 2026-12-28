"""Frozen synthetic custody schema v1. No object bytes, facts or locations."""
import sqlalchemy as sa


def define(metadata):
    def uuid(name):
        return sa.Column(name, sa.Uuid, nullable=False)

    def principal():
        return sa.ForeignKeyConstraint(["actor"], ["identity_principals.id"])

    sa.Table("custody_permissions", metadata, uuid("actor"), uuid("workspace"),
             sa.Column("action", sa.String(12), nullable=False),
             sa.Column("expires", sa.DateTime(timezone=True), nullable=False),
             sa.Column("epoch", sa.BigInteger, nullable=False),
             sa.Column("revoked", sa.Boolean, nullable=False),
             sa.PrimaryKeyConstraint("actor", "workspace", "action"), principal(),
             sa.CheckConstraint("action IN ('register','inspect') AND epoch > 0"))
    sa.Table("custody_assets", metadata, uuid("id"), uuid("actor"), uuid("workspace"),
             sa.PrimaryKeyConstraint("id"), principal(),
             sa.UniqueConstraint("id", "actor", "workspace"))
    sa.Table("custody_generations", metadata, uuid("id"), uuid("asset"),
             uuid("actor"), uuid("workspace"),
             sa.Column("classification", sa.String(32), nullable=False),
             sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("asset"),
             sa.ForeignKeyConstraint(["asset", "actor", "workspace"],
                                     ["custody_assets.id", "custody_assets.actor",
                                      "custody_assets.workspace"]),
             sa.CheckConstraint("classification IN ('known_derivative','unknown_origin_derivative')"))
