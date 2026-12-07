from secrets import token_urlsafe

from django.core.management.base import BaseCommand
from django.db import transaction

from project_app.models import Project
from user_app.models import User
from user_app.skills import find_or_create_skill

PROFILES = [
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
        created = []
        with transaction.atomic():
            for profile in PROFILES:
                if User.objects.filter(email__iexact=profile["email"]).exists():
                    continue

                password = token_urlsafe(16)
                user = User.objects.create_user(
                    email=profile["email"],
                    name=profile["name"],
                    surname=profile["surname"],
                    about=profile["about"],
                    password=password,
                )
                user.skills.add(*(find_or_create_skill(name)[0] for name in profile["skills"]))
                project = Project.objects.create(
                    name=profile["project"],
                    description=profile["description"],
                    owner=user,
                    status=profile.get("status", Project.Status.OPEN),
                )
                project.participants.add(user)
                created.append((user, project, password))

            if len(created) > 1:
                user = created[1][0]
                project = created[0][1]
                if project.status == Project.Status.OPEN:
                    project.participants.add(user)
                user.favorites.add(project)

        if not created:
            self.stdout.write("Демонстрационные аккаунты уже существуют.")
            return

        self.stdout.write(self.style.SUCCESS(f"Создано аккаунтов и проектов: {len(created)}."))
        for user, _, password in created:
            self.stdout.write(f"{user.email} — {password}")
