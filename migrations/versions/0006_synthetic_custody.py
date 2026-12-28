"""Append-only synthetic custody identities. No legacy enrollment."""
from alembic import op
import sqlalchemy as sa

from terra_foundation.custody_v1 import define

revision = "0006_synthetic_custody"
down_revision = "0005_observation_commands"
branch_labels = depends_on = None


def upgrade():
    meta = sa.MetaData()
    sa.Table("identity_principals", meta, sa.Column("id", sa.Uuid, primary_key=True))
    define(meta)
    for name in ("custody_permissions", "custody_assets", "custody_generations"):
        meta.tables[name].create(op.get_bind())
    op.execute("""
        CREATE FUNCTION terra_custody_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Immutable custody record' USING ERRCODE = '23514';
        END $$""")
    for name in ("custody_assets", "custody_generations"):
        op.execute(f"""CREATE TRIGGER custody_immutable BEFORE UPDATE OR DELETE OR TRUNCATE
                       ON {name} FOR EACH STATEMENT EXECUTE FUNCTION terra_custody_immutable()""")


def downgrade():
    raise RuntimeError("Destructive downgrade disabled. Repair forward or restore offline.")
