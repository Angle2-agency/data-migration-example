import datetime
from typing import Optional

from pydantic import BaseModel

from src.domain.enums import CompaniesSearchSortBy
from src.domain.enums import ConnectionType
from src.domain.enums import ConnectionsSortOptions
from src.domain.enums import EmploymentType
from src.domain.enums import JobDatePostedType
from src.domain.enums import JobSortByType
from src.domain.enums import JobType
from src.domain.enums import SearchType
from src.domain.enums import WorkPlaceType
from src.domain.job_categories.job_categories import JobCategory
from src.domain.users.users import User


class UserSavedSearchesSchema(BaseModel):
    class Config:
        arbitrary_types_allowed = True

    user: User
    search_type: SearchType
    job_category: Optional[JobCategory] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    job_title: Optional[str] = None
    zip_code: Optional[str] = None
    employment_type: Optional[EmploymentType] = None
    distance: Optional[int] = None
    name: Optional[str] = None
    company_name: Optional[str] = None
    sort_by: Optional[CompaniesSearchSortBy | JobSortByType | ConnectionsSortOptions] = None
    job_type: Optional[JobType] = None
    work_place: Optional[WorkPlaceType] = None
    date_posted: Optional[JobDatePostedType] = None
    experience: Optional[str] = None
    country: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    connection_type: Optional[ConnectionType] = None
    keyword: Optional[str] = None
    date_created: Optional[datetime.datetime] = None
