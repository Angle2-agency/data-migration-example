from typing import Any
from typing import Iterable

from sqlalchemy import select
from sqlalchemy import text

from src.domain.enums import ConnectionsSortOptions
from src.domain.enums import SearchType
from src.domain.users.users import User
from src.mapping.user import UsersTable
from src.services.data_migration.data.abstract import AbstractDataSource
from src.services.data_migration.schemas.searches import UserSavedSearchesSchema


class UsersSavedSearchSource(AbstractDataSource):
    def shape(self) -> int:
        assert self.connection_pool is not None
        with self.connection_pool.connect() as connection:
            return connection.execute(text("datatabase query stripped")).scalar()  # type: ignore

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
                saved_searches.append(
                    UserSavedSearchesSchema(
                        user=users[ss.CreatorId],
                        search_type=SearchType.CONNECTIONS,
                        zip_code=ss.Zip,
                        distance=ss.Distance,
                        company_name=ss.CompanyName,
                        sort_by=ConnectionsSortOptions.DATE_LOGIN,
                        keyword=ss.Keywords,
                        date_created=ss.CreateDate,
                        first_name=ss.FirstName,
                        last_name=ss.LastName,
                        job_title=ss.JobTitle,
                    )
                )
        return saved_searches

    def __collect_users(self, data: Iterable[Any]) -> dict[int, User]:
        user_ids = {ss.CreatorId for ss in data}
        users: Iterable[User] = self.current_session.execute(  # type: ignore
            select(User).where(UsersTable.c.sidn.in_(user_ids))
        ).scalars()
        return dict([(user.sidn, user) for user in users])
