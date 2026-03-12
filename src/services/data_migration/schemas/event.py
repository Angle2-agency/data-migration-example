from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class EventSchema(BaseModel):
    user_id: UUID
    text: str
    file: Optional[str]
    name: str
    time_zone: Optional[str]
    visibility: bool
    link: str
    start_date: datetime
    start_time: datetime
    end_date: datetime
    end_time: datetime
    is_online: bool
    country: Optional[str]
    state: Optional[str]
    city: Optional[str]
    zip_code: Optional[str]
    address: Optional[str]
    additional_info: Optional[str]
    participants: list[UUID]
    sid: str
