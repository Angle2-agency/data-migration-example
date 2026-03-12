import re
from logging import Logger
from typing import Iterable

from sqlalchemy import Connection
from sqlalchemy import select
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.domain.users.users import User
from src.mapping.user import UsersTable
from src.services.data_migration.data.abstract import AbstractDataSource
from src.services.data_migration.schemas.message import MessageSchema


class MessagesChunkWorker:
    def __init__(self, connection: Connection, session: Session, logger: Logger):
        self.connection = connection
        self.session = session
        self.logger = logger

        self.user_ids: set[int] = set()
        self.users: dict[int, User]

    def process(self, chunk_size: int, offset: int) -> Iterable[MessageSchema]:
        messages = list(
            self.connection.execute(
                text("database query stripped")
            )
        )
        user_ids = {(m.FromUserId, m.ToUserId) for m in messages}
        self.user_ids = set(sum(user_ids, ()))

        self.__collect_users()

        schemas = []
        for message in messages:
            try:
                user_from = self.users[message.FromUserId]
                user_to = self.users[message.ToUserId]
            except KeyError:
                self.logger.debug('One side of conversation has not been found')
                continue
            schemas.append(
                MessageSchema(
                    message_from=user_from,
                    message_to=user_to,
                    message=self.__cleanup_message(message.Message),
                    date_sent=message.SentDate,
                    is_read=bool(message.IsRead),
                    sid=message.Id,
                )
            )

        return schemas

    @staticmethod
    def __cleanup_message(message: str) -> str:
        pattern = re.compile('^On .* wrote:\r\n', re.MULTILINE)
        return re.sub(pattern, '', message)

    def __collect_users(self) -> None:
        legacy_users = list(
            self.connection.execute(
                text("database query stripped")
            ).fetchall()
        )
        legacy_users_reverse_mapping = dict([(email.lower(), i) for i, email in legacy_users])

        users = self.session.execute(
            select(User).where(UsersTable.c.email.in_(legacy_users_reverse_mapping.keys()))
        ).scalars()
        self.users = dict([(legacy_users_reverse_mapping[user.email], user) for user in users])

    @staticmethod
    def __id_string_sequence(collection: set) -> str:
        return ','.join([f'{i}' for i in collection])


class MessagesSource(AbstractDataSource):
    def shape(self) -> int:
        assert self.connection_pool
        with self.connection_pool.connect() as connection:
            return connection.execute(
                text("database query stripped")
            ).scalar()  # type: ignore

    def fetch(self, *, chunk_size: int = 100, offset: int = 0) -> Iterable[MessageSchema]:
        assert self.connection_pool
        with self.connection_pool.connect() as connection:
            return MessagesChunkWorker(connection, self.current_session, self.logger).process(chunk_size, offset)
