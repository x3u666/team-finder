from tempfile import TemporaryDirectory

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from users.models import User

from .models import Project


class ProjectWorkflowTests(TestCase):
    @classmethod
    def setUpClass(cls):
        media_root = cls.enterClassContext(TemporaryDirectory())
        cls.enterClassContext(override_settings(MEDIA_ROOT=media_root))
        super().setUpClass()

    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user(
            email="anna@example.com",
            password="unusual-demo-password",
            name="Анна",
            surname="Орлова",
        )
        cls.member = User.objects.create_user(
            email="oleg@example.com",
            password="unusual-demo-password",
            name="Олег",
            surname="Зуев",
        )
        cls.project = Project.objects.create(name="Путеводитель", owner=cls.author)
        cls.project.participants.add(cls.author)

    def setUp(self):
        project = {"pk": self.project.pk}
        self.detail_url = reverse("project_detail", kwargs=project)
        self.edit_url = reverse("project_edit", kwargs=project)
        self.complete_url = reverse("project_complete", kwargs=project)
        self.participate_url = reverse("project_toggle_participate", kwargs=project)
        self.create_url = reverse("project_create")

    def test_public_project_list_paginates_newest_first(self):
        newer = Project.objects.bulk_create([
            Project(name=f"Проект {index}", owner=self.author) for index in range(12)
        ])

        first = self.client.get(reverse("project_list"))
        second = self.client.get(reverse("project_list"), {"page": 2})

        self.assertEqual(first.status_code, 200)
        self.assertEqual(list(first.context["page_obj"]), list(reversed(newer)))
        self.assertEqual(second.status_code, 200)
        self.assertEqual(list(second.context["page_obj"]), [self.project])

    def test_guest_can_view_project_but_cannot_create_or_join(self):
        detail = self.client.get(self.detail_url)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.context["project"], self.project)
        self.assertFalse(detail.context["can_manage_project"])
        self.assertFalse(detail.context["can_participate"])

        login = reverse("users:login")
        self.assertRedirects(self.client.get(self.create_url), f"{login}?next={self.create_url}")
        self.assertRedirects(self.client.get(self.edit_url), f"{login}?next={self.edit_url}")
        self.assertEqual(self.client.post(self.participate_url).status_code, 403)
        self.assertEqual(self.client.post(self.complete_url).status_code, 403)
        self.assertEqual(self.project.participants.count(), 1)

    def test_project_creation_assigns_author_and_accepts_empty_github_link(self):
        self.client.force_login(self.member)

        created = self.client.post(self.create_url, {"name": "Новый проект", "status": "open"})

        project = Project.objects.get(name="Новый проект")
        self.assertRedirects(created, reverse("project_detail", kwargs={"pk": project.pk}))
        self.assertEqual(project.owner, self.member)
        self.assertEqual(list(project.participants.all()), [self.member])
        self.assertEqual(project.github_url, "")

    def test_project_forms_validate_name_and_github_host(self):
        self.client.force_login(self.author)

        invalid = self.client.post(self.create_url, {
            "name": "",
            "status": "open",
            "github_url": "https://example.com/repository",
        })

        self.assertEqual(invalid.status_code, 200)
        self.assertEqual(set(invalid.context["form"].errors), {"name", "github_url"})
        self.assertEqual(Project.objects.count(), 1)

        github_url = "https://github.com/opensource/team-finder"
        updated = self.client.post(self.edit_url, {
            "name": "Обновлённый проект",
            "description": "Описание",
            "status": "open",
            "github_url": github_url,
        })

        self.assertRedirects(updated, self.detail_url)
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, "Обновлённый проект")
        self.assertEqual(self.project.github_url, github_url)

    def test_only_author_can_manage_project(self):
        self.client.force_login(self.member)
        detail = self.client.get(self.detail_url)
        self.assertFalse(detail.context["can_manage_project"])
        self.assertTrue(detail.context["can_participate"])
        self.assertEqual(self.client.get(self.edit_url).status_code, 403)
        self.assertEqual(self.client.post(self.edit_url, {"name": "Чужой проект"}).status_code, 403)
        self.assertEqual(self.client.post(self.complete_url).status_code, 403)

        self.client.force_login(self.author)
        detail = self.client.get(self.detail_url)
        self.assertTrue(detail.context["can_manage_project"])
        self.assertFalse(detail.context["can_participate"])
        self.assertEqual(self.client.post(self.participate_url).status_code, 403)
        edit = self.client.get(self.edit_url)
        self.assertTrue(edit.context["is_edit"])
        self.assertEqual(edit.context["form"].initial["name"], self.project.name)

    def test_member_can_join_then_leave_a_closed_project_but_cannot_rejoin(self):
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(self.participate_url).status_code, 405)

        joined = self.client.post(self.participate_url)
        self.assertEqual(joined.status_code, 200)
        self.assertEqual(joined.json(), {
            "status": "ok", "participant": True, "participant_count": 2, "project_status": "open",
        })
        self.assertTrue(self.project.participants.filter(pk=self.member.pk).exists())

        self.client.force_login(self.author)
        self.assertEqual(self.client.get(self.complete_url).status_code, 405)
        completed = self.client.post(self.complete_url)
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(completed.json(), {"status": "ok", "project_status": "closed"})
        self.assertEqual(self.client.post(self.complete_url).status_code, 409)

        self.client.force_login(self.member)
        self.assertTrue(self.client.get(self.detail_url).context["can_participate"])
        left = self.client.post(self.participate_url)
        self.assertEqual(left.status_code, 200)
        self.assertEqual(left.json(), {
            "status": "ok", "participant": False, "participant_count": 1,
            "project_status": "closed",
        })
        self.assertEqual(self.client.post(self.participate_url).status_code, 409)
        self.assertFalse(self.client.get(self.detail_url).context["can_participate"])
        self.assertEqual(list(self.project.participants.all()), [self.author])

    def test_ajax_action_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.author)
        detail = client.get(self.detail_url)
        token = detail.cookies["csrftoken"].value

        self.assertEqual(client.post(self.complete_url).status_code, 403)
        accepted = client.post(self.complete_url, HTTP_X_CSRFTOKEN=token)
        self.assertEqual(accepted.status_code, 200)
