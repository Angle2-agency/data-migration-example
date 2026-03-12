from logging import Logger
from typing import Any
from typing import Iterable
from typing import Optional

from sqlalchemy import Engine
from sqlalchemy import text
from sqlalchemy.future import select
from sqlalchemy.orm import Session

from src.domain.enums import JobDatePostedType
from src.domain.enums import JobSortByType
from src.domain.enums import SearchType
from src.domain.job_categories.job_categories import JobCategory
from src.domain.users.users import User
from src.mapping.user import UsersTable
from src.services.data_migration.data.abstract import AbstractDataSource
from src.services.data_migration.data.legacy_mapping import LegacyListValuesMapping
from src.services.data_migration.schemas.searches import UserSavedSearchesSchema


class JobsSavedSearchSource(AbstractDataSource):
    legacy_to_current_categories_mapping: dict[int, JobCategory] = {}

    def __init__(self, connection_pool: Optional[Engine], current_session: Session, logger: Logger):
        super().__init__(connection_pool, current_session, logger)
        self.__fill_job_categories_mapping()

    def shape(self) -> int:
        assert self.connection_pool is not None
        with self.connection_pool.connect() as connection:
            return connection.execute(text("database query stripped")).scalar()  # type: ignore

    def fetch(self, *, chunk_size: int = 100, offset: int = 0) -> Iterable[UserSavedSearchesSchema]:
        assert self.connection_pool is not None
        saved_searches = []
        with self.connection_pool.connect() as connection:
            data_chunk = connection.execute(
                    text("database query stripped")
            ).fetchall()
            users = self.__collect_users(data_chunk)
            for ss in data_chunk:
                if ss.CreatorId not in users:
                    self.logger.info(f"User {ss.CreatorId} has not been found")
                    continue

                legacy_category = connection.execute(
                    text("database query stripped")
                ).scalar_one_or_none()
                mapped_category = None
                if legacy_category and legacy_category in self.legacy_to_current_categories_mapping:
                    mapped_category = self.legacy_to_current_categories_mapping[legacy_category]
                saved_searches.append(
                    UserSavedSearchesSchema(
                        user=users[ss.CreatorId],
                        search_type=SearchType.JOBS,
                        job_category=mapped_category,
                        job_title=ss.Title,
                        zip_code=ss.Zip,
                        distance=ss.Distance,
                        company_name=ss.CompanyName,
                        sort_by=JobSortByType.RECENT,
                        date_posted=JobDatePostedType.ANY,
                        country=ss.CountryCodeKey,
                        state=ss.StateCodeKey,
                        city=ss.City,
                        keyword=ss.Keywords,
                        date_created=ss.CreateDate
                    )
                )
        return saved_searches

    def __collect_users(self, data: Iterable[Any]) -> dict[int, User]:
        user_ids = {ss.CreatorId for ss in data}
        users: Iterable[User] = self.current_session.execute(  # type: ignore
            select(User).where(UsersTable.c.sidn.in_(user_ids))
        ).scalars()
        return dict([(user.sidn, user) for user in users])

    def __fill_job_categories_mapping(self) -> None:
        categories = self.current_session.execute(select(JobCategory)).scalars()
        inverse_mapping = dict((self.__sanitize_value(v), k) for k, v in LegacyListValuesMapping.job_categories.items())
        for category in categories:
            title = self.__sanitize_value(category.title)
            if title in inverse_mapping:
                self.current_session.expunge(category)
                self.legacy_to_current_categories_mapping[inverse_mapping[title]] = category

    @staticmethod
    def __sanitize_value(value: str) -> str:
        return value.strip().lower()
