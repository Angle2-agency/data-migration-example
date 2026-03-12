import re
from typing import Optional

import phonenumbers
import validators
from bs4 import BeautifulSoup
from phonenumbers import NumberParseException

MULTILINE_SUMMARY_STRING_REGEX = re.compile(
    r"^[\s\w!@#$%^’`•&*()_–+{}|:\"<>?\[\];\',.\\/-]*$",
    re.UNICODE | re.MULTILINE
)


class PlainPassword:
    def __init__(self, password: str) -> None:
        valid_password = r'^(?=.*[a-zA-Z])(?=.*[0-9]).{8,}$'
        if not re.match(valid_password, password):
            raise ValueError(
                'Invalid password. '
                'Valid password must be at least 8 characters long and contain '
                'at least one number'
            )
        self._password = password

    def __str__(self) -> str:
        return self._password


class PhoneNumber:
    def __init__(self, phone_number: str) -> None:
        self.__number = re.sub(r'\D', '', phone_number)

    def __str__(self) -> str:
        return f'{self.__number}'

    def e164_normalize(self) -> str:
        try:
            phone = phonenumbers.parse('+' + self.__number, None)
            return phonenumbers.format_number(phone, phonenumbers.PhoneNumberFormat.E164)
        except NumberParseException:
            raise ValueError('Invalid phone number format')


class Email:
    def __init__(self, email: str) -> None:
        if not validators.email(email):
            raise ValueError('Invalid emails')
        self._email = email.lower()

    def __str__(self) -> str:
        return self._email


class CertificateName:
    def __init__(self, name: Optional[str], skip_regex_validation: bool = False) -> None:
        valid_first_name = r"^[a-zA-Z !@#$%^&*()+\-=\[\]{};:'\"<>,.?/|]*$"
        if not name:
            raise ValueError('Invalid certificate name')
        if len(name) > 100:
            raise ValueError('certificate name is too long')
        if not skip_regex_validation and not re.match(valid_first_name, name):
            raise ValueError(
                'Invalid certificate name. Valid certificate name can only contain alphabetic characters'
            )
        self._name = name

    def __str__(self) -> str:
        return self._name


class InstituteName:
    def __init__(self, name: Optional[str], skip_regex_validation: bool = False) -> None:
        valid_first_name = r"^[a-zA-Z !@#$%^&*()+\-=\[\]{};:'\"<>,.?/|]*$"
        if not name:
            raise ValueError("Institute name must be provided")
        if len(name) > 100:
            raise ValueError(f'Institute name is too long: {name} ({len(name)}')
        if not skip_regex_validation and not re.match(valid_first_name, name):
            raise ValueError(
                f'Invalid Institute name "{name}".'
            )
        self._name = name

    def __str__(self) -> str:
        return self._name


class FirstName:
    def __init__(self, name: Optional[str]) -> None:
        valid_name = r'^(?=.*[a-zA-Z0-9 ]).{1,50}$'
        if name is None:
            raise ValueError('Invalid first name')
        name = name.strip()
        if not re.match(valid_name, name):
            raise ValueError(
                'Invalid first name. Valid first name can only contain alphabetic characters and dashes, '
                'and to be from 1 to 50 characters long'
            )
        self._name = name

    def __str__(self) -> str:
        return self._name


class LastName:
    def __init__(self, name: Optional[str]) -> None:
        valid_name = r'^(?=.*[a-zA-Z0-9 ]).{1,50}$'
        if name is None:
            raise ValueError('Invalid last name')
        name = name.strip()
        if not re.match(valid_name, name):
            raise ValueError(
                'Invalid last name. Valid last name can only contain alphabetic characters and dashes, '
                'and to be from 1 to 50 characters long'
            )
        self._name = name

    def __str__(self) -> str:
        return self._name


class CompanyName:
    def __init__(self, name: Optional[str]) -> None:
        if name is None:
            raise ValueError('Invalid company name')
        self._name = name.strip()

    def __str__(self) -> str:
        return self._name


