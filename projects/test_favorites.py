from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import Project


@override_settings(TASK_VERSION="1")
class FavoriteTests(TestCase):
    @classmethod
    def setUpClass(cls):
        media = cls.enterClassContext(TemporaryDirectory())
        cls.enterClassContext(override_settings(MEDIA_ROOT=media))
        super().setUpClass()

    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.alice = users.create_user("a@example.test", name="Алиса", surname="Орлова")
        cls.bob = users.create_user("b@example.test", name="Борис", surname="Ким")
        cls.project = Project.objects.create(name="Каталог игр", owner=cls.bob)
        cls.other_project = Project.objects.create(name="Карта маршрутов", owner=cls.alice)

    def test_toggle_updates_catalog_detail_and_private_page(self):
        self.client.force_login(self.alice)
        toggle = reverse("project_toggle_favorite", args=[self.project.pk])
        detail = reverse("project_detail", args=[self.project.pk])
        favorites = reverse("project_favorites")

        self.assertEqual(self.client.get(toggle).status_code, 405)
        self.assertEqual(self.client.post(toggle).json(), {"status": "ok", "favorited": True})
        self.assertTrue(self.client.get(detail).context["project"].is_favorited)
        listed = self.client.get(reverse("project_list")).context["projects"]
        self.assertEqual(
            {project.pk: project.is_favorited for project in listed},
            {self.project.pk: True, self.other_project.pk: False},
        )
        self.assertEqual(list(self.client.get(favorites).context["projects"]), [self.project])

        other_client = Client()
        other_client.force_login(self.bob)
        self.bob.favorites.add(self.other_project)
        self.assertEqual(
            list(other_client.get(favorites).context["projects"]), [self.other_project]
        )
        self.assertFalse(other_client.get(detail).context["project"].is_favorited)

        self.assertEqual(self.client.post(toggle).json(), {"status": "ok", "favorited": False})
        self.assertEqual(list(self.client.get(favorites).context["projects"]), [])

    def test_guest_and_csrf_failures_cannot_change_favorites(self):
        toggle = reverse("project_toggle_favorite", args=[self.project.pk])
        favorites = reverse("project_favorites")
        login = reverse("users:login")
        self.assertRedirects(self.client.get(favorites), f"{login}?next={favorites}")
        response = self.client.post(toggle)
        self.assertEqual(response.status_code, 403)
        self.assertTrue(response.json()["login_url"].startswith(f"{login}?next="))
        self.assertFalse(self.project.interested_users.exists())

        client = Client(enforce_csrf_checks=True)
        client.force_login(self.alice)
        self.assertEqual(client.post(toggle).status_code, 403)
        self.assertFalse(self.project.interested_users.exists())
        client.get(reverse("project_list"))
        csrf = client.cookies["csrftoken"].value
        self.assertEqual(client.post(toggle, HTTP_X_CSRFTOKEN=csrf).status_code, 200)
        self.assertTrue(self.alice.favorites.filter(pk=self.project.pk).exists())
