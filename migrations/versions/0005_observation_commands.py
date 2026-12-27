"""Explicit enrollment only. Existing owners and observations remain unchanged."""
from alembic import op
import sqlalchemy as sa

from terra_foundation.observations_v1 import define

revision = "0005_observation_commands"
down_revision = "0004_session_discard"
branch_labels = None
depends_on = None


def upgrade():
    metadata = sa.MetaData()
    sa.Table("identity_principals", metadata, sa.Column("id", sa.Uuid, primary_key=True))
    sa.Table("observation_owners", metadata,
             sa.Column("observation_id", sa.Uuid, primary_key=True))
    define(metadata)
    for name in ("observation_heads", "observation_operations", "observation_revisions"):
        metadata.tables[name].create(op.get_bind(), checkfirst=False)


def downgrade():
    raise RuntimeError("Destructive observation downgrade disabled. Repair forward or restore offline.")