class CityName:
    def __init__(self, name: Optional[str]) -> None:
        if name is None:
            raise ValueError('Invalid city name')
        if len(name) > 50:
            raise ValueError('City name is too long')
        self._name = name

    def __str__(self) -> str:
        return self._name


class StateName:
    def __init__(self, name: Optional[str]) -> None:
        if name is None:
            raise ValueError('Invalid state name')
        if len(name) > 50:
            raise ValueError('State name is too long')
        self._name = name

    def __str__(self) -> str:
        return self._name


class CountryName:
    def __init__(self, name: Optional[str]) -> None:
        if name is None:
            raise ValueError('Invalid country name')
        self._name = name

    def __str__(self) -> str:
        return self._name


class ZipCodeName:
    def __init__(self, name: Optional[str]) -> None:
        if name is None:
            raise ValueError('Invalid Zip Code')
        if len(name) > 50:
            raise ValueError('Zip Code is too long')
        self._name = name

    def __str__(self) -> str:
        return self._name


class AddressName:
    def __init__(self, name: Optional[str]) -> None:
        if name is None:
            raise ValueError('Invalid address')
        if len(name) > 100:
            raise ValueError('Address is too long')
        self._name = name

    def __str__(self) -> str:
        return self._name


class EducationLocationName:
    def __init__(self, name: Optional[str]) -> None:
        if name is None:
            raise ValueError('Invalid education location')
        if len(name) > 50:
            raise ValueError('Education location is too long')
        self._name = name

    def __str__(self) -> str:
        return self._name


class SimpleTitleName:
    def __init__(self, name: str) -> None:
        valid_job_category_name = r"^[0-9]?[a-zA-Z]+(?:[ \-&]*[a-zA-Z0-9]+)*$"
        if not re.match(valid_job_category_name, name):
            raise ValueError('Invalid title. Valid title can only contain alphanumeric characters, spaces and dashes')
        self._name = name.strip()

    def __str__(self) -> str:
        return self._name


class JobTitleName:
    def __init__(self, name: Optional[str]) -> None:
        valid_job_name = r"^[a-zA-Z !@#$%^&*()+\-=\[\]{};:'\"<>,.?/|]*$"
        if not name:
            raise ValueError('Job title can not be empty')
        if len(name) > 100:
            raise ValueError('Job title is too long')
        if not re.match(valid_job_name, name):
            raise ValueError(
                'Invalid job title'
            )
        self._name = name

    def __str__(self) -> str:
        return self._name


class JobSearchTitleName:
    def __init__(self, name: str) -> None:
        valid_name = MULTILINE_SUMMARY_STRING_REGEX
        if not re.match(valid_name, name):
            raise ValueError('Invalid job title search name.')
        self._name = name

    def __str__(self) -> str:
        return self._name


class UserSummaryText:
    def __init__(self, note: str) -> None:
        cleantext = BeautifulSoup(note, "html.parser").text

        valid_note = MULTILINE_SUMMARY_STRING_REGEX
        if not re.match(valid_note, cleantext):
            raise ValueError(
                'Invalid summary. '
                'Valid summary can only contain alphanumeric characters, underscores and dashes'
            )
        self._note = note

    def __str__(self) -> str:
        return self._note


class JobSummaryText:
    def __init__(self, summary: str, skip_regex_validation: bool = True) -> None:
        cleantext = BeautifulSoup(summary, "html.parser").text

        valid_note = MULTILINE_SUMMARY_STRING_REGEX
        if not re.match(valid_note, cleantext) and not skip_regex_validation:
            raise ValueError(
                'Invalid summary. '
                'Valid job summary can only contain alphanumeric characters, underscores and dashes'
            )
        self._summary = summary

    def __str__(self) -> str:
        return self._summary


