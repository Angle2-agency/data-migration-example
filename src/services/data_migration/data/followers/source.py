from logging import Logger
from typing import Iterable

from sqlalchemy import Connection
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.services.data_migration.data.abstract import AbstractDataSource
from src.services.data_migration.schemas.users import FollowingSIDNSchema


class UserFollowersChunkWorker:
    def __init__(self, connection: Connection, session: Session, logger: Logger):
        self.connection = connection
        self.session = session
        self.logger = logger

    def get_followings(self, chunk_size: int, offset: int) -> set[tuple]:
        followings_sidns_query_result = list(
            self.connection.execute(
                text("database query stripped")
            ).fetchall()
        )
        followings_sidns: set[tuple] = {
            (following.company_id, following.follower_id) for following in followings_sidns_query_result
        }
        return followings_sidns

    def process(self, chunk_size: int, offset: int) -> Iterable[FollowingSIDNSchema]:
        followings = self.get_followings(chunk_size, offset)

        followings_schemas = []
        for following in followings:
            followings_schemas.append(
                FollowingSIDNSchema(
                    company_sidn=following[0],
                    follower_sidn=following[1],
                )
            )
        return followings_schemas


class UserFollowersSource(AbstractDataSource):
    def fetch(self, *, chunk_size: int = 100, offset: int = 0) -> Iterable[FollowingSIDNSchema]:
        assert self.connection_pool

        with self.connection_pool.connect() as connection:
            return UserFollowersChunkWorker(connection, self.current_session, self.logger).process(chunk_size, offset)

    def shape(self) -> int:
        assert self.connection_pool
        with self.connection_pool.connect() as connection:
            return connection.execute(
                text("database query stripped")
            ).scalar_one()
