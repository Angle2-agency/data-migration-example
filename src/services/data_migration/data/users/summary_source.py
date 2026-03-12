from logging import Logger
from typing import Iterable

from sqlalchemy import Connection
from sqlalchemy import Engine
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.services.data_migration.data.abstract import AbstractDataSource
from src.services.data_migration.schemas.users import UserSummaryLocationUpdateSchema


class UserSummarySource(AbstractDataSource):

    def __init__(self, connection_pool: Engine, current_session: Session, logger: Logger):
        super().__init__(connection_pool=connection_pool, current_session=current_session, logger=logger)

    def shape(self) -> int:
        assert self.connection_pool

        with self.connection_pool.connect() as connection:
            return connection.execute(
                text("database query stripped")
            ).scalar()  # type: ignore

    def fetch(self, *, chunk_size: int = 100, offset: int = 0) -> Iterable[UserSummaryLocationUpdateSchema]:
        assert self.connection_pool

        with self.connection_pool.connect() as connection:
            users = list(
                connection.execute(
                    text(
                        "database query stripped"
                    )
                ).fetchall()
            )
            user_ids = {u.CmsUserId for u in users}
            coordinates = self.__collect_location_information(connection, user_ids)
            summaries = self.__collect_summary_information(connection, user_ids)

        return [
            UserSummaryLocationUpdateSchema(
                user_id=user.CmsUserId,
                summary=summaries[user.CmsUserId] if user.CmsUserId in summaries else None,
                longitude=coordinates[user.CmsUserId][0] if user.CmsUserId in coordinates else None,
                latitude=coordinates[user.CmsUserId][1] if user.CmsUserId in coordinates else None,
            ) for user in users
        ]

    def __collect_location_information(self, connection: Connection, user_ids: set) -> dict:
        contacts = connection.execute(
            text(
                "database query stripped"
            )
        ).fetchall()
        return dict((c.CmsUserID, (c.Longitude, c.Latitude)) for c in contacts)

    def __collect_summary_information(self, connection: Connection, user_ids: set) -> dict:
        summaries = connection.execute(
                text("database query stripped")
        ).fetchall()
        return dict((s.CmsUserID, s.Summary) for s in summaries)

    @staticmethod
    def __id_string_sequence(collection: set) -> str:
        return ','.join([f'{i}' for i in collection])
