from abc import ABC
from abc import abstractmethod
from logging import Logger
from typing import Generic
from typing import Iterable
from typing import Optional
from typing import TypeVar

from sqlalchemy import Engine
from sqlalchemy.orm import Session

T = TypeVar('T')


class AbstractDataSource(Generic[T], ABC):
    def __init__(self, connection_pool: Optional[Engine], current_session: Session, logger: Logger):
        self.connection_pool = connection_pool
        self.current_session = current_session
        self.logger = logger

    @abstractmethod
    def fetch(self, *, chunk_size: int = 100, offset: int = 0) -> Iterable[T]:
        raise NotImplementedError

    @abstractmethod
    def shape(self) -> int:
        raise NotImplementedError
