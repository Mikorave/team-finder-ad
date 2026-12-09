import re
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError

from .constants import PHONE_SUBSCRIBER_LENGTH

PHONE_PATTERN = re.compile(rf"(?:8|\+7)([0-9]{{{PHONE_SUBSCRIBER_LENGTH}}})")


def normalize_phone(value):
    if not value:
        return ""
    match = PHONE_PATTERN.fullmatch(value)
    if not match:
        raise ValidationError("Введите телефон в формате 8XXXXXXXXXX или +7XXXXXXXXXX.")
    return "+7" + match[1]


def validate_phone(value):
    normalize_phone(value)


def validate_github_url(value):
    try:
        url = urlsplit(value)
        valid = (
            url.scheme in ("http", "https")
            and url.hostname in ("github.com", "www.github.com")
            and not url.username
            and not url.password
        )
    except ValueError:
        valid = False
    if not valid:
        raise ValidationError("Укажите ссылку на github.com.")
