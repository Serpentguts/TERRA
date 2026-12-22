"""Run explicitly with TERRA_DATABASE_URL; never during Flask startup."""
from alembic import context
from terra_foundation.db import build_engine, database_url
from terra_foundation.schema import metadata


def include_object(obj, name, type_, reflected, compare_to):
    # PostGIS owns this system table; it is not part of TERRA's application schema.
    # Do not let Alembic autogenerate a destructive DROP TABLE for the extension.
    return not (type_ == "table" and reflected and compare_to is None
                and name == "spatial_ref_sys")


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
                context.configure(connection=connection, target_metadata=metadata,
                                  include_object=include_object)
                with context.begin_transaction():
                    context.run_migrations()
        finally:
            engine.dispose()


run_migrations()
