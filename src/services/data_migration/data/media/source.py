from logging import Logger
from typing import Iterable
from typing import Optional
from uuid import UUID

from sqlalchemy import Connection
from sqlalchemy import Engine
from sqlalchemy import select
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.domain.enums import UserType
from src.domain.users.users import User
from src.mapping.user import UsersTable
from src.services.data_migration.data.abstract import AbstractDataSource
from src.services.data_migration.schemas.media import UserMediaSchema


class MediaSource(AbstractDataSource):
    LOGO_PREFIX = {
        'USER': 'private_url',
        'COMPANY': 'private_url'
    }
    BACKGROUND_PREFIX = {
        'USER': 'private_url',
        'COMPANY': 'private_url'
    }

    def __init__(self, connection_pool: Engine, current_session: Session, logger: Logger):
        super().__init__(connection_pool=connection_pool, current_session=current_session, logger=logger)

        self.users: dict[int, UUID] = dict()
        self.companies: dict[int, UUID] = dict()

    def shape(self) -> int:
        assert self.connection_pool
        with self.connection_pool.connect() as connection:
            return connection.execute(
                text("database query stripped")
            ).scalar()  # type: ignore

    def fetch(self, *, chunk_size: int = 100, offset: int = 0) -> Iterable[UserMediaSchema]:
        query = "database query stripped"

        assert self.connection_pool
        with self.connection_pool.connect() as connection:
            media = list(connection.execute(text(query)).fetchall())

            self.__collect_users(connection, {u.EntityId for u in filter(lambda i: i.source == 'USER', media)})
            self.__collect_companies(connection, {u.EntityId for u in filter(lambda i: i.source == 'COMPANY', media)})

            schemas = []
            for images in media:
                entity_id = self.__get_entity_id(images.EntityId, images.source)
                if not entity_id:
                    self.logger.debug('Corresponding user has not been found')
                    continue
                schemas.append(
                    UserMediaSchema(
                        entity_id=entity_id,
                        profile_picture=self.__profile_picture(images.ThumbnailFileName, images.source),
                        background=self.__background_picture(images.BackgroundFileName, images.source),
                    )
                )
            return schemas

    def __get_entity_id(self, entity_id: int, source: str) -> Optional[UUID]:
        try:
            if source == 'USER':
                return self.users[entity_id]
            if source == 'COMPANY':
                return self.companies[entity_id]
        except KeyError:
            pass
        return None

    def __profile_picture(self, picture: Optional[str], account_type: str) -> Optional[str]:
        if not picture:
            return None
        return f'{self.LOGO_PREFIX[account_type]}{picture}'

    def __background_picture(self, picture: Optional[str], account_type: str) -> Optional[str]:
        if not picture:
            return None
        return f'{self.BACKGROUND_PREFIX[account_type]}{picture}'

    def __collect_users(self, connection: Connection, user_ids: set[int]) -> None:
        if not user_ids:
            return None
        users = connection.execute(
            text("database query stripped")
        ).fetchall()
        id_email_mapping = dict([(u.UserName.lower(), u.CmsUserId) for u in users])
        existing_users = self.current_session.execute(
            select(User).where(
                UsersTable.c.email.in_(id_email_mapping.keys()), UsersTable.c.type == UserType.INDIVIDUAL
            )
        ).scalars()
        for user in existing_users:
            self.users[id_email_mapping[user.email]] = user.id

    def __collect_companies(self, connection: Connection, company_ids: set[int]) -> None:
        if not company_ids:
            return None
        companies = list(
            connection.execute(
                text("database query stripped")
            ).fetchall()
        )
        id_email_mapping = dict([(c.UserName.lower(), c.EMCompanyId) for c in companies])
        id_email_mapping |= dict([(f'{c.UserName.lower()}-{c.EMCompanyId}', c.EMCompanyId) for c in companies])

        existing_users = self.current_session.execute(
            select(User).where(
                UsersTable.c.email.in_(id_email_mapping.keys()), UsersTable.c.type == UserType.COMPANY
            )
        ).scalars()
        for user in existing_users:
            self.companies[id_email_mapping[user.email]] = user.id

    @staticmethod
    def __id_string_sequence(collection: set) -> str:
        return ','.join([f'{i}' for i in collection])
