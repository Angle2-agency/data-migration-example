import re
from logging import Logger
from typing import Any
from typing import Iterable
from typing import Optional
from uuid import UUID

from sqlalchemy import Connection
from sqlalchemy import Engine
from sqlalchemy import Row
from sqlalchemy import select
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.domain.industries.industries import Industry
from src.domain.interests.interests import Interest
from src.mapping.user import UsersTable
from src.services.data_migration.data.abstract import AbstractDataSource
from src.services.data_migration.data.legacy_mapping import LegacyListValuesMapping
from src.services.data_migration.schemas.schemas import SIDMixin
from src.services.data_migration.schemas.users import EducationSchema
from src.services.data_migration.schemas.users import ProjectFileSchema
from src.services.data_migration.schemas.users import ProjectSchema
from src.services.data_migration.schemas.users import SocialsSchema
from src.services.data_migration.schemas.users import UserDefaultContactSchema
from src.services.data_migration.schemas.users import UserSchema
from src.services.data_migration.schemas.users import WorkHistorySchema
from src.services.logger import logger
from src.value_object.value_object import FacebookName
from src.value_object.value_object import FirstName
from src.value_object.value_object import InstagramName
from src.value_object.value_object import LastName
from src.value_object.value_object import LinkedinName
from src.value_object.value_object import TwitterName
from src.value_object.value_object import WebsiteName


