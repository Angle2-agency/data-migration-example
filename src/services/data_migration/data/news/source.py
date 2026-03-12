from logging import Logger
from typing import Iterable
from uuid import UUID

from faker.utils.text import slugify
from sqlalchemy import Connection
from sqlalchemy import Engine
from sqlalchemy import TextClause
from sqlalchemy import select
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.domain.enums import ModerationStatus
from src.domain.enums import NewsType
from src.domain.industries.industries import Industry
from src.domain.users.users import User
from src.mapping.user import UsersTable
from src.repositories.errors import UserNotExistsError
from src.services.data_migration.data.abstract import AbstractDataSource
from src.services.data_migration.data.legacy_mapping import LegacyListValuesMapping
from src.services.data_migration.schemas.news import NewsSchema
from src.services.data_migration.schemas.schemas import SIDMixin


class NewsChunkWorker(SIDMixin):
    IMAGE_CONTENT_PREFIX = 'private_url'

    def __init__(self, connection: Connection, session: Session, logger: Logger, industries: dict[int, UUID]):
        self.connection = connection
        self.session = session
        self.logger = logger
        self.industries_map = industries
        self.users_map: dict[str, User] = dict()

        self.news_ids: set[int] = set()
        self.user_emails: set[str] = set()
        self.industries: dict[int, list[int]] = dict()

    def __get_news_author(self, email: str) -> User:
        try:
            return self.users_map[email]
        except KeyError:
            self.logger.debug(f'News {email} user has not been found')
            raise UserNotExistsError

    def __get_news_type(self, source_news_type_id: int) -> NewsType:
        try:
            source_news_type = LegacyListValuesMapping.news_type[source_news_type_id]
        except KeyError:
            self.logger.debug(f'`{source_news_type_id}` not found in source news type mapping')
            return NewsType.OTHER
        try:
            news_type = NewsType(source_news_type)
        except ValueError:
            self.logger.debug(f'News type `{source_news_type}` not found')
            return NewsType.OTHER
        return news_type

    def process(self, chunk_size: int = 100, offset: int = 0) -> Iterable[NewsSchema]:
        news = list(self.connection.execute(self.__data_chunk_query(chunk_size, offset)).fetchall())
        self.news_ids = {n.CmsContentID for n in news}
        self.user_emails = set([n.UserName.lower() for n in news])

        self.__collect_users()
        self.__collect_industries()

        schemas = []
        for row in news:
            try:
                schemas.append(
                    NewsSchema(
                        user=self.__get_news_author(row.UserName.lower()),
                        text=row.Content.replace("\x00", "\uFFFD") if row.Content else '',
                        title=row.Title,
                        news_type=self.__get_news_type(row.CmsContentTypeID),
                        status=ModerationStatus(ModerationStatus.APPROVED) if row.IsApproved else ModerationStatus(
                            ModerationStatus.CREATED
                        ),
                        date_created=row.CreateDate,
                        date_updated=row.LastModDate,
                        file=f'{self.IMAGE_CONTENT_PREFIX}/{row.ImageUrl}' if row.ImageUrl else None,
                        industries=self.__get_industries(row.CmsContentID),
                        sid=slugify(f'{row.Title}-{row.CmsContentID}')
                    )
                )
            except UserNotExistsError:
                self.logger.debug(f'User not found: {row.UserName.lower()}')
        return schemas

    @staticmethod
    def __data_chunk_query(chunk_size: int, offset: int) -> TextClause:
        return text("database query stripped")

    def __collect_users(self) -> None:
        users = self.session.execute(
            select(User).where(
                UsersTable.c.email.in_(self.user_emails)
            )
        ).scalars()
        self.users_map = dict([(u.email, u) for u in users])

    def __collect_industries(self) -> None:
        industries = self.connection.execute(
            text("database query stripped")
        ).fetchall()
        for industry in industries:
            if industry.CmsContentId not in self.industries:
                self.industries[industry.CmsContentId] = []
            self.industries[industry.CmsContentId].append(industry.IndustrySectorId)

    def __get_industries(self, news_id: int) -> list[UUID]:
        if news_id not in self.industries:
            return []
        industries = []
        for legacy_industry in self.industries[news_id]:
            try:
                industries.append(self.industries_map[legacy_industry])
            except KeyError:
                self.logger.debug(f'{legacy_industry} is not found in the current industries list')
                continue
        return industries

    @staticmethod
    def __id_string_sequence(collection: set) -> str:
        return ','.join([f'{i}' for i in collection])


class NewsSource(AbstractDataSource):
    legacy_to_current_industries_mapping: dict[int, UUID] = {}

    def __init__(self, connection_pool: Engine, current_session: Session, logger: Logger):
        super().__init__(connection_pool=connection_pool, current_session=current_session, logger=logger)

        self.__fill_industries_mapping()

    def shape(self) -> int:
        assert self.connection_pool

        with self.connection_pool.connect() as connection:
            return connection.execute(text("database connection stripped")).scalar()  # type: ignore

    def fetch(self, *, chunk_size: int = 100, offset: int = 0) -> Iterable[NewsSchema]:
        assert self.connection_pool

        with self.connection_pool.connect() as connection:
            return NewsChunkWorker(
                connection, self.current_session, self.logger, self.legacy_to_current_industries_mapping
            ).process(chunk_size, offset)

    def __fill_industries_mapping(self) -> None:
        industries = self.current_session.execute(select(Industry)).scalars()
        inverse_mapping = dict((self.__sanitize_value(v), k) for k, v in LegacyListValuesMapping.industries.items())
        for industry in industries:
            title = self.__sanitize_value(industry.title)
            if title in inverse_mapping:
                self.current_session.expunge(industry)
                self.legacy_to_current_industries_mapping[inverse_mapping[title]] = industry.id

    @staticmethod
    def __sanitize_value(value: str) -> str:
        return value.strip().lower()
