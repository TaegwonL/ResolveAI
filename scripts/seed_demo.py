import json
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.database import initialize_database, make_engine, write_transaction
from app.models import Ticket
from app.schemas import TicketCreate
from app.ticket_service import create_ticket_record


DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "demo" / "tickets.json"


class DemoTicket(TicketCreate):
    key: Annotated[str, StringConstraints(max_length=40, pattern=r"^demo-[0-9]+$")]


class DemoDataset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_version: int
    tickets: list[DemoTicket]


def seed_demo(engine: Engine) -> int:
    dataset = DemoDataset.model_validate_json(DATA_FILE.read_text(encoding="utf-8"))
    keys = {record.key for record in dataset.tickets}
    if len(keys) != len(dataset.tickets):
        raise ValueError("Demo dataset contains duplicate keys")

    with Session(engine) as session, write_transaction(session):
        existing = set(session.scalars(select(Ticket.demo_key).where(Ticket.demo_key.in_(keys))))
        for record in dataset.tickets:
            if record.key not in existing:
                create_ticket_record(session, record, demo_key=record.key)
    return len(keys - existing)


def main() -> None:
    engine = make_engine()
    try:
        initialize_database(engine)
        created = seed_demo(engine)
        print(json.dumps({"demo_tickets_created": created}))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