class UsersChunkWorker(SIDMixin):
    def __init__(
            self, connection: Connection, session: Session, logger: Logger, industries: dict[int, UUID],
            interests: dict[str, UUID]
    ):
        self.connection = connection
        self.session = session
        self.logger = logger
        self.industries_map = industries
        self.interests_map = interests

        self.user_ids: set = set()
        self.existing_emails: list[str] = []
        self.contacts: dict[str, Any] = dict()
        self.work_history: dict[int, list[Any]] = dict()
        self.socials: dict[int, SocialsSchema] = dict()
        self.education: dict[int, list[Any]] = dict()
        self.portfolios: dict[int, dict] = dict()
        self.industries: dict[int, list[int]] = dict()

    def process(self, chunk_size: int = 100, offset: int = 0) -> Iterable[UserSchema]:
        users = list(
            self.connection.execute(
                text("database query stripped")
            ).fetchall()
        )
        self.user_ids = {u.CmsUserId for u in users}

        self.__collect_existing_users([u.UserName.lower() for u in users])
        self.__collect_contact_information()
        self.__collect_work_history()
        self.__collect_education()
        self.__collect_portfolios()
        self.__collect_industries()
        self.__collect_socials()

        schemas = []
        for user in users:
            if user.UserName.lower() in self.existing_emails:
                self.logger.debug(f'user {user.UserName.lower()} already exists')
                continue
            try:
                contact = self.contacts[user.CmsUserId]
            except KeyError:
                self.logger.debug(f'user {user.UserName.lower()} contact has not been found. Nailing default')
                contact = UserDefaultContactSchema()
            first_name, last_name = (contact.FirstName, contact.LastName)
            if not first_name and ' ' in last_name:
                exploded = last_name.split(' ')
                first_name = exploded[0]
                last_name = exploded[1]
            try:
                FirstName(first_name.strip())
                LastName(last_name.strip())
            except ValueError as e:
                self.logger.debug(f'{user.UserName.lower()} {first_name} {last_name} {e}')
                continue
            schemas.append(
                UserSchema(
                    sid=self.get_sid(user.CmsUserId, first_name, last_name, contact.DisplayName),
                    email=user.UserName.lower(),
                    date_created=user.CreateDate,
                    date_updated=user.LastModDate,
                    date_token_used=user.LastActivityDate,
                    date_verified=user.ActivationDate,
                    is_active=user.IsActive,
                    is_blocked=user.IsLockedOut,
                    zip_code=contact.Zip,
                    first_name=first_name.strip(),
                    last_name=last_name.strip(),
                    address=f'{contact.Address1 or ""} {contact.Address2 or ""}'.strip().replace("\x00", "\uFFFD"),
                    city=contact.City[:50] if contact.City and len(contact.City) > 50 else contact.City,
                    state=contact.CmsStateCodeKey,
                    country=contact.CmsCountryCodeKey or 'US',
                    phone=contact.Phone1,
                    work_history=self.__get_user_work_history(user.CmsUserId),
                    education=self.__get_user_education(user.CmsUserId),
                    projects=self.__get_user_portfolio(user.CmsUserId),
                    industries=self.__get_industries(user.CmsUserId),
                    socials=self.__get_user_socials(user.CmsUserId),
                )
            )
        return schemas

    def __collect_existing_users(self, emails: list[str]) -> None:
        self.existing_emails = list(
            self.session.execute(
                select(UsersTable.c.email).where(UsersTable.c.email.in_(emails))
            ).scalars()
        )

    @staticmethod
    def __sanitize_url(url: Optional[str]) -> Optional[WebsiteName]:
        if not url:
            return None
        assert url
        url = url.split('\n')[0]
        url_pattern = r'https?:/{0,2}\S+?(?=[, ]|$)'
        urls = re.findall(url_pattern, url)
        for value in urls:
            if not value:
                logger.debug(f'Failed to parse url: {url}')
            if "//" not in value:
                value = value.replace("https:/", "https://").replace("http:/", "http://")
            return WebsiteName(value)
        logger.debug(f'Failed to parse url: {url}')
        return None

    def __collect_contact_information(self) -> None:
        contacts = self.connection.execute(
            text("database query stripped")
        ).fetchall()
        self.contacts = dict((c.CmsUserID, c) for c in contacts)

    def __get_user_interests(self, interests: list[str]) -> list[UUID]:
        ids = []
        for interest in interests:
            if interest.lower() in self.interests_map:
                ids.append(self.interests_map[interest.lower()])
            else:
                if not interest:
                    continue
                instance = Interest(name=interest.lower().capitalize(), autocomplete=False)
                self.session.add(instance)
                self.session.commit()
                self.interests_map[interest.lower()] = instance.id
                ids.append(instance.id)
        return ids

    def __extract_socials_from_row(self, row: Row) -> SocialsSchema:
        mapping = {
            'twitter': ('TwitterHandle', TwitterName),
            'facebook': ('Facebook', FacebookName),
            'instagram': ('Instagram', InstagramName),
            'linkedin': ('LinkedIn', LinkedinName),
        }
        schema = SocialsSchema()
        for key, value in mapping.items():
            row_name, value_object = value
            try:
                if entry := getattr(row, row_name):
                    setattr(schema, key, value_object(entry))

            except ValueError as e:
                logger.debug(f'Failed to convert {getattr(row, row_name)} to {value_object.__name__}: {e}')
        try:
            schema.website = self.__sanitize_url(row.Websites)
        except ValueError as e:
            logger.debug(f'Failed to convert {row.Websites} to WebsiteName: {e}')
        try:
            interests = [interest.strip() for interest in row.Interests.split(',') if interest] if row.Interests else []
            schema.interests = self.__get_user_interests(interests)
        except (ValueError, AttributeError, IndexError) as e:
            logger.debug(f'Failed to parse interests: {e}')

        return schema

    def __collect_socials(self) -> None:
        socials = list(
            self.connection.execute(
                text("database query stripped")
            ).fetchall()
        )
        for social in socials:
            if social.CmsUserID not in self.socials:
                self.socials[social.CmsUserID] = SocialsSchema()
            self.socials[social.CmsUserID] = self.__extract_socials_from_row(social)

    def __collect_work_history(self) -> None:
        wh = list(
            self.connection.execute(
                text("database query stripped")
            ).fetchall()
        )
        for history in wh:
            if history.CmsUserID not in self.work_history:
                self.work_history[history.CmsUserID] = []
            self.work_history[history.CmsUserID].append(history)

    def __collect_education(self) -> None:
        educations = list(
            self.connection.execute(
                text("database query stripped")
            ).fetchall()
        )
        for education in educations:
            if education.CmsUserID not in self.education:
                self.education[education.CmsUserID] = []
            self.education[education.CmsUserID].append(education)

    def __collect_portfolios(self) -> None:
        portfolios = list(
            self.connection.execute(
                text("database query stripped")
            ).fetchall()
        )
        portfolio_by_group: dict[int, list] = dict()
        for portfolio in portfolios:
            if portfolio.JSPortfolioGroupID not in portfolio_by_group:
                portfolio_by_group[portfolio.JSPortfolioGroupID] = []
            portfolio_by_group[portfolio.JSPortfolioGroupID].append(portfolio)
        for portfolio in portfolios:
            if portfolio.CmsUserID not in self.portfolios:
                self.portfolios[portfolio.CmsUserID] = dict()
            if portfolio.JSPortfolioGroupID not in self.portfolios[portfolio.CmsUserID]:
                self.portfolios[portfolio.CmsUserID][portfolio.JSPortfolioGroupID] = portfolio_by_group[
                    portfolio.JSPortfolioGroupID]  # noqa

    def __collect_industries(self) -> None:
        industries = self.connection.execute(
            text("database query stripped")
        ).fetchall()
        for industry in industries:
            if industry.CmsUserID not in self.industries:
                self.industries[industry.CmsUserID] = []
            self.industries[industry.CmsUserID].append(industry.IndustrySectorID)

    def __get_user_work_history(self, user_id: int) -> list[WorkHistorySchema]:
        if user_id not in self.work_history:
            return []
        return list(
            map(
                lambda h: WorkHistorySchema(
                    job_title=h.Title.replace("\x00", "\uFFFD"),
                    company_name=h.Company,
                    is_working=h.ToYear is None,
                    description=h.JobDescription.replace("\x00", "\uFFFD"),
                    month_from=h.FromMonth,
                    month_to=h.ToMonth,
                    years_from=h.FromYear,
                    years_to=h.ToYear
                ), self.work_history[user_id]
            )
        )

    def __get_user_socials(self, user_id: int) -> SocialsSchema:
        if user_id not in self.socials:
            return SocialsSchema()
        return self.socials[user_id]

    def __get_user_education(self, user_id: int) -> list[EducationSchema]:
        if user_id not in self.education:
            return []
        return list(
            map(
                lambda ed: EducationSchema(
                    institution=ed.InstituteName,
                    location=(ed.Location[:50] if ed.Location and len(ed.Location) > 50 else ed.Location) or '',
                    years_from=ed.FromYear,
                    years_to=ed.ToYear,
                    summary=ed.Degree or ''
                ), self.education[user_id]
            )
        )

    def __get_user_portfolio(self, user_id: int) -> list[ProjectSchema]:
        if user_id not in self.portfolios:
            return []
        projects = []
        for pid in self.portfolios[user_id].keys():
            project = None
            for data in self.portfolios[user_id][pid]:
                if project is None:
                    project = ProjectSchema(
                        name=data.GroupName[:50] if len(data.GroupName) > 50 else data.GroupName,
                        summary=data.GroupName,
                        files=[]
                    )
                    projects.append(project)
                project.files.append(
                    ProjectFileSchema(
                        file=data.FileNameHost
                    )
                )
        return projects

    def __get_industries(self, user_id: int) -> list[UUID]:
        if user_id not in self.industries:
            return []
        industries = []
        for legacy_industry in self.industries[user_id]:
            try:
                industries.append(self.industries_map[legacy_industry])
            except KeyError:
                continue
        return industries

    @staticmethod
    def __id_string_sequence(collection: set) -> str:
        return ','.join([f'{i}' for i in collection])


