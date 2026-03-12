from logging import Logger
from typing import Iterable
from uuid import UUID

from faker.utils.text import slugify
from sqlalchemy import Connection
from sqlalchemy import Engine
from sqlalchemy import TextClause
from sqlalchemy import select
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.domain.enums import JobStatus
from src.domain.enums import UserType
from src.domain.enums import WorkPlaceType
from src.domain.industries.industries import Industry
from src.domain.job_categories.job_categories import JobCategory
from src.domain.profiles.profiles import CompanyProfile
from src.domain.users.users import User
from src.mapping.user import UsersTable
from src.services.data_migration.data.abstract import AbstractDataSource
from src.services.data_migration.data.legacy_mapping import LegacyListValuesMapping
from src.services.data_migration.schemas.jobs import JobApplicationSchema
from src.services.data_migration.schemas.jobs import JobSchema


class JobChunkWorker:
    def __init__(
            self,
            connection: Connection,
            session: Session,
            logger: Logger,
            industries_map: dict[int, UUID],
            categories_map: dict[int, UUID]
    ):
        self.connection = connection
        self.session = session
        self.logger = logger
        self.industries_map = industries_map
        self.categories_map = categories_map
        self.users_map: dict[str, User] = dict()
        self.applicants_users_map: dict[int, User] = dict()
        self.companies_map: dict[str, User] = dict()

        self.job_ids: set[int] = set()
        self.job_emails: set[str] = set()
        self.applicants_user_ids: set[int] = set()
        self.users: dict[int, User] = dict()
        self.industries: dict[int, list[int]] = dict()
        self.categories: dict[int, list[int]] = dict()
        self.applications: dict[int, list] = dict()

    def process(self, chunk_size: int = 100, offset: int = 0) -> Iterable[JobSchema]:
        jobs = list(self.connection.execute(self.__data_chunk_query(chunk_size, offset)).fetchall())
        self.job_ids = {j.EMJobID for j in jobs}
        self.job_emails = set(sum([(j.UserName.lower(), f'{j.UserName.lower()}-{j.EMCompanyID}') for j in jobs], ()))

        self.__collect_companies()
        self.__collect_industries()
        self.__collect_categories()
        self.__collect_applications()
        self.__collect_applicant_users()

        schemas = []
        for row in jobs:
            try:
                author = self.__get_job_author(row.UserName.lower(), row.EMCompanyID)
                assert isinstance(author.profile, CompanyProfile)
                company_name = author.profile.company_name or ''
                if company_name:
                    sid = f'{row.Title}-{company_name}-{row.EMJobID}'
                else:
                    sid = f'{row.Title}-{row.EMJobID}'
                sid = slugify(sid)
                schemas.append(
                    JobSchema(
                        user=author,
                        job_title=row.Title.replace("\x00", "\uFFFD"),
                        company_name=company_name,
                        workplace=WorkPlaceType.ONSITE,
                        job_type=LegacyListValuesMapping.job_type[row.EmploymentTypeID],
                        job_categories=self.__get_job_categories(row.EMJobID),
                        industries=self.__get_industries(row.EMJobID),
                        years_experience=row.ExperienceYears,
                        salary_from=row.SalaryMin or None,
                        salary_to=row.SalaryMax or None,
                        date_created=row.CreateDate,
                        date_updated=row.LastModDate,
                        date_published=row.StartPostDate,
                        text=row.JobDescription.replace("\x00", "\uFFFD"),
                        country=author.profile.country or '',
                        city=row.Cities or author.profile.city or '',
                        state=author.profile.state or '',
                        zip_code=row.Zip or author.profile.zip_code or '',
                        applicants=self.__get_applications_list(row.EMJobID),
                        sid=sid,
                        is_active=row.IsJobActive,
                        status=JobStatus.OPEN if row.IsJobActive else JobStatus.DRAFT,
                        is_autocomplete=row.IsAutoComplete,
                    )
                )
            except ValueError as e:
                self.logger.debug(str(e))
        return schemas

    def __collect_companies(self) -> None:
        users = self.session.execute(
            select(User).where(
                UsersTable.c.type == UserType.COMPANY,
                UsersTable.c.email.in_(self.job_emails)
            )
        ).scalars()
        self.companies_map = dict([(u.email.lower(), u) for u in users])

    def __collect_industries(self) -> None:
        industries = self.connection.execute(
            text("database query stripped")
        ).fetchall()
        for industry in industries:
            if industry.EMJobID not in self.industries:
                self.industries[industry.EMJobID] = []
            self.industries[industry.EMJobID].append(industry.IndustrySectorID)

    def __collect_categories(self) -> None:
        categories = self.connection.execute(
            text("database query stripped")
        ).fetchall()
        for category in categories:
            if category.EMJobID not in self.categories:
                self.categories[category.EMJobID] = []
            self.categories[category.EMJobID].append(category.JobCategoryID)

    def __collect_applications(self) -> None:
        applications = list(
            self.connection.execute(
                text("database query stripped")
            ).fetchall()
        )
        for application in applications:
            self.applicants_user_ids.update({application.CmsUserID})
            if application.EMJobID not in self.applications:
                self.applications[application.EMJobID] = []
            self.applications[application.EMJobID].append(application)

    def __collect_applicant_users(self) -> None:
        if not self.applicants_user_ids:
            return
        legacy_users = list(
            self.connection.execute(
                text("database query stripped")
            ).fetchall()
        )
        legacy_users_reverse_mapping = dict([(email.lower(), i) for i, email in legacy_users])

        users = list(
            self.session.execute(
                select(User).where(UsersTable.c.email.in_(legacy_users_reverse_mapping.keys()))
            ).scalars()
        )
        self.applicants_users_map = dict([(legacy_users_reverse_mapping[user.email], user) for user in users])

    @staticmethod
    def __id_string_sequence(collection: set) -> str:
        return ','.join([f'{i}' for i in collection])

    @staticmethod
    def __data_chunk_query(chunk_size: int, offset: int) -> TextClause:
        return text("database query stripped")

    def __get_job_author(self, email: str, company_id: int) -> User:
        if email not in self.companies_map:
            email_company = f'{email.lower()}-{company_id}'
            if email_company not in self.companies_map:
                raise ValueError('Job company has not been found')
        else:
            return self.companies_map[email.lower()]
        return self.companies_map[email_company]

    def __get_industries(self, legacy_job_id: int) -> list[UUID]:
        if legacy_job_id not in self.industries:
            return []
        industries = []
        for legacy_industry in self.industries[legacy_job_id]:
            try:
                industries.append(self.industries_map[legacy_industry])
            except KeyError:
                self.logger.debug(f'{legacy_industry} is not found in the current industries list')
                continue
        return industries

    def __get_job_categories(self, legacy_job_id: int) -> list[UUID]:
        if legacy_job_id not in self.categories:
            return []
        categories = []
        for legacy_category in self.categories[legacy_job_id]:
            try:
                categories.append(self.categories_map[legacy_category])
            except KeyError:
                self.logger.debug(f'{legacy_category} is not found in the current categories list')
                continue
        return categories

    def __get_applications_list(self, legacy_job_id: int) -> list[JobApplicationSchema]:
        if legacy_job_id not in self.applications:
            return []
        applications = []
        for application in self.applications[legacy_job_id]:
            try:
                applicant_user = self.applicants_users_map[application.CmsUserID]
                applications.append(
                    JobApplicationSchema(
                        user=applicant_user,
                        email=applicant_user.email.lower(),
                        phone_number=applicant_user.profile.phone_number or '',
                        letter=application.ApplicationText.replace("\x00", "\uFFFD"),
                        cv_file='',
                        date_created=application.CreateDate
                    )
                )
            except KeyError:
                self.logger.debug(f'Applicant user {application.CmsUserID} is not found in the current users')
        return applications


