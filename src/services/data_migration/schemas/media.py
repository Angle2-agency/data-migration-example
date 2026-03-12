from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class UserMediaSchema(BaseModel):
    entity_id: UUID
    profile_picture: Optional[str]
    background: Optional[str]
