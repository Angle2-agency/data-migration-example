from typing import Iterable

from sqlalchemy import select

from src.domain.users.users import User
from src.mapping.user import UsersTable
from src.services.data_migration.handler.abstract import BaseMigrationHandler
from src.services.data_migration.schemas.media import UserMediaSchema


class MediaMigrationHandler(BaseMigrationHandler):
    def startup(self, total: int) -> None:
        self.logger.info(f'Migrating {total} files')

    def process_data(self, data: Iterable[UserMediaSchema]) -> None:
        for row in data:
            user: User = self.session.execute(select(User).where(UsersTable.c.id == row.entity_id)).scalar_one()
            user.profile.avatar = row.profile_picture
            user.profile.background = row.background

            self.session.commit()
