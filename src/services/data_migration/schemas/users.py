from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel

from src.domain.enums import InviteStatus
from src.domain.users.users import User
from src.value_object.value_object import DiscordName
from src.value_object.value_object import FacebookName
from src.value_object.value_object import InstagramName
from src.value_object.value_object import LinkedinName
from src.value_object.value_object import TwitterName
from src.value_object.value_object import WebsiteName
from .schemas import DateTimeMixin
from .schemas import LocationMixin
from .schemas import SIDMixin


class SocialsSchema(BaseModel):
    website: Optional[WebsiteName] = None
    facebook: Optional[FacebookName] = None
    instagram: Optional[InstagramName] = None
    discord: Optional[DiscordName] = None
    linkedin: Optional[LinkedinName] = None
    twitter: Optional[TwitterName] = None
    interests: list[UUID] = []

    class Config:
        arbitrary_types_allowed = True


class WorkHistorySchema(BaseModel):
    job_title: str
    company_name: str
    is_working: bool
    description: str
    month_from: Optional[int]
    month_to: Optional[int]
    years_from: Optional[int]
    years_to: Optional[int]


class EducationSchema(BaseModel):
    institution: str
    location: str
    years_from: Optional[int]
    years_to: Optional[int]
    summary: Optional[str]


class ProjectFileSchema(BaseModel):
    file: str


class ProjectSchema(BaseModel):
    name: str
    summary: Optional[str]
    files: list[ProjectFileSchema]


class UserSchema(BaseModel, LocationMixin, SIDMixin, DateTimeMixin):
    sid: str
    email: str
    date_created: datetime
    date_updated: Optional[datetime]
    date_token_used: Optional[datetime]
    date_verified: Optional[datetime]
    is_active: bool
    is_blocked: bool
    zip_code: Optional[str]
    first_name: str
    last_name: str
    address: Optional[str]
    city: Optional[str]
    state: Optional[str]
    country: Optional[str]
    phone: Optional[str]
    work_history: list[WorkHistorySchema]
    education: list[EducationSchema]
    projects: list[ProjectSchema]
    industries: list[UUID]
    socials: SocialsSchema


class CompanySchema(BaseModel, LocationMixin, SIDMixin, DateTimeMixin):
    company_id: int
    company_name: str
    sid: str
    email: str
    website: Optional[str]
    credits: int = 0
    avatar: Optional[str]
    twitter: Optional[str]
    facebook: Optional[str]
    instagram: Optional[str]
    linkedin: Optional[str]
    date_created: datetime
    date_updated: Optional[datetime]
    date_token_used: Optional[datetime]
    date_verified: Optional[datetime]
    is_active: bool
    is_blocked: bool
    zip_code: Optional[str]
    first_name: str
    last_name: str
    address: Optional[str]
    city: Optional[str]
    state: Optional[str]
    country: Optional[str]
    user_type: str
    industries: list[UUID]
    members: list[UUID]
    overview: Optional[str]


class ConnectionSchema(BaseModel):
    user: User
    friend: User
    date_created: datetime
    date_updated: Optional[datetime]
    status: InviteStatus

    class Config:
        arbitrary_types_allowed = True


class ConnectionSIDNSchema(BaseModel):
    from_user_sidn: int
    to_user_sidn: int


class FollowingSIDNSchema(BaseModel):
    company_sidn: int
    follower_sidn: int


class UserDefaultContactSchema(BaseModel):
    DisplayName: str = 'System user'
    Zip: str = '90291'
    FirstName: str = 'System'
    LastName: str = 'User'
    City: str = 'Venice'
    CmsStateCodeKey: str = 'CA'
    CmsCountryCodeKey: str = 'US'
    Phone1: Optional[str] = None
    Address1: str = ''
    Address2: str = ''


class UserSummaryLocationUpdateSchema(BaseModel):
    user_id: int
    summary: Optional[str]
    longitude: Optional[float]
    latitude: Optional[float]
