from django.conf import settings
from django.urls import path
from django.views.generic import RedirectView

from . import views

app_name = "panel"


def build_patterns(login, panel):
    """Login pages live under the `login` prefix, everything else under `panel`.
    With the same prefix for both (the default) this is one panel at one address."""
    patterns = [
        path(f"{login}login/", views.login_view, name="login"),
        path(f"{login}login/2fa/", views.login_2fa, name="login_2fa"),
    ]
    if login != panel:
        # The bare login address just leads to the form; it is not the panel.
        patterns.append(path(login, RedirectView.as_view(pattern_name="panel:login")))
    patterns += [
        path(panel, views.dashboard, name="dashboard"),
        path(f"{panel}security/2fa/", views.two_factor_setup, name="two_factor"),
        path(f"{panel}security/sessions/", views.sessions_view, name="sessions"),
        path(f"{panel}logout/", views.logout_view, name="logout"),
        path(f"{panel}password/", views.password_change, name="password"),
        path(f"{panel}users/", views.users, name="users"),
        path(f"{panel}users/add/", views.user_add, name="user_add"),
        path(f"{panel}users/<int:pk>/password/", views.user_password, name="user_password"),
        path(f"{panel}users/<int:pk>/toggle/", views.user_toggle, name="user_toggle"),
        path(f"{panel}users/<int:pk>/reset-2fa/", views.user_reset_2fa, name="user_reset_2fa"),
        path(f"{panel}stats/", views.stats, name="stats"),
        path(f"{panel}stats/ip/<str:ip>/", views.stats_ip, name="stats_ip"),
        path(f"{panel}<slug:slug>/", views.object_list, name="list"),
        path(f"{panel}<slug:slug>/add/", views.object_edit, name="add"),
        path(f"{panel}<slug:slug>/<str:pk>/", views.object_edit, name="edit"),
        path(f"{panel}<slug:slug>/<str:pk>/delete/", views.object_delete, name="delete"),
        path(f"{panel}<slug:slug>/<str:pk>/toggle/", views.toggle_active, name="toggle"),
    ]
    return patterns


urlpatterns = build_patterns(settings.ADMIN_URL, settings.PANEL_URL)
