"""Frozen additive association schema. All rows append-only in PostgreSQL."""
import sqlalchemy as sa

TABLES = ("association_events", "association_claims", "association_members", "association_holds")
KEYS = {
    "custody_generations": ("id", "asset", "actor", "workspace"),
    "observation_revisions": ("observation_id", "revision", "actor", "workspace"),
}


def define(meta):
    def uid(name):
        return sa.Column(name, sa.Uuid, nullable=False)

    def number(name):
        return sa.Column(name, sa.BigInteger, nullable=False)

    def fk(columns, table, refs=None):
        return sa.ForeignKeyConstraint(columns, [table + "." + col for col in (refs or columns)])

    for table, names in KEYS.items():
        meta.tables[table].append_constraint(sa.UniqueConstraint(
            *names, name="uq_assoc_" + table))
    ref = ("observation_id", "revision")
    pair = ("observation_id", "asset")
    # The immutable event is also the transactional invalidation outbox.
    sa.Table(TABLES[0], meta, uid("observation_id"), number("revision"),
             number("member_count"), sa.PrimaryKeyConstraint(*ref),
             fk(ref, "observation_revisions"),
             sa.CheckConstraint("member_count BETWEEN 0 AND 6"))
    sa.Table(TABLES[1], meta, uid("asset"), uid("generation"), uid("actor"),
             uid("workspace"), uid("observation_id"), number("revision"), number("version"),
             sa.PrimaryKeyConstraint("asset"), sa.UniqueConstraint("generation"),
             sa.UniqueConstraint(*pair), sa.CheckConstraint("version = 2"),
             fk(ref, TABLES[0]),
             fk(("generation", "asset", "actor", "workspace"), "custody_generations",
                KEYS["custody_generations"]),
             fk(KEYS["observation_revisions"], "observation_revisions"))
    sa.Table(TABLES[2], meta, uid("observation_id"), number("revision"), number("ordinal"),
             uid("asset"), sa.PrimaryKeyConstraint(*ref, "ordinal"),
             sa.UniqueConstraint(*ref, "asset"), sa.CheckConstraint("ordinal BETWEEN 0 AND 5"),
             fk(ref, TABLES[0]), fk(pair, TABLES[1]))
    sa.Table(TABLES[3], meta, uid("asset"), uid("observation_id"), number("revision"),
             number("version"), sa.PrimaryKeyConstraint("asset"), fk(ref, TABLES[0]),
             fk(pair, TABLES[1]), sa.CheckConstraint("version = 3"))
