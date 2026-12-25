"""Run explicitly with TERRA_DATABASE_URL; never during Flask startup."""
from alembic import context
from terra_foundation.db import build_engine, database_url
from terra_foundation.migration_filter import reflection_filter
from terra_foundation.schema import metadata


def run_online(connection):
    context.configure(connection=connection, target_metadata=metadata,
                      include_name=reflection_filter(connection, metadata))
    with context.begin_transaction():
        context.run_migrations()


def run_migrations():
    if context.is_offline_mode():
        context.configure(url=database_url(), target_metadata=metadata, literal_binds=True,
                          dialect_opts={"paramstyle": "named"})
        with context.begin_transaction():
            context.run_migrations()
        return

    # Programmatic checks may share a caller-owned transaction.
    connection = context.config.attributes.get("connection")
    if connection is not None:
        run_online(connection)
        return

    engine = build_engine()
    try:
        with engine.connect() as connection:
            run_online(connection)
    finally:
        engine.dispose()


run_migrations()
