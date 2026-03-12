from logging import Logger
from typing import Any
from typing import Iterable
from uuid import UUID

from sqlalchemy import Connection
from sqlalchemy import Engine
from sqlalchemy import select
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.domain.enums import UserType
from src.domain.industries.industries import Industry
from src.mapping.user import UsersTable
from src.services.data_migration.data.abstract import AbstractDataSource
from src.services.data_migration.data.legacy_mapping import LegacyListValuesMapping
from src.services.data_migration.schemas.schemas import SIDMixin
from src.services.data_migration.schemas.users import CompanySchema


class CompaniesChunkWorker(SIDMixin):
    def __init__(self, connection: Connection, session: Session, logger: Logger, industries: dict[int, UUID]):
        self.connection = connection
        self.session = session
        self.logger = logger
        self.industries_map = industries

        self.company_ids: set[int] = set()
        self.contacts: dict[int, Any] = dict()
        self.industries: dict[int, list[int]] = dict()
        self.members: dict[int, list[UUID]] = dict()

    def process(self, chunk_size: int = 100, offset: int = 0) -> Iterable[CompanySchema]:
        companies = list(
            self.connection.execute(
                text("database query stripped")
            )
        )
        self.company_ids = {c.EMCompanyId for c in companies}
        emails = {(f'{c.UserName.lower()}-{c.EMCompanyId}', c.UserName.lower()) for c in companies}
        self.__collect_existing_companies(set(sum(emails, ())))

        self.__collect_contact_information()
        self.__collect_industries()
        self.__collect_members()

        schemas = []
        for company in companies:
            if (company.UserName.lower() in self.existing_emails
                    or f'{company.UserName.lower()}-{company.EMCompanyId}' in self.existing_emails):
                self.logger.debug(f'user {company.CompanyName} already exists')
                continue
            try:
                contact = self.contacts[company.EMCompanyId]
            except KeyError:
                self.logger.debug(f'user {company.CompanyName} contact has not been found')
                continue
            address = f'{contact.Address1 or ""} {contact.Address2 or ""}'.strip()
            if len(address) > 50:
                address = address[:50]
            schemas.append(
                CompanySchema(
                    company_id=company.EMCompanyId,
                    company_name=company.CompanyName,
                    sid=self.get_sid(company.EMCompanyId, None, None, company.CompanyName),
                    email=company.UserName.lower(),
                    website=company.Url,
                    credits=company.JobPostingCredits or 0,
                    avatar='',
                    twitter=company.TwitterHandle,
                    facebook=company.FacebookId,
                    instagram=company.Instagram,
                    linkedin=company.LinkedIn,
                    date_created=company.CreateDate,
                    date_updated=company.LastModDate,
                    date_token_used=company.CreateDate,
                    date_verified=company.CreateDate,
                    is_active=company.IsActive,
                    is_blocked=company.IsLockedOut,
                    zip_code=contact.Zip,
                    first_name=contact.FirstName.strip() if contact.FirstName else 'Not set',
                    last_name=contact.LastName.strip() if contact.LastName else 'Not set',
                    address=address,
                    city=(contact.City[:50] if contact.City and len(contact.City) > 50 else contact.City) or '',
                    state=contact.CmsStateCodeKey,
                    country=contact.CmsCountryCodeKey or 'US',
                    user_type=company.UserType,
                    industries=self.__get_industries(company.EMCompanyId),
                    members=self.__get_members(company.EMCompanyId),
                    overview=company.CompanyProfile,
                )
            )
        return schemas

    def __collect_existing_companies(self, emails: set[str]) -> None:
        self.existing_emails = list(
            self.session.execute(
                select(UsersTable.c.email).where(
                    UsersTable.c.email.in_(emails),
                    UsersTable.c.type == UserType.COMPANY
                )
            ).scalars()
        )

    def __collect_contact_information(self) -> None:
        contacts = self.connection.execute(
            text("database query stripped")
        ).fetchall()
        self.contacts = dict((c.EMCompanyID, c) for c in contacts)

    def __collect_industries(self) -> None:
        industries = self.connection.execute(
            text("database query stripped")
        ).fetchall()
        for industry in industries:
            if industry.EMCompanyID not in self.industries:
                self.industries[industry.EMCompanyID] = []
            self.industries[industry.EMCompanyID].append(industry.IndustrySectorID)

    def __collect_members(self) -> None:
        members = list(
            self.connection.execute(
                text("database query stripped")
            ).fetchall()
        )
        users = self.session.execute(
            select(UsersTable.c.email, UsersTable.c.id).where(
                UsersTable.c.email.in_({m.UserName.lower() for m in members})
            )
        ).fetchall()
        users_mapping = dict([(u.email, u.id) for u in users])
        for member in members:
            if member.EMCompanyID not in self.members:
                self.members[member.EMCompanyID] = []
            if member.UserName.lower() in users_mapping:
                self.members[member.EMCompanyID].append(users_mapping[member.UserName.lower()])
        pass

    def __get_members(self, company_id: int) -> list[UUID]:
        if company_id not in self.members:
            return []
        return self.members[company_id]

    def __get_industries(self, company_id: int) -> list[UUID]:
        if company_id not in self.industries:
            return []
        industries = []
        for legacy_industry in self.industries[company_id]:
            try:
                industries.append(self.industries_map[legacy_industry])
            except KeyError:
                self.logger.debug(f'{legacy_industry} is not found in the current industries list')
                continue
        return industries

    @staticmethod
    def __id_string_sequence(collection: set) -> str:
        return ','.join([f'{i}' for i in collection])


class CompaniesSource(AbstractDataSource):
    legacy_to_current_industries_mapping: dict[int, UUID] = {}

    def __init__(self, connection_pool: Engine, current_session: Session, logger: Logger):
        super().__init__(connection_pool=connection_pool, current_session=current_session, logger=logger)
        assert self.connection_pool
        self.__fill_industries_mapping()

    def shape(self) -> int:
        assert self.connection_pool
        with self.connection_pool.connect() as connection:
            return connection.execute(text("database query stripped")).scalar()  # type: ignore

    def fetch(self, *, chunk_size: int = 100, offset: int = 0) -> Iterable[CompanySchema]:
        assert self.connection_pool
        with self.connection_pool.connect() as connection:
            return CompaniesChunkWorker(
                connection, self.current_session, self.logger, self.legacy_to_current_industries_mapping
            ).process(chunk_size, offset)

    def __fill_industries_mapping(self) -> None:
        industries = self.current_session.execute(select(Industry)).scalars()
        inverse_mapping = dict((self.__sanitize_value(v), k) for k, v in LegacyListValuesMapping.industries.items())
        for industry in industries:
            title = self.__sanitize_value(industry.title)
            if title in inverse_mapping:
                self.current_session.expunge(industry)
                self.legacy_to_current_industries_mapping[inverse_mapping[title]] = industry.id

    @staticmethod
    def __sanitize_value(value: str) -> str:
        return value.strip().lower()
