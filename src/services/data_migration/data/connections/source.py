from logging import Logger
from typing import Iterable

from sqlalchemy import Connection
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.services.data_migration.data.abstract import AbstractDataSource
from src.services.data_migration.schemas.users import ConnectionSIDNSchema


class UserConnectionsChunkWorker:
    def __init__(self, connection: Connection, session: Session, logger: Logger):
        self.connection = connection
        self.session = session
        self.logger = logger

    def get_connections(self, chunk_size: int, offset: int) -> set[tuple]:
        connections_sidns_query_result = list(
            self.connection.execute(
                text("database query stripped")
            ).fetchall()
        )
        connections_sidns: set[tuple] = {
            (connection.FromUserId, connection.ToUserId) for connection in connections_sidns_query_result
        }
        return connections_sidns

    def process(self, chunk_size: int, offset: int) -> Iterable[ConnectionSIDNSchema]:
        connections = self.get_connections(chunk_size, offset)

        connection_schemas = []
        for connection in connections:
            connection_schemas.append(
                ConnectionSIDNSchema(
                    from_user_sidn=connection[0],
                    to_user_sidn=connection[1],
                )
            )
        return connection_schemas


class UserConnectionsSource(AbstractDataSource):
    def fetch(self, *, chunk_size: int = 100, offset: int = 0) -> Iterable[ConnectionSIDNSchema]:
        assert self.connection_pool

        with self.connection_pool.connect() as connection:
            return UserConnectionsChunkWorker(connection, self.current_session, self.logger).process(chunk_size, offset)

    def shape(self) -> int:
        assert self.connection_pool
        with self.connection_pool.connect() as connection:
            return connection.execute(text("database query stripped")).scalar_one()
