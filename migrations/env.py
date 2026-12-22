"""Run explicitly with TERRA_DATABASE_URL; never during Flask startup."""
from alembic import context
from terra_foundation.db import build_engine, database_url
from terra_foundation.schema import metadata


def run_migrations():
    if context.is_offline_mode():
        context.configure(url=database_url(), target_metadata=metadata, literal_binds=True,
                          dialect_opts={"paramstyle": "named"})
        with context.begin_transaction():
            context.run_migrations()
    else:
        engine = build_engine()
        try:
            with engine.connect() as connection:
                context.configure(connection=connection, target_metadata=metadata)
                with context.begin_transaction():
                    context.run_migrations()
        finally:
            engine.dispose()


run_migrations()
