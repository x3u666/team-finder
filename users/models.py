import re

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models

from team_finder.validators import validate_github_url

from .avatars import generate_avatar


def normalize_phone(phone):
    phone = (phone or "").strip()
    if not phone:
        return None
    if not re.fullmatch(r"(?:8|\+7)[0-9]{10}", phone):
        raise ValidationError("Введите номер в формате 8XXXXXXXXXX или +7XXXXXXXXXX.")
    return f"+7{phone[-10:]}"


class UserManager(BaseUserManager):
    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email):
        return super().normalize_email(email).lower()

    def get_by_natural_key(self, email):
        return self.get(email=self.normalize_email(email))

    def create_user(self, email, password=None, **fields):
        if not email:
            raise ValueError("Укажите email.")
        if not fields.get("name") or not fields.get("surname"):
            raise ValueError("Укажите имя и фамилию.")

        user = self.model(email=self.normalize_email(email), **fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **fields):
        fields.setdefault("is_staff", True)
        fields.setdefault("is_superuser", True)
        if not fields["is_staff"] or not fields["is_superuser"]:
            raise ValueError("Для суперпользователя нужны is_staff и is_superuser.")
        return self.create_user(email, password, **fields)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField("email", unique=True)
    name = models.CharField("имя", max_length=124)
    surname = models.CharField("фамилия", max_length=124)
    avatar = models.ImageField("аватар", upload_to="avatars/", blank=True)
    phone = models.CharField("телефон", max_length=12, blank=True, null=True, unique=True)
    github_url = models.URLField("GitHub", blank=True, validators=[validate_github_url])
    about = models.TextField("о себе", max_length=256, blank=True)
    is_active = models.BooleanField("активен", default=True)
    is_staff = models.BooleanField("доступ к панели администратора", default=False)
    favorites = models.ManyToManyField(
        "projects.Project",
        blank=True,
        related_name="interested_users",
        verbose_name="избранные проекты",
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name", "surname"]
    objects = UserManager()

    class Meta:
        verbose_name = "пользователь"
        verbose_name_plural = "пользователи"

    def clean(self):
        super().clean()
        self.email = UserManager.normalize_email(self.email)
        try:
            self.phone = normalize_phone(self.phone)
        except ValidationError as error:
            raise ValidationError({"phone": error}) from error

    def save(self, *args, **kwargs):
        self.email = UserManager.normalize_email(self.email)
        self.phone = normalize_phone(self.phone)
        if self._state.adding and self.name and not self.avatar:
            self.avatar = generate_avatar(self.name)
        super().save(*args, **kwargs)

    def get_full_name(self):
        return f"{self.name} {self.surname}"

    def get_short_name(self):
        return self.name
