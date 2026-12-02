from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),
    path("contact/quick/", views.contact_popup, name="contact_popup"),
    path("privacy/", views.privacy, name="privacy"),
]
