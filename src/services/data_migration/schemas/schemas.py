from datetime import datetime
from typing import Optional

import pycountry
from faker.utils.text import slugify


class LocationMixin:
    @staticmethod
    def get_country_from_country_code(code: str) -> Optional[str]:
        try:
            country = pycountry.countries.get(alpha_2=code)
            if country:
                country = country.name
        except LookupError:
            return None
        return country

    @staticmethod
    def get_state_from_code(code: str, country_code: str) -> Optional[str]:
        try:
            state = pycountry.subdivisions.lookup(f'{country_code}-{code}')
            if state:
                return state.name
        except LookupError:
            return None
        return state

    @classmethod
    def get_address(cls, row: dict) -> Optional[str]:
        address = row['Address1']
        if address and row['Address2']:
            address += f', {row["Address2"]}'
        return address


class DateTimeMixin:
    @staticmethod
    def parse_datetime(date: Optional[str]) -> Optional[datetime]:
        if date:
            return datetime.strptime(date, '%Y-%m-%d %H:%M:%S.%f')
        return None


class SIDMixin:
    @staticmethod
    def get_sid(
            db_id: int,
            first_name: Optional[str],
            last_name: Optional[str],
            display_name: Optional[str]
    ) -> str:
        if first_name and last_name:
            sid = slugify(f'{first_name}-{last_name}-{db_id}')
        elif display_name:
            sid = slugify(f'{display_name}-{db_id}')
        else:
            sid = slugify(f'{db_id}')
        return sid
