from django.contrib.auth import SESSION_KEY
from django.test import TestCase, override_settings
from django.urls import reverse

from projects.models import Project

from .models import User


TEST_STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


@override_settings(TASK_VERSION="1", STORAGES=TEST_STORAGES)
class ParticipantFilterTests(TestCase):
    @classmethod
    def create_user(cls, name):
        return User.objects.create_user(email=f"{name}@example.test", name=name, surname="Тест")

    @classmethod
    def setUpTestData(cls):
        cls.viewer = cls.create_user("viewer")
        cls.favorite_owner = cls.create_user("favorite-owner")
        cls.joined_owner = cls.create_user("joined-owner")
        cls.fan = cls.create_user("fan")
        cls.member = cls.create_user("member")
        cls.unrelated = cls.create_user("unrelated")

        cls.owned_project = Project.objects.create(owner=cls.viewer, name="Первый свой проект")
        second_owned = Project.objects.create(owner=cls.viewer, name="Второй свой проект")
        for project in (cls.owned_project, second_owned):
            project.participants.add(cls.viewer, cls.member)
        cls.fan.favorites.add(cls.owned_project, second_owned)

        favorite = Project.objects.create(owner=cls.favorite_owner, name="Избранный проект")
        second_favorite = Project.objects.create(
            owner=cls.favorite_owner, name="Ещё один избранный проект"
        )
        cls.viewer.favorites.add(favorite, second_favorite)
        joined = Project.objects.create(owner=cls.joined_owner, name="Проект с моим участием")
        joined.participants.add(cls.joined_owner, cls.viewer)

    def test_filters_match_only_the_selected_relation_without_duplicates(self):
        self.client.force_login(self.viewer)
        filters = {
            "owners-of-favorite-projects": self.favorite_owner,
            "owners-of-participating-projects": self.joined_owner,
            "interested-in-my-projects": self.fan,
            "participants-of-my-projects": self.member,
        }
        for selection, match in filters.items():
            with self.subTest(selection=selection):
                response = self.client.get(reverse("users:list"), {"filter": selection})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context["active_filter"], selection)
                self.assertEqual(list(response.context["page_obj"]), [match])

    def test_invalid_and_guest_filters_leave_the_full_list_in_newest_order(self):
        cases = [(False, "owners-of-favorite-projects"), (True, "unknown-filter")]
        for authenticated, selection in cases:
            with self.subTest(authenticated=authenticated):
                if authenticated:
                    self.client.force_login(self.viewer)
                response = self.client.get(reverse("users:list"), {"filter": selection})
                self.assertEqual(response.context["active_filter"], "")
                self.assertEqual(response.context["query_prefix"], "")
                self.assertEqual(
                    list(response.context["page_obj"]), list(User.objects.order_by("-pk"))
                )

    def test_pagination_keeps_the_filter_and_lists_twelve_matches_per_page(self):
        extra_members = [self.create_user(f"member{number}") for number in range(12)]
        self.owned_project.participants.add(*extra_members)
        self.client.force_login(self.viewer)
        selection = "participants-of-my-projects"
        url = reverse("users:list")

        first_page = self.client.get(url, {"filter": selection})
        self.assertEqual(list(first_page.context["page_obj"]), list(reversed(extra_members)))
        self.assertContains(first_page, f"?filter={selection}&amp;page=2")
        second_page = self.client.get(url, {"filter": selection, "page": 2})
        self.assertEqual(list(second_page.context["page_obj"]), [self.member])


@override_settings(
    STORAGES=TEST_STORAGES,
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class AccountTests(TestCase):
    password = "Macaw-Vegetable-732!"
    new_password = "Pineapple-Canvas-529!"

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            email="maria@example.test", name="Мария", surname="Соколова", password=cls.password
        )
        User.objects.create_user(
            email="andrey@example.test", name="Андрей", surname="Иванов", phone="+79991234567"
        )

    def test_login_accepts_normalized_email_and_rejects_external_redirect(self):
        login_url = reverse("users:login")
        credentials = {"email": "MARIA@Example.Test", "password": self.password}
        response = self.client.post(login_url, {**credentials, "password": "incorrect"})
        self.assertFormError(response.context["form"], None, "Неверный имейл или пароль")
        response = self.client.post(login_url, {**credentials, "next": "https://example.test/"})
        self.assertRedirects(response, reverse("project_list"), fetch_redirect_response=False)
        self.assertEqual(self.client.session[SESSION_KEY], str(self.user.pk))

    def test_password_change_validates_old_password_and_keeps_session(self):
        self.client.force_login(self.user)
        url = reverse("users:change_password")
        data = {"new_password1": self.new_password, "new_password2": self.new_password}
        invalid = self.client.post(url, {**data, "old_password": "incorrect"})
        old_password_error = invalid.context["form"].errors.as_data()["old_password"][0]
        self.assertEqual(old_password_error.code, "password_incorrect")
        response = self.client.post(url, {**data, "old_password": self.password})
        self.assertRedirects(response, reverse("users:profile", args=[self.user.pk]))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.new_password))
        self.assertEqual(self.client.get(reverse("users:edit_profile")).status_code, 200)

    def test_profile_rejects_phone_already_used_in_the_other_supported_format(self):
        self.client.force_login(self.user)
        url = reverse("users:edit_profile")
        data = {"name": self.user.name, "surname": self.user.surname, "email": self.user.email}
        duplicate = self.client.post(url, {**data, "phone": "89991234567"})
        self.assertEqual(duplicate.context["form"].errors.as_data()["phone"][0].code, "unique")
        self.user.refresh_from_db()
        self.assertIsNone(self.user.phone)

        response = self.client.post(url, {**data, "phone": "89991234568"})
        self.assertRedirects(response, reverse("users:profile", args=[self.user.pk]))
        self.user.refresh_from_db()
        self.assertEqual(self.user.phone, "+79991234568")

    def test_superuser_can_change_another_users_password(self):
        superuser = User.objects.create_superuser(
            email="admin@example.test", name="Ирина", surname="Морозова", password=self.password
        )
        self.client.force_login(superuser)
        url = reverse("admin:auth_user_password_change", args=[self.user.pk])
        fields = {
            "usable_password": "true",
            "password1": self.new_password,
            "password2": self.new_password,
        }
        response = self.client.post(url, fields)
        self.assertRedirects(
            response,
            reverse("admin:users_user_change", args=[self.user.pk]),
            fetch_redirect_response=False,
        )
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.new_password))

    def test_admin_short_login_only_works_with_debug_enabled(self):
        demo_admin = User.objects.create_superuser(
            email="admin@test.ru", name="Администратор", surname="TeamFinder", password="12345"
        )
        login_url = reverse("admin:login")
        admin_url = reverse("admin:index")
        data = {"username": "admin", "password": "12345", "next": admin_url}

        with self.settings(DEBUG=False):
            response = self.client.post(login_url, data)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn(SESSION_KEY, self.client.session)

            response = self.client.post(login_url, {**data, "username": demo_admin.email})
            self.assertRedirects(response, admin_url, fetch_redirect_response=False)
            self.client.logout()

        with self.settings(DEBUG=True):
            response = self.client.post(login_url, data)
            self.assertRedirects(response, admin_url, fetch_redirect_response=False)
            self.assertEqual(self.client.session[SESSION_KEY], str(demo_admin.pk))
