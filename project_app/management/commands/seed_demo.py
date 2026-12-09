from secrets import token_urlsafe

from django.core.management.base import BaseCommand
from django.db import transaction

from project_app.models import Project
from user_app.models import Skill, User

DEMO_PASSWORD_BYTES = 16
DEMO_PROFILES = [
    {
        "email": "anna@teamfinder.example",
        "name": "Анна",
        "surname": "Соколова",
        "about": "Пишу на Python и разрабатываю серверную часть веб-приложений.",
        "skills": ("Python", "Django", "PostgreSQL"),
        "project": "Городские прогулки",
        "description": (
            "Сервис для планирования прогулок. Ищем дизайнера и разработчика для карты маршрутов."
        ),
    },
    {
        "email": "mikhail@teamfinder.example",
        "name": "Михаил",
        "surname": "Орлов",
        "about": "Разрабатываю интерфейсы и люблю проекты с картами.",
        "skills": ("JavaScript", "TypeScript", "React"),
        "project": "Обмен книгами",
        "description": (
            "Каталог книг для обмена с соседями. Нужна помощь с поиском и уведомлениями."
        ),
    },
    {
        "email": "elena@teamfinder.example",
        "name": "Елена",
        "surname": "Ким",
        "about": "Проектирую интерфейсы и проверяю идеи на прототипах.",
        "skills": ("Figma", "UX Research", "JavaScript"),
        "project": "Открытая мастерская",
        "description": (
            "Расписание бесплатных мастер-классов. Собираем сайт с записью на занятия."
        ),
    },
    {
        "email": "ivan@teamfinder.example",
        "name": "Иван",
        "surname": "Волков",
        "about": "Работаю с данными, автоматизирую отчёты и тестирую продукты.",
        "skills": ("Python", "SQL", "pytest"),
        "project": "Календарь волонтёра",
        "description": (
            "Прототип календаря волонтёрских смен. Команда завершила работу над первой версией."
        ),
        "status": Project.Status.CLOSED,
    },
]


class Command(BaseCommand):
    help = "Добавить демонстрационные профили, навыки и проекты для локальной проверки."

    def handle(self, *args, **options):
        created_profiles = []
        with transaction.atomic():
            for profile in DEMO_PROFILES:
                if User.objects.filter(email__iexact=profile["email"]).exists():
                    continue

                password = token_urlsafe(DEMO_PASSWORD_BYTES)
                user = User.objects.create_user(
                    email=profile["email"],
                    name=profile["name"],
                    surname=profile["surname"],
                    about=profile["about"],
                    password=password,
                )
                for name in profile["skills"]:
                    skill, _ = Skill.objects.get_or_create_by_name(name)
                    user.skills.add(skill)
                project = Project.objects.create(
                    name=profile["project"],
                    description=profile["description"],
                    owner=user,
                    status=profile.get("status", Project.Status.OPEN),
                )
                project.participants.add(user)
                created_profiles.append((user, project, password))

            if len(created_profiles) >= 2:
                (_, first_project, _), (teammate, _, _) = created_profiles[:2]
                if first_project.status == Project.Status.OPEN:
                    first_project.participants.add(teammate)
                teammate.favorites.add(first_project)

        if not created_profiles:
            self.stdout.write("Демонстрационные аккаунты уже существуют.")
            return

        self.stdout.write(
            self.style.SUCCESS(f"Создано аккаунтов и проектов: {len(created_profiles)}.")
        )
        for user, _, password in created_profiles:
            self.stdout.write(f"{user.email} — {password}")
