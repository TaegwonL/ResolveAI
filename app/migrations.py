from sqlalchemy import Connection, inspect

from app.models import TicketHistory


SCHEMA_VERSION = 5


def upgrade_database(connection: Connection) -> None:
    version = connection.exec_driver_sql("PRAGMA user_version").scalar_one()
    if version > SCHEMA_VERSION:
        raise RuntimeError("This database requires a newer ResolveAI version")
    if version == SCHEMA_VERSION:
        return

    if inspect(connection).has_table("ticket_history"):
        # Older timeline constraints omit newer event types. No table references this timeline as a parent.
        connection.exec_driver_sql("ALTER TABLE ticket_history RENAME TO ticket_history_previous")
        connection.exec_driver_sql("DROP INDEX IF EXISTS ix_ticket_history_ticket_created_id")
        TicketHistory.__table__.create(connection)
        columns = "id, ticket_id, action, old_value, new_value, actor, created_at"
        connection.exec_driver_sql(
            f"INSERT INTO ticket_history ({columns}) SELECT {columns} FROM ticket_history_previous"
        )
        connection.exec_driver_sql("DROP TABLE ticket_history_previous")

    connection.exec_driver_sql(f"PRAGMA user_version = {SCHEMA_VERSION}")
