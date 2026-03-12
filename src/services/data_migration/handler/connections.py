from typing import Iterable
from uuid import UUID

from sqlalchemy import text

from src.services.data_migration.handler.abstract import BaseMigrationHandler
from src.services.data_migration.schemas.users import ConnectionSIDNSchema


class UserConnectionsMigrationHandler(BaseMigrationHandler):
    CONCURRENCY_LEVEL = 1

    def startup(self, items_total: int) -> None:
        self.logger.info(f'Importing {items_total} user connections \n')

    def get_user_id_by_sidn(self, sidn: int) -> UUID:
        user_id = self.session.execute(
            text("database query stripped")
        ).scalar_one()
        return user_id

    def process_data(self, data: Iterable[ConnectionSIDNSchema]) -> None:
        for schema in data:
            try:
                try:
                    user_id = self.get_user_id_by_sidn(schema.from_user_sidn)
                    friend_id = self.get_user_id_by_sidn(schema.to_user_sidn)
                except Exception as e:
                    self.logger.debug(f"From SIDN: {schema.from_user_sidn}, to SIDN: {schema.to_user_sidn}. {e}")
                    continue

                self.session.execute(
                    text("database query stripped")
                )
            except ValueError as e:
                self.logger.debug(e)
        try:
            self.session.commit()
        except Exception as e:
            self.logger.warning(f"Exception occurred during committing session: {e}")
            self.session.rollback()
