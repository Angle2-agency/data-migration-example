from typing import Iterable

from sqlalchemy import select

from src.domain.enums import VisibilityType
from src.domain.feed.feed import PostEvent
from src.domain.users.users import User
from src.mapping.feed import EventsTable
from src.mapping.user import UsersTable
from src.repositories.errors import InstanceAlreadyExistsError
from src.services.data_migration.handler.abstract import BaseMigrationHandler
from src.services.data_migration.schemas.event import EventSchema
from src.value_object.value_object import FeedItemText


class EventsMigrationHandler(BaseMigrationHandler):
    def startup(self, total: int) -> None:
        self.logger.info(f'Migrating {total} events')

    def process_data(self, data: Iterable[EventSchema]) -> None:
        events = []
        for row in data:
            try:
                self.check_unique_sid(PostEvent, EventsTable, row.sid)
            except InstanceAlreadyExistsError:
                self.logger.debug(f'Event with SID `{row.sid}` already exists. Skipping')
                continue
            author: User = self.session.get(User, row.user_id)  # type: ignore
            event = PostEvent(
                author,
                FeedItemText(row.text),
                row.file,
                row.name,
                row.time_zone,
                VisibilityType.PUBLIC,
                row.link,
                row.start_date,
                row.start_time,
                row.end_date,
                row.end_time,
                row.is_online,
                row.country,
                row.state,
                row.city,
                row.zip_code,
                row.address,
                None
            )
            event.sid = row.sid
            participants = self.session.execute(select(User).where(UsersTable.c.id.in_(row.participants))).scalars()
            list(map(event.add_applicant, participants))
            events.append(event)

        try:
            self.session.add_all(events)
            self.session.commit()
        except Exception as e:
            self.logger.warning(f"Exception occurred during committing session: {e}")
            self.session.rollback()
