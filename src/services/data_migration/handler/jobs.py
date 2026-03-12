from typing import Iterable

from pydantic import EmailStr

from src.domain.industries.industries import Industry
from src.domain.job_categories.job_categories import JobCategory
from src.domain.jobs.jobs import Job
from src.mapping.industries import IndustryTable
from src.mapping.job_categories import JobCategoryTable
from src.mapping.jobs import JobsTable
from src.repositories.errors import InstanceAlreadyExistsError
from src.services.data_migration.handler.abstract import BaseMigrationHandler
from src.services.data_migration.schemas.jobs import JobSchema
from src.value_object.value_object import PhoneNumber


class JobMigrationHandler(BaseMigrationHandler):
    CHUNK_SIZE = 1000

    def startup(self, total: int) -> None:
        self.logger.info(f'Importing {total} jobs \n')

    def process_data(self, data: Iterable[JobSchema]) -> None:
        jobs = []
        for schema in data:
            try:
                self.check_unique_sid(Job, JobsTable, schema.sid)
            except InstanceAlreadyExistsError:
                self.logger.debug(f'Job with SID `{schema.sid}` already exists. Skipping')
                continue
            categories = self.session.query(JobCategory).filter(JobCategoryTable.c.id.in_(schema.job_categories)).all()
            industries = self.session.query(Industry).filter(IndustryTable.c.id.in_(schema.industries)).all()
            job = Job(
                schema.user,
                schema.job_title,
                schema.company_name,
                schema.workplace,
                schema.job_type,
                categories,
                industries,
                schema.years_experience,
                schema.salary_from,
                schema.salary_to,
                text=schema.text,
            )
            job.status = schema.status.value
            job.is_active = schema.is_active
            job.sid = schema.sid
            job.is_autocomplete = schema.is_autocomplete
            job.date_created = schema.date_created
            job.date_updated = schema.date_updated
            job.date_published = schema.date_published
            job.country = schema.country
            job.city = schema.city
            job.zip_code = schema.zip_code
            job.state = schema.state
            for applicant in schema.applicants:
                job.add_applicant(
                    user=applicant.user,
                    email=EmailStr(applicant.email),
                    phone_number=PhoneNumber(applicant.phone_number),
                    letter=applicant.letter,
                    cv_file=applicant.cv_file,
                    experience=None,
                    date_created=applicant.date_created,
                )

            jobs.append(job)
        try:
            self.session.add_all(jobs)
            self.session.commit()
        except Exception as e:
            self.logger.warning(f"Exception occurred during committing session: {e}")
            self.session.rollback()
