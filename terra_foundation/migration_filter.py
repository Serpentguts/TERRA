"""Scope Alembic's unqualified PostgreSQL reflection to non-extension tables."""
from functools import cache

from sqlalchemy import text


def reflection_filter(connection, metadata):
    # Load only during reflection, inside Alembic's transaction. Querying before
    # configure() would autobegin a transaction and could roll back an upgrade.
    @cache
    def extension_tables():
        return set(connection.scalars(text("""
            SELECT c.relname
            FROM pg_catalog.pg_class AS c
            JOIN pg_catalog.pg_depend AS d ON d.objid = c.oid
            WHERE d.classid = 'pg_catalog.pg_class'::regclass
              AND d.refclassid = 'pg_catalog.pg_extension'::regclass
              AND d.deptype = 'e' AND d.objsubid = 0
              AND c.relkind IN ('r', 'p')
              AND pg_catalog.pg_table_is_visible(c.oid)
        """)))

    def include_name(name, type_, parent_names):
        # Match Alembic's default search-path reflection. Do not filter
        # application columns, indexes, constraints or unexpected local tables.
        if type_ != "table" or parent_names.get("schema_name") is not None:
            return True
        if name not in extension_tables():
            return True
        if name in metadata.tables:
            raise RuntimeError(f"TERRA table {name!r} conflicts with an extension table")
        return False

    return include_name
