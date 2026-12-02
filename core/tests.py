import time

from django.contrib.auth import get_user_model
from django.core import signing
from django.core.cache import cache
from django.test import TestCase

from core.models import ContactMessage, ContactPopup


def popup_data(**extra):
    data = {
        "name": "John Smith",
        "phone": "+1 (312) 555-0199",
        "email": "",
        "consent": "on",
        "page": "/services/",
        "website": "",
        "ts": signing.dumps(int(time.time()) - 10, salt="form-ts"),
    }
    data.update(extra)
    return data


class PopupTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_popup_on_public_pages_only(self):
        self.assertContains(self.client.get("/"), 'id="lead-popup"')
        self.assertContains(self.client.get("/uz/services/"), 'id="lead-popup"')
        self.assertNotContains(self.client.get("/contact/"), 'id="lead-popup"')
        self.assertNotContains(self.client.get("/privacy/"), 'id="lead-popup"')
        get_user_model().objects.create_user("o", password="Strong-pass-1", is_staff=True)
        self.client.login(username="o", password="Strong-pass-1")
        self.assertNotContains(self.client.get("/"), 'id="lead-popup"')

    def test_turned_off_in_panel(self):
        ContactPopup.objects.update(is_active=False)
        self.assertNotContains(self.client.get("/"), 'id="lead-popup"')

    def test_texts_follow_language_and_link_privacy(self):
        page = self.client.get("/uz/").content.decode()
        self.assertIn("bog&#x27;laning", page)
        self.assertIn('href="/uz/privacy/"', page)

    def test_submit_saves_lead(self):
        response = self.client.post("/contact/quick/", popup_data())
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        lead = ContactMessage.objects.get()
        self.assertEqual((lead.name, lead.phone, lead.source, lead.page), ("John Smith", "+1 (312) 555-0199", "popup", "/services/"))

    def test_validation(self):
        response = self.client.post("/contact/quick/", popup_data(phone="abc", consent="", email="bad"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.json()["errors"]), {"phone", "consent", "email"})
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_spam_and_rate_limit(self):
        self.client.post("/contact/quick/", popup_data(website="http://spam"))
        self.client.post("/contact/quick/", popup_data(page="//evil.com"))
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertEqual(ContactMessage.objects.get().page, "")
        for _ in range(6):
            self.client.post("/contact/quick/", popup_data())
        self.assertEqual(ContactMessage.objects.count(), 5)

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get("/contact/quick/").status_code, 405)


class PrivacyPageTests(TestCase):
    def test_page_in_three_languages(self):
        self.assertContains(self.client.get("/privacy/"), "What we collect")
        self.assertContains(self.client.get("/uz/privacy/"), "Qanday ma&#x27;lumot to&#x27;playmiz")
        self.assertContains(self.client.get("/ru/privacy/"), "Какие данные мы собираем")
        self.assertIn("/uz/privacy/", self.client.get("/sitemap.xml").content.decode())
