from django.urls import path

from . import skill_views, views

app_name = "users"

urlpatterns = [
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("edit-profile/", views.edit_profile, name="edit_profile"),
    path("change-password/", views.change_password, name="change_password"),
    path("list/", views.participants, name="participants"),
    path("skills/", skill_views.search_skills, name="search_skills"),
    path("<int:pk>/skills/add/", skill_views.add_skill, name="add_skill"),
    path("<int:pk>/skills/<int:skill_id>/remove/", skill_views.remove_skill, name="remove_skill"),
    path("<int:pk>/", views.user_details, name="user_details"),
]
