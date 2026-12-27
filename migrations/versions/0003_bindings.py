"""Separate identity resolution and ecological ownership. Never infer legacy ownership."""
import sqlalchemy as sa
from alembic import op
from terra_foundation.bindings_v1 import define

revision = "0003_bindings"
down_revision = "0002_identity"
branch_labels = None
depends_on = None


def upgrade():
    metadata = sa.MetaData()
    # Type-only FK targets for offline compilation. Neither table is recreated.
    for name in ("identity_principals", "observations"):
        sa.Table(name, metadata, sa.Column("id", sa.Uuid(), primary_key=True))
    define(metadata)
    for name in ("identity_bindings", "observation_owners"):
        metadata.tables[name].create(op.get_bind(), checkfirst=False)
    op.execute("""
        INSERT INTO identity_bindings (issuer, subject, actor, revoked)
        SELECT issuer, subject, id, false FROM identity_principals
    """)
    op.execute("""
        CREATE FUNCTION terra_binding_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'UPDATE' AND NOT OLD.revoked AND NEW.revoked
                AND ROW(NEW.issuer, NEW.subject, NEW.actor) IS NOT DISTINCT FROM
                    ROW(OLD.issuer, OLD.subject, OLD.actor) THEN
                RETURN NEW;
            END IF;
            RAISE EXCEPTION 'binding may only be retired';
        END; $$
    """)
    op.execute("""
        CREATE TRIGGER preserve_binding BEFORE UPDATE OR DELETE ON identity_bindings
        FOR EACH ROW EXECUTE FUNCTION terra_binding_guard()
    """)
    op.execute("""
        CREATE FUNCTION terra_preserve_owner() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'ownership changes require separate adjudication';
        END; $$
    """)
    op.execute("""
        CREATE TRIGGER preserve_owner BEFORE UPDATE OR DELETE ON observation_owners
        FOR EACH ROW EXECUTE FUNCTION terra_preserve_owner()
    """)


def downgrade():
    raise RuntimeError("Destructive identity downgrade disabled. Restore or migrate forward.")
