"""Allow a single stale handle discard after independent authentication."""
import sqlalchemy as sa
from alembic import op

revision = "0004_session_discard"
down_revision = "0003_bindings"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("identity_sessions",
                  sa.Column("discard_until", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    raise RuntimeError("Destructive identity downgrade disabled. Restore or migrate forward.")
