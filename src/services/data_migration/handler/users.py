from datetime import datetime
from typing import Iterable

from passlib.context import CryptContext
from pydantic import EmailStr
from sqlalchemy import select

from src.domain.enums import UserType
from src.domain.industries.industries import Industry
from src.domain.interests.interests import Interest
from src.domain.profiles.profiles import UserProfile
from src.domain.users.users import User
from src.domain.users.users import generate_random_password
from src.mapping.industries import IndustryTable
from src.mapping.interests import InterestsTable
from src.mapping.user import UsersTable
from src.repositories.errors import InstanceAlreadyExistsError
from src.services.data_migration.handler.abstract import BaseMigrationHandler
from src.services.data_migration.schemas.users import UserSchema
from src.services.data_migration.schemas.users import UserSummaryLocationUpdateSchema
from src.value_object.value_object import CertificateName
from src.value_object.value_object import CityName
from src.value_object.value_object import CountryName
from src.value_object.value_object import EducationLocationName
from src.value_object.value_object import FirstName
from src.value_object.value_object import InstituteName
from src.value_object.value_object import InstituteSummaryText
from src.value_object.value_object import LastName
from src.value_object.value_object import StateName


class UserMigrationHandler(BaseMigrationHandler):
    security_context: CryptContext

    def startup(self, total: int) -> None:
        self.logger.info(f'Importing {total} users \n')

    def process_data(self, data: Iterable[UserSchema]) -> None:
        users = []
        for row in data:
            try:
                self.check_unique_sid(User, UsersTable, row.sid)
            except InstanceAlreadyExistsError:
                self.logger.debug(f'User with SID `{row.sid}` already exists. Skipping')
                continue
            profile = UserProfile(
                first_name=FirstName(row.first_name),
                last_name=LastName(row.last_name),
                city=CityName(row.city) if row.city else None,
                state=StateName(row.state) if row.state else None,
                country=CountryName(row.country),
            )
            profile.address = row.address if row.address else None
            profile.zip_code = row.zip_code
            user = User(
                email=EmailStr(row.email),
                date_created=row.date_created,
                user_type=UserType(UserType.INDIVIDUAL),
                password=generate_random_password(),
                hasher=self.security_context,
                profile=profile,
                is_migrated=True,
            )
            user.is_verified = True
            user.sid = row.sid
            user.is_blocked = row.is_blocked
            user.date_updated = row.date_updated
            user.date_token_used = row.date_token_used
            user.date_migrated = datetime.utcnow()
            user.is_paid = True
            user.date_paid = datetime.utcnow()
            assert isinstance(user.profile, UserProfile)
            for history in row.work_history:
                user.profile.add_work_experience(
                    history.job_title, history.company_name, None, history.is_working, history.description,
                    history.month_from or 1, history.years_from or 1970,
                    history.month_to, history.years_to, []
                )
            for education in row.education:
                user.profile.add_education(
                    InstituteName(education.institution, skip_regex_validation=True),
                    EducationLocationName(education.location),
                    education.years_from, education.years_to,
                    CertificateName(education.summary or ' ', skip_regex_validation=True),
                    InstituteSummaryText(education.summary or '', skip_regex_validation=True)
                )
            if row.industries:
                user.profile.update_industries(
                    list(self.session.query(Industry).filter(IndustryTable.c.id.in_(row.industries)).all())
                )

            if row.socials.interests:
                user.profile.update_interests(
                    list(self.session.query(Interest).filter(InterestsTable.c.id.in_(row.socials.interests)).all())
                )
            user.profile.update_socials(
                website=row.socials.website,
                facebook=row.socials.facebook,
                instagram=row.socials.instagram,
                discord=row.socials.discord,
                linkedin=row.socials.linkedin,
                twitter=row.socials.twitter,
            )
            job_title = None
            current_work_exp = next(filter(lambda x: x.is_working, user.profile.work_experiences), None)
            if current_work_exp:
                job_title = current_work_exp.job_title
            user.profile.job_title = job_title
            user.profile.profile_added = all([row.country, row.city, row.state, row.zip_code, job_title])
            users.append(user)
        try:
            self.session.add_all(users)
            self.session.commit()
        except Exception as e:
            self.logger.warning(f"Exception occurred during committing session: {e}")
            self.session.rollback()


class UserSummaryLocationMigrationHandler(BaseMigrationHandler):
    def startup(self, total: int) -> None:
        self.logger.info(f'Updating {total} users summary and location \n')

    def process_data(self, data: Iterable[UserSummaryLocationUpdateSchema]) -> None:
        for row in data:
            user = self.session.execute(select(User).where(UsersTable.c.sidn == row.user_id)).scalar()
            try:
                if user is None:
                    self.logger.warning(f'User {row.user_id} has not been found.')
                    continue
                if not user.longitude and row.longitude:
                    user.longitude = row.longitude
                if not user.latitude and row.latitude:
                    user.latitude = row.latitude
                if user.is_individual() and not user.profile.summary and row.summary:  # type: ignore
                    user.profile.summary = row.summary  # type: ignore
                self.session.commit()
            except Exception as e:
                self.logger.warning(f"Exception occurred during committing session: {e}")
                self.session.rollback()