class InstituteSummaryText:
    def __init__(self, summary: str, skip_regex_validation: bool = False) -> None:
        cleantext = BeautifulSoup(summary, "html.parser").text
        valid_note = MULTILINE_SUMMARY_STRING_REGEX
        if not skip_regex_validation and not re.match(valid_note, cleantext):
            raise ValueError(
                'Invalid Institute summary. '
                'Valid Institute summary can only contain alphanumeric characters, '
                'underscores and dashes'
            )
        self._summary = summary

    def __str__(self) -> str:
        return self._summary


class WebsiteName:
    def __init__(self, name: str) -> None:
        if not validators.url(name):
            raise ValueError('Invalid website name')
        if len(name) > 200:
            raise ValueError('Link is too long')
        self._name = name

    def __str__(self) -> str:
        return self._name


class FacebookName:
    def __init__(self, name: str) -> None:
        if not validators.url(name):
            raise ValueError('Invalid facebook name')
        if 'facebook.com' not in name:
            raise ValueError('It is not a facebook name')
        self._name = name

    def __str__(self) -> str:
        return self._name


class InstagramName:
    def __init__(self, name: str) -> None:
        if not validators.url(name):
            raise ValueError('Invalid instagram name')
        if 'instagram.com' not in name:
            raise ValueError('It is not a instagram name')
        self._name = name

    def __str__(self) -> str:
        return self._name


class DiscordName:
    def __init__(self, name: str) -> None:
        if not validators.url(name):
            raise ValueError('Invalid Discord name')
        if 'discord.com' not in name:
            raise ValueError('It is not a Discord name')
        self._name = name

    def __str__(self) -> str:
        return self._name


class LinkedinName:
    def __init__(self, name: str) -> None:
        if not validators.url(name):
            raise ValueError('Invalid linkedin name')
        if 'linkedin.com' not in name:
            raise ValueError('It is not a linkedin name')
        self._name = name

    def __str__(self) -> str:
        return self._name


class TwitterName:
    def __init__(self, name: str) -> None:
        if not validators.url(name):
            raise ValueError('Invalid twitter name')
        if 'twitter.com' not in name and 'x.com' not in name:
            raise ValueError('It is not a twitter name')
        self._name = name

    def __str__(self) -> str:
        return self._name


class StripeID:
    def __init__(self, stripe_id: str) -> None:
        if not stripe_id:
            raise ValueError('Invalid stripe id')
        if len(stripe_id) > 64:
            raise ValueError('Stripe id is too long')
        self._stripe_id = stripe_id

    def __str__(self) -> str:
        return self._stripe_id


class Last4:
    """Represents last 4 digits of a credit card."""

    def __init__(self, last4: str) -> None:
        if not last4:
            raise ValueError('Invalid last4')
        if len(last4) > 4 or len(last4) < 4:
            raise ValueError('Last4 should be exactly 4 digits')
        valid_last4 = r"^[0-9]*$"
        if not re.match(valid_last4, last4):
            raise ValueError('Invalid last4. Valid last4 can only contain digits')
        self._last4 = last4

    def __str__(self) -> str:
        return self._last4


class ProjectSummaryText:
    def __init__(self, summary: str, skip_regex_validation: bool = False) -> None:
        cleantext = BeautifulSoup(summary, "html.parser").text
        valid_note = MULTILINE_SUMMARY_STRING_REGEX
        if not skip_regex_validation and not re.match(valid_note, cleantext):
            raise ValueError(
                'Invalid Project summary. '
                'Valid Project summary can only contain alphanumeric characters, '
                'underscores and dashes'
            )
        self._summary = summary

    def __str__(self) -> str:
        return self._summary


class NewsTitle:
    def __init__(self, title: str, skip_regex_validation: bool = True) -> None:
        valid_note = MULTILINE_SUMMARY_STRING_REGEX
        if not re.match(valid_note, title) and not skip_regex_validation:
            raise ValueError(
                'Invalid News Title. '
                'Valid Title can only contain alphanumeric characters, underscores and dashes'
            )
        self._title = title.strip()

    def __str__(self) -> str:
        return self._title


