from typing import Iterable

from src.domain.searches.searches import UserSearch
from src.services.data_migration.handler.abstract import BaseMigrationHandler
from src.services.data_migration.schemas.searches import UserSavedSearchesSchema


class SavedSearchesMigrationHandler(BaseMigrationHandler):
    def startup(self, total: int) -> None:
        self.logger.info(f'Importing {total} saved searches \n')

    def process_data(self, data: Iterable[UserSavedSearchesSchema]) -> None:
        searches: list[UserSearch] = []

        for schema in data:
            searches.append(UserSearch(
                schema.user,
                schema.search_type,
                schema.first_name,
                schema.last_name,
                schema.job_title,
                schema.zip_code,
                schema.job_category,
                [],
                schema.employment_type,
                schema.connection_type,
                schema.distance,
                schema.name,
                schema.keyword,
                schema.sort_by,
                schema.company_name,
                str(schema.job_type.value) if schema.job_type else None,
                str(schema.work_place.value) if schema.work_place else None,
                schema.date_posted,
                schema.experience,
                schema.country,
                schema.state,
                schema.city
            ))
        try:
            self.session.add_all(searches)
            self.session.commit()
        except Exception as e:
            self.logger.warning(f"Exception occurred during committing session: {e}")
            self.session.rollback()
