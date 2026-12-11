from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from projects.models import Project

DEMO_PASSWORD = "12345"
DEMO_ADMIN_EMAIL = "admin@test.ru"
DEMO_PROJECTS = (
    (
        "alena@test.ru",
        "Алёна",
        "Орлова",
        "Карта городских маршрутов",
        "Собираем прогулочные маршруты. Ищем дизайнера и разработчика интерфейса.",
    ),
    (
        "victor@test.ru",
        "Виктор",
        "Ким",
        "Планировщик домашних дел",
        "Делаем общий календарь и список задач для семьи.",
    ),
    (
        "vladimir@test.ru",
        "Владимир",
        "Волков",
        "Библиотека настольных игр",
        "Каталог игр, которыми можно обмениваться в своём городе.",
    ),
)


class Command(BaseCommand):
    help = "Готовит демонстрационные аккаунты, проекты и админку для локальной проверки."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Команда доступна только при DJANGO_DEBUG=True.")

        users = get_user_model().objects
        admin = users.filter(email=DEMO_ADMIN_EMAIL).first()
        if admin is None:
            users.create_superuser(
                DEMO_ADMIN_EMAIL, DEMO_PASSWORD, name="Администратор", surname="TeamFinder"
            )
        elif not (admin.is_active and admin.is_staff and admin.is_superuser):
            raise CommandError("Адрес демоадминистратора уже занят другим пользователем.")
        else:
            self.set_demo_password(admin)

        for email, name, surname, title, description in DEMO_PROJECTS:
            user = users.filter(email=email).first()
            if user is None:
                user = users.create_user(email, DEMO_PASSWORD, name=name, surname=surname)
            elif user.is_staff or user.is_superuser:
                raise CommandError(f"Адрес демоаккаунта {email} уже занят администратором.")
            else:
                self.set_demo_password(user)

            project = Project.objects.filter(owner=user, name=title).first()
            if project is None:
                project = Project.objects.create(owner=user, name=title, description=description)
                project.participants.add(user)

        self.stdout.write(
            self.style.SUCCESS("Демонстрационные аккаунты, проекты и админка готовы.")
        )

    @staticmethod
    def set_demo_password(user):
        if not user.check_password(DEMO_PASSWORD):
            user.set_password(DEMO_PASSWORD)
            user.save(update_fields=["password"])
