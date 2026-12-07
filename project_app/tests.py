from tempfile import TemporaryDirectory

from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from user_app.models import User

from .models import Project


class ProjectTests(TestCase):
    def setUp(self):
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        settings = override_settings(MEDIA_ROOT=media.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.owner = User.objects.create_user(
            email="owner@example.com", name="Иван", surname="Петров"
        )
        self.projects = [
            Project.objects.create(name=f"Проект {number}", owner=self.owner)
            for number in range(13)
        ]

    def test_home_redirect_and_project_pagination(self):
        url = reverse("projects:project_list")
        self.assertRedirects(self.client.get("/"), url)
        response = self.client.get(url)
        self.assertEqual(len(response.context["page_obj"]), 12)
        self.assertEqual(response.context["page_obj"][0], self.projects[-1])
        self.assertEqual(len(self.client.get(url, {"page": 2}).context["page_obj"]), 1)
        self.assertEqual(self.client.get(url, {"page": "invalid"}).status_code, 200)

    def test_closed_project_is_available_only_by_direct_link(self):
        project = self.projects[-1]
        project.status = Project.Status.CLOSED
        project.save()
        response = self.client.get(reverse("projects:project_list"))
        self.assertNotIn(project, response.context["projects"])
        self.assertContains(self.client.get(project.get_absolute_url()), project.name)

    def test_invalid_status_rejected_by_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Project.objects.create(name="Ошибка", owner=self.owner, status="wrong")

    def test_user_relations_and_owner_deletion(self):
        project = self.projects[0]
        project.participants.add(self.owner)
        self.owner.favorites.add(project)
        self.assertIn(project, self.owner.participated_projects.all())
        self.assertIn(self.owner, project.interested_users.all())
        self.owner.delete()
        self.assertFalse(Project.objects.exists())

    def test_public_lists_and_missing_pages(self):
        response = self.client.get(reverse("users:participants"))
        self.assertContains(response, "Иван Петров")
        self.assertEqual(self.client.get("/projects/99999/").status_code, 404)
        self.assertEqual(self.client.get("/users/99999/").status_code, 404)
        self.assertEqual(self.client.post(reverse("projects:project_list")).status_code, 405)

    def test_publish_project_assigns_author_and_participant(self):
        self.client.force_login(self.owner)
        url = reverse("projects:create_project")
        response = self.client.post(
            url,
            {
                "name": "Командный проект",
                "status": "open",
                "github_url": "https://github.com/team/demo",
                "owner": 99999,
            },
        )
        project = Project.objects.get(name="Командный проект")
        self.assertRedirects(response, project.get_absolute_url())
        self.assertEqual(project.owner, self.owner)
        self.assertEqual(list(project.participants.all()), [self.owner])

    def test_project_form_rejects_empty_name_and_external_repository(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("projects:create_project"),
            {
                "name": " ",
                "status": "open",
                "github_url": "https://github.com.example.org/team/demo",
            },
        )
        self.assertEqual(set(response.context["form"].errors), {"name", "github_url"})
        self.assertEqual(Project.objects.count(), 13)

    def test_only_author_can_edit_and_complete_project(self):
        project = self.projects[0]
        edit_url = reverse("projects:edit_project", args=[project.pk])
        complete_url = reverse("projects:complete_project", args=[project.pk])
        self.assertRedirects(self.client.get(edit_url), f"{reverse('users:login')}?next={edit_url}")
        visitor = User.objects.create_user(
            email="visitor@example.com", name="Анна", surname="Иванова"
        )
        self.client.force_login(visitor)
        self.assertEqual(self.client.get(edit_url).status_code, 403)
        self.assertEqual(self.client.post(edit_url).status_code, 403)
        self.assertEqual(self.client.post(complete_url).status_code, 403)

        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(edit_url).context["form"].initial["name"], project.name)
        response = self.client.post(edit_url, {"name": "Новое название", "status": "open"})
        self.assertRedirects(response, project.get_absolute_url())
        self.assertEqual(self.client.get(complete_url).status_code, 405)
        self.assertEqual(self.client.post(complete_url).json()["project_status"], "closed")
        project.refresh_from_db()
        self.assertEqual(project.name, "Новое название")
        self.assertEqual(project.status, Project.Status.CLOSED)
        self.assertNotContains(
            self.client.get(project.get_absolute_url()), 'id="complete-project-btn"'
        )

    def test_participant_can_leave_after_project_is_closed(self):
        project = self.projects[0]
        project.participants.add(self.owner)
        url = reverse("projects:toggle_participate", args=[project.pk])
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(url).status_code, 403)

        visitor = User.objects.create_user(
            email="visitor@example.com", name="Анна", surname="Иванова"
        )
        self.client.force_login(visitor)
        self.assertContains(self.client.get(project.get_absolute_url()), 'id="participate-btn"')
        response = self.client.post(url)
        self.assertTrue(response.json()["participant"])
        self.assertEqual(response.json()["participants_count"], 2)

        Project.objects.filter(pk=project.pk).update(status=Project.Status.CLOSED)
        self.assertContains(self.client.get(project.get_absolute_url()), "Отказаться от участия")
        self.assertFalse(self.client.post(url).json()["participant"])
        self.assertEqual(self.client.post(url).status_code, 409)
        self.assertEqual(list(project.participants.all()), [self.owner])
        self.assertNotContains(self.client.get(project.get_absolute_url()), 'id="participate-btn"')

    def test_favorites_are_private_and_can_be_removed(self):
        project = self.projects[-1]
        url = reverse("projects:toggle_favorite", args=[project.pk])
        favorites_url = reverse("projects:favorite_projects")
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertEqual(self.client.get(favorites_url).status_code, 302)
        self.assertNotContains(self.client.get(project.get_absolute_url()), "data-favorite-url=")
        self.client.force_login(self.owner)
        self.assertTrue(self.client.post(url).json()["favorited"])
        self.assertEqual(list(self.client.get(favorites_url).context["projects"]), [project])
        self.assertContains(self.client.get(project.get_absolute_url()), 'aria-pressed="true"')
        self.assertContains(
            self.client.get(reverse("projects:project_list")), 'aria-pressed="true"', count=1
        )

        visitor = User.objects.create_user(
            email="visitor@example.com", name="Анна", surname="Иванова"
        )
        self.client.force_login(visitor)
        self.assertEqual(list(self.client.get(favorites_url).context["projects"]), [])
        self.assertContains(self.client.get(project.get_absolute_url()), 'aria-pressed="false"')
        self.client.force_login(self.owner)
        self.assertFalse(self.client.post(url).json()["favorited"])
        self.assertEqual(list(self.client.get(favorites_url).context["projects"]), [])

    def test_project_actions_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        project = self.projects[0]
        url = reverse("projects:toggle_favorite", args=[project.pk])
        self.assertEqual(client.post(url).status_code, 403)
        client.get(project.get_absolute_url())
        token = client.cookies["csrftoken"].value
        self.assertTrue(client.post(url, headers={"X-CSRFToken": token}).json()["favorited"])
