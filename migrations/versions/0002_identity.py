"""Add internal identity foundations without binding any existing observation."""
import sqlalchemy as sa
from alembic import op
from terra_foundation.identity_v1 import define

revision = "0002_identity"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade():
    tables = sa.MetaData()
    define(tables)
    tables.create_all(op.get_bind(), checkfirst=False)
    op.execute("""
        CREATE FUNCTION terra_keep_identity() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF ROW(NEW.id, NEW.issuer, NEW.subject) IS DISTINCT FROM
               ROW(OLD.id, OLD.issuer, OLD.subject) THEN
                RAISE EXCEPTION 'principal binding is immutable';
            END IF;
            RETURN NEW;
        END; $$
    """)
    op.execute("""
        CREATE TRIGGER immutable_identity BEFORE UPDATE ON identity_principals
        FOR EACH ROW EXECUTE FUNCTION terra_keep_identity()
    """)


def downgrade():
    raise RuntimeError("Destructive identity downgrade disabled. Restore or migrate forward.")