class FeedItemText:
    def __init__(self, description: str) -> None:
        cleantext = BeautifulSoup(description, "html.parser").text
        if len(cleantext) < 1:
            raise ValueError(
                'Invalid Description. Valid news text length must at least 1 character long'
            )
        self._description = description

    def __str__(self) -> str:
        return self._description


class ProjectName:
    def __init__(self, name: str) -> None:
        if all(char.isspace() for char in name):
            raise ValueError('Invalid project name')
        if len(name) > 50:
            raise ValueError('Project name is too long. Max length is 50 characters')
        self._name = name.strip()

    def __str__(self) -> str:
        return self._name


class JobDescriptionText:
    def __init__(self, description: str, skip_regex_validation: bool = True) -> None:
        cleantext = BeautifulSoup(description, "html.parser").text
        valid_note = MULTILINE_SUMMARY_STRING_REGEX
        if not len(cleantext) < 30000:
            raise ValueError(
                'Invalid Job description. Valid Job description must be up to 30 000 characters long'
            )
        if not re.match(valid_note, cleantext) and not skip_regex_validation:
            raise ValueError('Invalid Job description.')
        self._description = description

    def __str__(self) -> str:
        return self._description


class CompanySearchName:
    def __init__(self, name: str) -> None:
        valid_note = MULTILINE_SUMMARY_STRING_REGEX
        if not re.match(valid_note, name):
            raise ValueError('Invalid search company name.')
        self._name = name

    def __str__(self) -> str:
        return self._name


class ZipCodeSearchName:
    def __init__(self, name: str) -> None:

        if len(name) < 5:
            raise ValueError('Invalid search zip-code name. Zip_code should be at least 5 characters long')
        if len(name) == 5:
            try:
                int(name)
            except ValueError:
                raise ValueError('Invalid search Zip_code name. Zip_code should contain only digits')
        else:
            zip_code = name.split("-")
            if len(zip_code) != 2:
                raise ValueError('Invalid search Zip_code name.')
            else:
                try:
                    if len(zip_code[0]) == 5 and len(zip_code[1]) == 4:
                        int(zip_code[0])
                        int(zip_code[1])
                    else:
                        raise ValueError('Invalid search Zip_code name length.')
                except ValueError:
                    raise ValueError('Invalid search zip-code name. Zip_code should contain only digits')

        self._name = name

    def __str__(self) -> str:
        return self._name


class EventText:
    def __init__(self, text: str) -> None:
        cleantext = BeautifulSoup(text, "html.parser").text
        if not len(cleantext) < 10000:
            raise ValueError(
                'Invalid Event text. Valid Event text must be up to 10 000 characters long'
            )
        if not len(cleantext) >= 1:
            raise ValueError(
                'Invalid Event text. Valid Event text must be at least 1 character'
            )
        self._text = text

    def __str__(self) -> str:
        return self._text


class PostUpdateText:
    def __init__(self, text: str) -> None:
        cleantext = BeautifulSoup(text, "html.parser").text
        if not len(cleantext) < 10000:
            raise ValueError(
                'Invalid Post Update text. Valid Post Update must be up to 10 000 characters long'
            )
        if not len(cleantext) >= 1:
            raise ValueError(
                'Invalid Post Update text. Valid Post Update must be at least 1 character'
            )
        self._text = text

    def __str__(self) -> str:
        return self._text


class UpdateVideoDescriptionText:
    def __init__(self, description: str) -> None:
        cleantext = BeautifulSoup(description, "html.parser").text
        if not len(cleantext) < 10000:
            raise ValueError(
                'Invalid Event description. Valid Event description must be up to 10 000 characters long'
            )
        self._description = description

    def __str__(self) -> str:
        return self._description


class EventName:
    def __init__(self, name: str, skip_regex_validation: bool = True) -> None:
        if not re.match(MULTILINE_SUMMARY_STRING_REGEX, name) and not skip_regex_validation:
            raise ValueError('Invalid Event Name.')
        self._name = name.strip()

    def __str__(self) -> str:
        return self._name
