"""Frozen table definitions for 0002_identity. Do not edit after release."""
import sqlalchemy as sa


def define(metadata):
    def uid(name, **kw):
        return sa.Column(name, sa.Uuid(), nullable=False, **kw)

    def actor():
        return sa.Column("actor", sa.Uuid(), sa.ForeignKey("identity_principals.id"), nullable=False)

    def instant(name):
        return sa.Column(name, sa.DateTime(timezone=True), nullable=False)

    sa.Table("identity_principals", metadata,
             uid("id", primary_key=True),
             sa.Column("issuer", sa.String(256), nullable=False),
             sa.Column("subject", sa.String(255), nullable=False),
             sa.Column("active", sa.Boolean, nullable=False),
             sa.UniqueConstraint("issuer", "subject", name="identity_subject_key"))
    sa.Table("identity_sessions", metadata,
             sa.Column("lookup", sa.LargeBinary, primary_key=True),
             actor(), uid("workspace"), uid("context", unique=True),
             sa.Column("csrf", sa.LargeBinary, nullable=False),
             instant("expires"), instant("idle_until"),
             sa.Column("revoked", sa.Boolean, nullable=False))
    sa.Table("identity_grants", metadata,
             actor(), uid("workspace"), uid("resource"),
             sa.Column("role", sa.String(20), nullable=False),
             instant("expires"), sa.Column("revoked", sa.Boolean, nullable=False),
             sa.PrimaryKeyConstraint("actor", "workspace", "resource", "role"),
             sa.CheckConstraint("role IN ('owner','reviewer','coordinator','certifier')",
                                name="identity_known_role"))
    sa.Table("identity_audit", metadata,
             uid("id", primary_key=True), instant("occurred"),
             sa.Column("actor", sa.Uuid()),
             sa.Column("action", sa.String(32), nullable=False),
             sa.Column("outcome", sa.String(12), nullable=False))
