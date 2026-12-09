from django.urls import path

from . import views

app_name = "users"

urlpatterns = [
    path("register/", views.register_user, name="register"),
    path("login/", views.log_in_user, name="login"),
    path("logout/", views.log_out_user, name="logout"),
    path("edit-profile/", views.edit_profile, name="edit_profile"),
    path("change-password/", views.change_password, name="change_password"),
    path("list/", views.show_participants, name="participants"),
    path("skills/", views.search_skills, name="search_skills"),
    path("<int:pk>/skills/add/", views.add_skill, name="add_skill"),
    path("<int:pk>/skills/<int:skill_id>/remove/", views.remove_skill, name="remove_skill"),
    path("<int:pk>/", views.show_user_details, name="user_details"),
]
