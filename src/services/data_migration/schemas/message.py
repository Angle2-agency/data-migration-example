from datetime import datetime

from pydantic import BaseModel

from src.domain.users.users import User


class MessageSchema(BaseModel):
    class Config:
        arbitrary_types_allowed = True

    message_from: User
    message_to: User
    message: str
    date_sent: datetime
    is_read: bool
    sid: str
