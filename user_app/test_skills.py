from django.test import Client, TestCase
from django.urls import reverse

from .models import Skill, User


class SkillTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create(
            name="Анна",
            surname="Иванова",
            email="anna@example.com",
            avatar="avatars/anna.png",
        )
        cls.other = User.objects.create(
            name="Иван",
            surname="Петров",
            email="ivan@example.com",
            avatar="avatars/ivan.png",
        )
        cls.skill = Skill.objects.create(name="C++ & Qt")
        cls.owner.skills.add(cls.skill)
        cls.add_url = reverse("users:add_skill", args=[cls.owner.pk])
        cls.remove_url = reverse("users:remove_skill", args=[cls.owner.pk, cls.skill.pk])

    def test_public_profile_shows_tags_and_only_owner_can_manage_them(self):
        profile = self.owner.get_absolute_url()
        response = self.client.get(profile)
        self.assertContains(response, "C++ &amp; Qt")
        self.assertNotContains(response, "+ Добавить навык")
        self.assertEqual(self.client.post(self.add_url, {"name": "Rust"}).status_code, 401)
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(profile), 'class="remove-skill-btn"')
        self.assertEqual(self.client.post(self.add_url, {"name": "Rust"}).status_code, 403)
        self.assertEqual(self.client.post(self.remove_url).status_code, 403)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(profile), "+ Добавить навык")
        self.assertContains(self.client.get(profile), 'class="remove-skill-btn"')

    def test_add_existing_and_create_once(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            self.add_url, {"skill_id": self.skill.pk}, content_type="application/json"
        )
        self.assertEqual(
            response.json(),
            {
                "id": self.skill.pk,
                "skill_id": self.skill.pk,
                "name": self.skill.name,
                "created": False,
                "added": False,
            },
        )
        response = self.client.post(
            self.add_url, {"name": " Python "}, content_type="application/json"
        )
        self.assertTrue(response.json()["created"])
        self.assertTrue(response.json()["added"])
        self.client.force_login(self.other)
        url = reverse("users:add_skill", args=[self.other.pk])
        response = self.client.post(url, {"name": "PYTHON"})
        self.assertFalse(response.json()["created"])
        self.assertTrue(response.json()["added"])
        self.assertEqual(response.json()["name"], "Python")
        self.assertEqual(Skill.objects.count(), 2)

    def test_invalid_requests_do_not_create_skills(self):
        self.client.force_login(self.owner)
        for data in (
            {},
            {"name": "a" * 125},
            {"name": ["Rust"]},
            {"name": "a\x00b"},
            {"name": "Rust", "skill_id": self.skill.pk},
            {"skill_id": "abc"},
        ):
            with self.subTest(data=data):
                self.assertEqual(
                    self.client.post(
                        self.add_url, data, content_type="application/json"
                    ).status_code,
                    400,
                )
        self.assertEqual(
            self.client.post(self.add_url, "{", content_type="application/json").status_code, 400
        )
        self.assertEqual(self.client.post(self.add_url, {"skill_id": 99999}).status_code, 404)
        self.assertEqual(Skill.objects.count(), 1)

    def test_remove_keeps_skill_and_other_users(self):
        self.other.skills.add(self.skill)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        self.assertEqual(client.get(self.remove_url).status_code, 405)
        self.assertEqual(client.post(self.remove_url).status_code, 403)
        client.get(self.owner.get_absolute_url())
        token = client.cookies["csrftoken"].value
        self.assertTrue(
            client.post(self.remove_url, headers={"X-CSRFToken": token}).json()["removed"]
        )
        self.assertEqual(
            client.post(self.remove_url, headers={"X-CSRFToken": token}).status_code, 404
        )
        self.assertFalse(self.owner.skills.exists())
        self.assertTrue(self.other.skills.filter(pk=self.skill.pk).exists())
        self.assertTrue(Skill.objects.filter(pk=self.skill.pk).exists())

    def test_autocomplete_returns_at_most_ten_sorted_prefix_matches(self):
        Skill.objects.bulk_create([Skill(name=f"Py{number:02}") for number in reversed(range(12))])
        Skill.objects.create(name="Hello Python")
        url = reverse("users:search_skills")
        matches = self.client.get(url, {"q": "pY"}).json()
        self.assertEqual(
            [skill["name"] for skill in matches], [f"Py{number:02}" for number in range(10)]
        )

    def test_exact_filter_is_preserved_in_pagination(self):
        others = User.objects.bulk_create(
            [
                User(email=f"member{n}@example.com", name="Участник", surname=str(n))
                for n in range(12)
            ]
        )
        self.skill.users.add(*others)
        similar = Skill.objects.create(name="C++ & Qt 6")
        self.other.skills.add(similar)
        url = reverse("users:participants")
        response = self.client.get(url, {"skill": self.skill.name})
        self.assertNotIn(self.other, response.context["page_obj"])
        self.assertEqual(response.context["page_obj"].paginator.count, 13)
        self.assertContains(response, 'href="?skill=C%2B%2B+%26+Qt&amp;page=2"')
        self.assertContains(response, 'aria-current="true"')
        self.assertContains(response, f'href="{url}" class="filter-reset"')
        page = self.client.get(url, {"skill": self.skill.name, "page": 2}).context["page_obj"]
        self.assertEqual(list(page), [self.owner])
        self.assertContains(
            self.client.get(url, {"skill": self.skill.name.lower()}),
            "Нет участников с таким навыком",
        )

    def test_edit_profile_saves_skills_only_with_valid_profile(self):
        self.client.force_login(self.owner)
        url = reverse("users:edit_profile")
        self.assertContains(self.client.get(url), 'name="skill_names" value="C++ &amp; Qt"')
        data = {
            "name": "",
            "surname": self.owner.surname,
            "email": self.owner.email,
            "update_skills": "true",
            "skill_names": ["Rust", "rust"],
        }
        response = self.client.post(url, data)
        self.assertContains(response, 'name="skill_names" value="Rust"')
        self.assertEqual(list(self.owner.skills.all()), [self.skill])
        self.assertFalse(Skill.objects.filter(name="Rust").exists())

        data["name"] = self.owner.name
        self.assertRedirects(self.client.post(url, data), self.owner.get_absolute_url())
        self.assertEqual(list(self.owner.skills.values_list("name", flat=True)), ["Rust"])
        self.assertTrue(Skill.objects.filter(pk=self.skill.pk).exists())
        data["update_skills"] = "false"
        data["skill_names"] = []
        self.assertRedirects(self.client.post(url, data), self.owner.get_absolute_url())
        self.assertTrue(self.owner.skills.filter(name="Rust").exists())
        data["update_skills"] = "true"
        self.assertRedirects(self.client.post(url, data), self.owner.get_absolute_url())
        self.assertFalse(self.owner.skills.exists())
