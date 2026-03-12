from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from src.domain.enums import VisibilityType
from src.domain.users.users import User


class UserUpdateCommentSchema(BaseModel):
    class Config:
        arbitrary_types_allowed = True

    user: User
    comment: str
    date_created: datetime


class UserUpdateSchema(BaseModel):
    class Config:
        arbitrary_types_allowed = True

    user: User
    sid: str
    file: Optional[str]
    text: str
    video: Optional[str]
    video_description: Optional[str]
    visibility: VisibilityType = VisibilityType.PUBLIC
    comments: list[UserUpdateCommentSchema]
    likes: list[User]
    date_created: datetime
