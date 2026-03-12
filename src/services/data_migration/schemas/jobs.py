from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel

from src.domain.enums import JobStatus
from src.domain.enums import JobType
from src.domain.enums import WorkPlaceType
from src.domain.users.users import User


class JobApplicationSchema(BaseModel):
    class Config:
        arbitrary_types_allowed = True

    user: User
    email: str
    phone_number: str
    letter: str
    cv_file: str
    date_created: datetime


class JobSchema(BaseModel):
    class Config:
        arbitrary_types_allowed = True

    user: User
    sid: str
    job_title: str
    company_name: str
    workplace: WorkPlaceType
    job_type: JobType
    job_categories: list[UUID]
    industries: list[UUID]
    applicants: list[JobApplicationSchema]
    years_experience: Optional[int]
    salary_from: Optional[float]
    salary_to: Optional[float]
    date_created: datetime
    date_updated: Optional[datetime]
    date_published: Optional[datetime]
    text: str
    country: str
    city: str
    state: str
    zip_code: str
    is_active: bool
    status: JobStatus
    is_autocomplete: bool
