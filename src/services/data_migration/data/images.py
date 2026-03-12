from typing import Iterable

from sqlalchemy import text

from src.services.data_migration.data.abstract import AbstractDataSource
from src.services.data_migration.schemas.image import ImageSchema


class ImagesSource(AbstractDataSource):
    STORAGE_PREFIX_URL = 'private_url'

    def shape(self) -> int:
        assert self.connection_pool is not None
        with self.connection_pool.connect() as connection:
            return connection.execute(text(
                "database query stripped"
            )).scalar()  # type: ignore

    def fetch(self, *, chunk_size: int = 100, offset: int = 0) -> Iterable[ImageSchema]:
        assert self.connection_pool is not None
        with self.connection_pool.connect() as connection:
            chunk = connection.execute(text(
                "database query stripped"
            )).fetchall()
        return list(map(lambda image: ImageSchema(
            title=image.Name,
            file_url=f'{self.STORAGE_PREFIX_URL}/{image.FileName}',
            extension=f'.{image.Type}',
            date_created=image.CreateDate
        ), chunk))
