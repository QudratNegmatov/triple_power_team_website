import json
import time
import urllib.error
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import signing
from django.core.cache import cache
from django.core import mail
from django.test import TestCase, override_settings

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


TELEGRAM = {"TELEGRAM_BOT_TOKEN": "123:secret-token", "TELEGRAM_CHAT_ID": "42", "NOTIFY_ASYNC": False}
EMAIL = {
    "EMAIL_HOST": "smtp.example.test",
    "NOTIFY_EMAIL_TO": ["team@example.com"],
    "DEFAULT_FROM_EMAIL": "site@example.com",
    "NOTIFY_ASYNC": False,
}


class LeadNotificationTests(TestCase):
    def setUp(self):
        cache.clear()

    def _create(self, **extra):
        data = {"name": "Ali Valiyev", "phone": "+998901234567", "source": "popup", "page": "/services/"}
        data.update(extra)
        with self.captureOnCommitCallbacks(execute=True):
            return ContactMessage.objects.create(**data)

    @override_settings(**TELEGRAM)
    def test_telegram_message_sent_for_new_lead(self):
        with mock.patch("core.notifications.urllib.request.urlopen") as urlopen:
            self._create()
        self.assertEqual(urlopen.call_count, 1)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.telegram.org/bot123:secret-token/sendMessage")
        body = json.loads(request.data)
        self.assertEqual(body["chat_id"], "42")
        self.assertIn("Ali Valiyev", body["text"])
        self.assertIn("+998901234567", body["text"])
        self.assertIn("/services/", body["text"])

    @override_settings(**EMAIL)
    def test_email_sent_and_subject_has_no_line_breaks(self):
        self._create(name="Eve\r\nBcc: evil@example.com", email="eve@example.com", message="Salom\x00!")
        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        self.assertEqual(sent.to, ["team@example.com"])
        self.assertNotIn("\n", sent.subject)
        self.assertNotIn("\r", sent.subject)
        self.assertNotIn("\x00", sent.body)
        self.assertIn("eve@example.com", sent.body)

    @override_settings(NOTIFY_ASYNC=False)
    def test_nothing_sent_when_not_configured(self):
        with mock.patch("core.notifications.urllib.request.urlopen") as urlopen:
            self._create()
        urlopen.assert_not_called()
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(**TELEGRAM)
    def test_editing_an_existing_lead_does_not_notify_again(self):
        with mock.patch("core.notifications.urllib.request.urlopen") as urlopen:
            lead = self._create()
            with self.captureOnCommitCallbacks(execute=True):
                lead.message = "edited"
                lead.save()
        self.assertEqual(urlopen.call_count, 1)

    @override_settings(**TELEGRAM)
    def test_telegram_failure_never_breaks_the_form(self):
        error = urllib.error.URLError("down")
        with self.assertLogs("core.notifications", level="WARNING") as logs:
            with mock.patch("core.notifications.urllib.request.urlopen", side_effect=error):
                with self.captureOnCommitCallbacks(execute=True):
                    response = self.client.post("/contact/quick/", popup_data())
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertNotIn("secret-token", "".join(logs.output))

    @override_settings(**TELEGRAM)
    def test_popup_submission_notifies_but_spam_does_not(self):
        with mock.patch("core.notifications.urllib.request.urlopen") as urlopen:
            with self.captureOnCommitCallbacks(execute=True):
                self.client.post("/contact/quick/", popup_data())
            self.assertEqual(urlopen.call_count, 1)
            with self.captureOnCommitCallbacks(execute=True):
                self.client.post("/contact/quick/", popup_data(website="http://spam.example"))
            self.assertEqual(urlopen.call_count, 1)
