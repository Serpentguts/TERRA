"""Private ordered association history. No existing asset is enrolled."""
from alembic import op
import sqlalchemy as sa

from terra_foundation.associations_v1 import KEYS, TABLES, define

revision = "0007_evidence_associations"
down_revision = "0006_synthetic_custody"
branch_labels = depends_on = None


def upgrade():
    meta = sa.MetaData()
    for table, names in KEYS.items():
        sa.Table(table, meta, *(sa.Column(n, sa.BigInteger if n == "revision" else sa.Uuid)
                                for n in names))
        op.create_unique_constraint("uq_assoc_" + table, table, list(names))
    define(meta)
    for name in TABLES:
        meta.tables[name].create(op.get_bind())
        op.execute(f"""CREATE TRIGGER immutable_association BEFORE UPDATE OR DELETE OR TRUNCATE
                       ON {name} FOR EACH STATEMENT EXECUTE FUNCTION terra_custody_immutable()""")
    op.execute("""
        CREATE FUNCTION terra_association_count() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF (SELECT count(*) FROM association_members m
                WHERE m.observation_id=NEW.observation_id AND m.revision=NEW.revision)
                <> (SELECT member_count FROM association_events e
                    WHERE e.observation_id=NEW.observation_id AND e.revision=NEW.revision)
            THEN RAISE EXCEPTION 'Incomplete membership' USING ERRCODE='23514';
            END IF;
            RETURN NULL;
        END $$""")
    for name in ("association_events", "association_members"):
        op.execute(f"""CREATE CONSTRAINT TRIGGER membership_count AFTER INSERT ON {name}
                       DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
                       EXECUTE FUNCTION terra_association_count()""")


def downgrade():
    raise RuntimeError("Destructive downgrade disabled. Repair forward or restore offline.")
