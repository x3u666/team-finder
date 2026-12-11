from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.utils.translation import gettext_lazy as _


def validate_github_url(value):
    URLValidator(schemes=["http", "https"])(value)
    url = urlsplit(value)
    if url.hostname not in {"github.com", "www.github.com"} or url.username is not None:
        raise ValidationError(_("Укажите ссылку на GitHub."), code="invalid_github_url")
