"""Group messages by service ID, keeping messages without IDs separate."""
from dataclasses import dataclass

from .extract import Entities, extract
from .ingest import Message


@dataclass(frozen=True)
class Thread:
    id: str
    messages: list[Message]
    entities: Entities

    @property
    def latest(self) -> Message:
        return self.messages[-1]


def group_messages(messages: list[Message]) -> list[Thread]:
    groups: dict[str, list[Message]] = {}
    for message in messages:
        entities = extract(message.text)
        key = entities.ticket_id if entities.ticket_id and not entities.ambiguous and not entities.malformed else message.id
        groups.setdefault(key, []).append(message)
    return [Thread(key, sorted(items, key=lambda m: (m.received, m.id)),
                   extract(max(items, key=lambda m: (m.received, m.id)).text))
            for key, items in groups.items()]
