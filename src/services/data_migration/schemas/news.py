from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel

from src.domain.enums import ModerationStatus
from src.domain.enums import NewsType
from src.domain.enums import VisibilityType
from src.domain.users.users import User


class NewsCommentSchema(BaseModel):
    class Config:
        arbitrary_types_allowed = True

    user: User
    comment: str
    date_created: datetime


class NewsSchema(BaseModel):
    class Config:
        arbitrary_types_allowed = True

    user: User
    sid: str
    date_created: datetime
    date_updated: Optional[datetime] = None
    title: str
    file: Optional[str]
    text: Optional[str]
    visibility: VisibilityType = VisibilityType.PUBLIC
    industries: list[UUID]
    news_type: NewsType
    status: ModerationStatus
