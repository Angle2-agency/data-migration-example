from abc import ABC
from abc import abstractmethod
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from timeit import default_timer as timer
from typing import Iterable
from typing import Optional

from passlib.context import CryptContext
from sqlalchemy import Table
from sqlalchemy.orm import Session

from src.domain.chats.chats import Message
from src.domain.feed.feed import Comment
from src.domain.feed.feed import PostEvent
from src.domain.feed.feed import PostNews
from src.domain.feed.feed import PostUpdate
from src.domain.jobs.jobs import Job
from src.domain.users.users import User
from src.handlers.event.feed import ActivityLogHandler
from src.repositories.errors import InstanceAlreadyExistsError
from src.services.data_migration.data.abstract import AbstractDataSource
from src.services.interface import IndexingServiceInterface
from src.services.interface import ObserverInterface
from src.services.interface import TimeParserInterface
from src.services.logger import logger

SIDModelT = type[User | PostNews | PostUpdate | Comment | Job | Message | PostEvent]


class HandlerResult:
    def __init__(self, message: str, collection_time: float, processing_time: float):
        self.message = message
        self.collection_time = collection_time
        self.processing_time = processing_time
        self.collection_measure = 'sec.'
        self.processing_measure = 'sec.'
        if self.collection_time > 60:
            self.collection_time /= 60
            self.collection_measure = 'min.'
        if self.processing_time > 60:
            self.processing_time /= 60
            self.processing_measure = 'min.'

    def __repr__(self) -> str:
        return (f'{self.message}, took {self.collection_time:.2f} {self.collection_measure} collecting data, '
                f'{self.processing_time:.2f} {self.processing_measure} processing data')


class AbstractMigrationHandler(ABC):
    @abstractmethod
    def check_unique_sid(self, model: SIDModelT, table: Table, sid: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def startup(self, total: int) -> None:
        raise NotImplementedError

    @abstractmethod
    def process_data(self, data: Iterable) -> None:
        raise NotImplementedError


class BaseMigrationHandler(AbstractMigrationHandler):
    CHUNK_SIZE = 500
    CONCURRENCY_LEVEL = 20

    def get_handler_name(self) -> str:
        return getattr(self, 'handler_name', self.__class__.__name__)

    def check_unique_sid(self, model: SIDModelT, table: Table, sid: str) -> None:
        if hasattr(model, 'sid'):
            instance = self.session.query(model).where(table.c.sid == sid).first()
            if instance:
                raise InstanceAlreadyExistsError
        return

    def __init__(
            self,
            observer: ObserverInterface,
            sqlalchemy_session: Session,
            security_context: CryptContext,
            activity_log_handler: ActivityLogHandler,
            time_parser_service: TimeParserInterface,
            indexing_service: IndexingServiceInterface,
            source: Optional[AbstractDataSource] = None,
    ):
        self.source = source
        self.logger = logger
        self.session: Session = sqlalchemy_session
        self.observer = observer
        self.security_context = security_context
        self.activity_log_handler = activity_log_handler
        self.time_parser_service = time_parser_service
        self.indexing_service = indexing_service

    def process_data(self, data: Iterable) -> None:
        return

    def startup(self, total: int) -> None:
        return

    def handle(self) -> None:
        if not self.source and not self.logger:
            raise AttributeError('Provide source and logger for migration handler')
        assert self.source
        assert self.logger
        total = self.source.shape()
        self.startup(total)
        chunks = [(self.CHUNK_SIZE, c * self.CHUNK_SIZE) for c in range(ceil(total / self.CHUNK_SIZE))]
        with ThreadPoolExecutor(
                max_workers=self.CONCURRENCY_LEVEL
        ) as pool:
            workers = pool.map(self.process_chunk, chunks)
            for result in workers:
                self.logger.info(result)

    def process_chunk(self, chunk: tuple[int, int]) -> HandlerResult:
        assert self.source
        chunk_size, skip = chunk

        collection_start = timer()
        data = self.source.fetch(chunk_size=chunk_size, offset=skip)
        collection_end = timer()

        processing_start = timer()
        self.process_data(data)
        processing_end = timer()
        handler_name = self.get_handler_name()
        return HandlerResult(
            f"{handler_name} processed {skip}:{chunk_size} rows",
            collection_end - collection_start,
            processing_end - processing_start
        )
