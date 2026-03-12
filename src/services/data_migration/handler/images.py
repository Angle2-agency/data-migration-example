from typing import Iterable

from src.domain.admin.images import Image
from src.services.data_migration.handler.abstract import BaseMigrationHandler
from src.services.data_migration.schemas.image import ImageSchema


class ImagesMigrationHandler(BaseMigrationHandler):
    def startup(self, total: int) -> None:
        self.logger.info(f'Migrating {total} images')

    def process_data(self, data: Iterable[ImageSchema]) -> None:
        images = []
        for image in data:
            stored_image = Image(image.file_url, 0, image.title)
            stored_image.date_created = image.date_created
            images.append(stored_image)

        try:
            self.session.add_all(images)
            self.session.commit()
        except Exception as e:
            self.logger.warning(f"Exception occurred during committing session: {e}")
            self.session.rollback()
