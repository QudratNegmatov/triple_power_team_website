from django.urls import path

from . import views

app_name = "panel"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("login/", views.login_view, name="login"),
    path("login/2fa/", views.login_2fa, name="login_2fa"),
    path("security/2fa/", views.two_factor_setup, name="two_factor"),
    path("security/sessions/", views.sessions_view, name="sessions"),
    path("logout/", views.logout_view, name="logout"),
    path("password/", views.password_change, name="password"),
    path("users/", views.users, name="users"),
    path("users/add/", views.user_add, name="user_add"),
    path("users/<int:pk>/password/", views.user_password, name="user_password"),
    path("users/<int:pk>/toggle/", views.user_toggle, name="user_toggle"),
    path("users/<int:pk>/reset-2fa/", views.user_reset_2fa, name="user_reset_2fa"),
    path("stats/", views.stats, name="stats"),
    path("stats/ip/<str:ip>/", views.stats_ip, name="stats_ip"),
    path("<slug:slug>/", views.object_list, name="list"),
    path("<slug:slug>/add/", views.object_edit, name="add"),
    path("<slug:slug>/<str:pk>/", views.object_edit, name="edit"),
    path("<slug:slug>/<str:pk>/delete/", views.object_delete, name="delete"),
    path("<slug:slug>/<str:pk>/toggle/", views.toggle_active, name="toggle"),
]