class UsersSource(AbstractDataSource):
    legacy_to_current_industries_mapping: dict[int, UUID] = {}
    interests_mapping: dict[str, UUID] = {}

    def __init__(self, connection_pool: Engine, current_session: Session, logger: Logger):
        super().__init__(connection_pool=connection_pool, current_session=current_session, logger=logger)

        self.__fill_industries_mapping()
        self.__fill_interests_mapping()

    def fetch(self, *, chunk_size: int = 100, offset: int = 0) -> Iterable[UserSchema]:
        assert self.connection_pool
        with self.connection_pool.connect() as connection:
            return UsersChunkWorker(
                connection,
                self.current_session,
                self.logger,
                self.legacy_to_current_industries_mapping,
                self.interests_mapping,
            ).process(chunk_size, offset)

    def shape(self) -> int:
        assert self.connection_pool

        with self.connection_pool.connect() as connection:
            return connection.execute(
                text("database query stripped")
            ).scalar()  # type: ignore

    def __fill_industries_mapping(self) -> None:
        industries = self.current_session.execute(select(Industry)).scalars()
        inverse_mapping = dict((self.__sanitize_value(v), k) for k, v in LegacyListValuesMapping.industries.items())
        for industry in industries:
            title = self.__sanitize_value(industry.title)
            if title in inverse_mapping:
                self.current_session.expunge(industry)
                self.legacy_to_current_industries_mapping[inverse_mapping[title]] = industry.id

    def __fill_interests_mapping(self) -> None:
        interests = self.current_session.execute(select(Interest)).scalars()
        self.interests_mapping = dict((self.__sanitize_value(i.name), i.id) for i in interests)

    @staticmethod
    def __sanitize_value(value: str) -> str:
        return value.strip().lower()
