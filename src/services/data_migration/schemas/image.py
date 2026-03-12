from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class ImageSchema(BaseModel):
    title: Optional[str]
    file_url: str
    extension: str
    date_created: datetime
