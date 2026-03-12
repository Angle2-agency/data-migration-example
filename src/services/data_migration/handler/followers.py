from typing import Iterable
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from src.services.data_migration.handler.abstract import BaseMigrationHandler
from src.services.data_migration.schemas.users import FollowingSIDNSchema


class UserFollowersMigrationHandler(BaseMigrationHandler):
    CONCURRENCY_LEVEL = 1

    def startup(self, items_total: int) -> None:
        self.logger.info(f'Importing {items_total} followers \n')

    def get_user_id_by_sidn(self, sidn: int) -> UUID:
        user_id = self.session.execute(
            text("database query stripped")
        ).scalar_one()
        return user_id

    def process_data(self, data: Iterable[FollowingSIDNSchema]) -> None:
        for schema in data:
            try:
                try:
                    company_id = self.get_user_id_by_sidn(schema.company_sidn)
                    follower_id = self.get_user_id_by_sidn(schema.follower_sidn)
                except Exception as e:
                    self.logger.debug(
                        f"Company SIDN: {schema.company_sidn}, follower SIDN: {schema.follower_sidn}. {e}"
                    )
                    continue

                self.session.execute(
                    text("database query stripped")
                )
            except SQLAlchemyError as e:
                self.logger.error(e)
        try:
            self.session.commit()
        except Exception as e:
            self.logger.warning(f"Exception occurred during committing session: {e}")
            self.session.rollback()
