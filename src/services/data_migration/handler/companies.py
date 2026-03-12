from datetime import datetime
from typing import Iterable

from passlib.context import CryptContext
from pydantic import EmailStr
from sqlalchemy import func
from sqlalchemy import select

from src.domain.enums import JobPostingType
from src.domain.enums import UserType
from src.domain.industries.industries import Industry
from src.domain.notifications.notifications import SystemAlert
from src.domain.profiles.profiles import CompanyProfile
from src.domain.users.users import User
from src.domain.users.users import generate_random_password
from src.mapping.industries import IndustryTable
from src.mapping.user import UsersTable
from src.repositories.errors import InstanceAlreadyExistsError
from src.services.data_migration.handler.abstract import BaseMigrationHandler
from src.services.data_migration.schemas.users import CompanySchema
from src.value_object.value_object import AddressName
from src.value_object.value_object import CityName
from src.value_object.value_object import CompanyName
from src.value_object.value_object import CountryName
from src.value_object.value_object import FirstName
from src.value_object.value_object import LastName


class CompaniesMigrationHandler(BaseMigrationHandler):
    security_context: CryptContext

    def startup(self, total: int) -> None:
        self.logger.info(f'Importing {total} companies \n')

    def process_data(self, data: Iterable[CompanySchema]) -> None:
        for row in data:
            try:
                self.check_unique_sid(User, UsersTable, row.sid)
            except InstanceAlreadyExistsError:
                self.logger.debug(f'Company with SID `{row.sid}` already exists. Skipping')
                continue
            profile = CompanyProfile(
                company_name=CompanyName(row.company_name),
                website=row.website,
                first_name=FirstName(row.first_name),
                last_name=LastName(row.last_name),
                address=AddressName(row.address) if row.address else None,
                city=CityName(row.city),
                state=row.state,
                country=CountryName(row.country),
            )
            profile.facebook = row.facebook
            profile.instagram = row.instagram
            profile.linkedin = row.linkedin
            profile.twitter = row.twitter
            profile.zip_code = row.zip_code
            profile.overview = row.overview
            profile.profile_added = all([row.country, row.city, row.state, row.address, row.zip_code])

            existing_user = self.session.execute(
                select(User).where(
                    func.lower(UsersTable.c.email) == row.email.lower()
                )
            ).scalar()
            company_email = row.email
            if existing_user:
                company_email = f'{row.email}-{row.company_id}'
            company = User(
                email=EmailStr(company_email),
                date_created=row.date_created,
                user_type=UserType(UserType.COMPANY),
                password=generate_random_password(),
                hasher=self.security_context,
                profile=profile,
                is_migrated=True,
            )
            company.sid = row.sid
            if existing_user:
                company.add_admin(existing_user)
                notification = SystemAlert(
                    company,
                    f'Email for the company {profile.company_name} has to be changed.'
                )
                company.add_notification(notification)

            company.is_verified = True
            company.is_blocked = row.is_blocked
            company.date_updated = row.date_updated
            company.date_token_used = row.date_token_used
            company.date_migrated = datetime.utcnow()
            company.credits = row.credits

            if row.industries:
                company.profile.update_industries(
                    list(self.session.query(Industry).filter(IndustryTable.c.id.in_(row.industries)).all())
                )
            if row.members:
                members = self.session.execute(select(User).where(UsersTable.c.id.in_(row.members))).scalars()
                for member in members:
                    company.add_representative(member, JobPostingType.UNLIMITED)

            # can't add companies in bulk since one chunk of companies may contain duplicated emails
            try:
                self.session.add(company)
                self.session.commit()
            except Exception as e:
                self.logger.warning(f"Exception occurred during committing session: {e}")
                self.session.rollback()
