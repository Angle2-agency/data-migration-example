from logging import Logger
from typing import Iterable
from uuid import UUID

from sqlalchemy import Connection
from sqlalchemy import select
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.domain.users.users import User
from src.mapping.user import UsersTable
from src.services.data_migration.data.abstract import AbstractDataSource
from src.services.data_migration.schemas.event import EventSchema
from src.services.data_migration.schemas.schemas import SIDMixin
from src.value_object.value_object import FeedItemText


class EventsChunkWorker(SIDMixin):
    THUMBNAIL_URL = 'private_url'

    def __init__(self, connection: Connection, session: Session, logger: Logger):
        self.connection = connection
        self.session = session
        self.logger = logger

        self.creator_ids: set[int] = set()
        self.events_ids: set[int] = set()
        self.users: dict[int, User] = dict()
        self.user_participants: dict[int, list[UUID]] = dict()

    def process(self, chunk_size: int = 100, offset: int = 0) -> Iterable[EventSchema]:
        chunk = list(
            self.connection.execute(
                text(
                    "database query stripped"
                )
            ).fetchall()
        )

        self.creator_ids = {event.RequestedByUserId for event in chunk}
        self.events_ids = {event.Id for event in chunk}

        self.users = self.__collect_users(self.creator_ids)
        self.__collect_user_participants()

        schemas = []
        for row in chunk:
            try:
                author = self.users[row.RequestedByUserId]
            except KeyError:
                self.logger.debug('Event author has not been found')
                continue
            try:
                FeedItemText(row.Details or row.Name)
            except ValueError:
                self.logger.debug('Invalid event description')
                continue
            schemas.append(
                EventSchema(
                    user_id=author.id,
                    name=row.Name,
                    text=row.Details or row.Name,
                    file=f'{self.THUMBNAIL_URL}/{row.ThumbnailFileName}' if row.ThumbnailFileName else None,
                    time_zone=None,
                    visibility=row.IsApproved,
                    link=row.RsvpUrl or '',
                    start_date=row.StartDate,
                    end_date=row.EndDate,
                    start_time=row.StartDate,
                    end_time=row.EndDate,
                    is_online=False,
                    country=row.CountryCode,
                    state=row.StateCode,
                    city=row.City,
                    zip_code=None,
                    address=row.Address,
                    participants=self.__get_event_participants(row.Id),
                    sid=self.get_sid(row.Id, None, None, row.Name),
                    additional_info=None
                )
            )
        return schemas

    def __collect_users(self, user_ids: set) -> dict[int, User]:
        legacy_users = list(
            self.connection.execute(
                text(
                    "database query stripped"
                )
            ).fetchall()
        )
        legacy_users_reverse_mapping = dict([(email.lower(), i) for i, email in legacy_users])

        users = self.session.execute(
            select(User).where(UsersTable.c.email.in_(legacy_users_reverse_mapping.keys()))
        ).scalars()
        return dict([(legacy_users_reverse_mapping[user.email], user) for user in users])

    def __collect_user_participants(self) -> None:
        participants = list(
            self.connection.execute(
                text(
                    "database query stripped"
                )
            ).fetchall()
        )
        users = self.__collect_users({p.CmsUserId for p in participants})
        for participant in participants:
            if participant.EventId not in self.user_participants:
                self.user_participants[participant.EventId] = []
            try:
                self.user_participants[participant.EventId].append(users[participant.CmsUserId].id)
            except KeyError:
                self.logger.debug('Event participant has not been found')

    def __get_event_participants(self, event_id: int) -> list[UUID]:
        try:
            return self.user_participants[event_id]
        except KeyError:
            pass
        return []

    @staticmethod
    def __id_string_sequence(collection: set) -> str:
        return ','.join([f'{i}' for i in collection])


class EventsSource(AbstractDataSource):
    def shape(self) -> int:
        assert self.connection_pool is not None
        with self.connection_pool.connect() as connection:
            return connection.execute(
                text(
                    "database query stripped"
                )
            ).scalar()  # type: ignore

    def fetch(self, *, chunk_size: int = 100, offset: int = 0) -> Iterable[EventSchema]:
        assert self.connection_pool is not None
        with self.connection_pool.connect() as connection:
            return EventsChunkWorker(
                connection, self.current_session, self.logger
            ).process(chunk_size, offset)