class JobsSource(AbstractDataSource):
    legacy_to_current_industries_mapping: dict[int, UUID] = {}
    legacy_to_current_categories_mapping: dict[int, UUID] = {}

    def __init__(self, connection_pool: Engine, current_session: Session, logger: Logger):
        super().__init__(connection_pool, current_session, logger)

        self.__fill_industries_mapping()
        self.__fill_job_categories_mapping()

    def fetch(self, *, chunk_size: int = 100, offset: int = 0) -> Iterable[JobSchema]:
        assert self.connection_pool
        with self.connection_pool.connect() as connection:
            worker = JobChunkWorker(
                connection,
                self.current_session,
                self.logger,
                self.legacy_to_current_industries_mapping,
                self.legacy_to_current_categories_mapping
            )
            return worker.process(chunk_size, offset)

    def shape(self) -> int:
        assert self.connection_pool
        with self.connection_pool.connect() as connection:
            return connection.execute(text("database query stripped")).scalar_one()

    @staticmethod
    def __sanitize_value(value: str) -> str:
        return value.strip().lower()

    def __fill_industries_mapping(self) -> None:
        industries = self.current_session.execute(select(Industry)).scalars()
        inverse_mapping = dict((self.__sanitize_value(v), k) for k, v in LegacyListValuesMapping.industries.items())
        for industry in industries:
            title = self.__sanitize_value(industry.title)
            if title in inverse_mapping:
                self.current_session.expunge(industry)
                self.legacy_to_current_industries_mapping[inverse_mapping[title]] = industry.id

    def __fill_job_categories_mapping(self) -> None:
        categories = self.current_session.execute(select(JobCategory)).scalars()
        inverse_mapping = dict((self.__sanitize_value(v), k) for k, v in LegacyListValuesMapping.job_categories.items())
        for category in categories:
            title = self.__sanitize_value(category.title)
            if title in inverse_mapping:
                self.current_session.expunge(category)
                self.legacy_to_current_categories_mapping[inverse_mapping[title]] = category.id
