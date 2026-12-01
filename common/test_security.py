import time

from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase, override_settings

from common.forms import client_ip
from common.sanitize import clean_html
from panel import totp
from panel.models import TwoFactor


class ClientIpTests(TestCase):
    def test_only_trusted_header(self):
        rf = RequestFactory()
        request = rf.get("/", HTTP_CF_CONNECTING_IP="1.2.3.4", HTTP_X_REAL_IP="5.6.7.8",
                         HTTP_X_FORWARDED_FOR="9.9.9.9", REMOTE_ADDR="10.0.0.1")
        with override_settings(CLIENT_IP_SOURCE="cloudflare"):
            self.assertEqual(client_ip(request), "1.2.3.4")
        with override_settings(CLIENT_IP_SOURCE="x-real-ip"):
            self.assertEqual(client_ip(request), "5.6.7.8")  # a forged CF header is ignored
        with override_settings(CLIENT_IP_SOURCE="remote"):
            self.assertEqual(client_ip(request), "10.0.0.1")
        bad = rf.get("/", HTTP_X_REAL_IP="not-an-ip<script>", REMOTE_ADDR="10.0.0.1")
        with override_settings(CLIENT_IP_SOURCE="x-real-ip"):
            self.assertEqual(client_ip(bad), "")


class SanitizeTests(TestCase):
    def test_removes_scripts_and_handlers(self):
        dirty = ('<p onclick="x()">Hi<script>alert(1)</script></p><a href="javascript:alert(1)">a</a>'
                 '<iframe src="https://evil"></iframe><img src=x onerror=alert(1)><b style="color:red">b</b>'
                 '<a href="https://ok.example" target="_blank">ok</a>')
        clean = clean_html(dirty)
        for bad in ("script", "onclick", "javascript:", "iframe", "onerror", "<img", "style="):
            self.assertNotIn(bad, clean)
        self.assertIn('<a href="https://ok.example" target="_blank" rel="noopener noreferrer">ok</a>', clean)
        self.assertIn("<b>b</b>", clean)


class RemovedSurfacesTests(TestCase):
    def test_no_builtin_admin_or_ckeditor_uploader(self):
        for url in ("/django-admin/", "/django-admin/login/", "/ckeditor/upload/", "/ckeditor/browse/"):
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_security_txt_and_headers(self):
        response = self.client.get("/.well-known/security.txt")
        self.assertContains(response, "Contact: mailto:")
        page = self.client.get("/")
        self.assertEqual(page["X-Frame-Options"], "DENY")
        self.assertEqual(page["Cross-Origin-Resource-Policy"], "same-site")
        self.assertIn("frame-ancestors 'none'", page["Content-Security-Policy"])


class StaffSetup(TestCase):
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user("owner", password="Strong-pass-123", is_staff=True,
                                                         is_superuser=True)


class TwoFactorTests(StaffSetup):
    def test_totp_rfc_vector_and_reuse(self):
        import base64

        secret = base64.b32encode(b"12345678901234567890").decode().rstrip("=")
        self.assertEqual(totp.verify(secret, "287082", now=59), 1)
        self.assertIsNone(totp.verify(secret, "287082", last_step=1, now=59))  # used once already
        self.assertIsNone(totp.verify(secret, "000000", now=59))

    def test_login_needs_code_when_enabled(self):
        secret = totp.new_secret()
        TwoFactor.objects.create(user=self.user, secret=secret)
        response = self.client.post("/admin/login/", {"username": "owner", "password": "Strong-pass-123"})
        self.assertRedirects(response, "/admin/login/2fa/")
        self.assertEqual(self.client.get("/admin/").status_code, 302)  # not logged in yet
        self.client.post("/admin/login/2fa/", {"code": "123456"})
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        code = totp._code(secret, int(time.time() // 30))
        response = self.client.post("/admin/login/2fa/", {"code": code})
        self.assertRedirects(response, "/admin/")
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_setup_flow(self):
        self.client.login(username="owner", password="Strong-pass-123")
        self.assertContains(self.client.get("/admin/security/2fa/"), "<svg")
        secret = self.client.session["2fa_setup_secret"]
        code = totp._code(secret, int(time.time() // 30))
        self.client.post("/admin/security/2fa/", {"code": code})
        self.assertTrue(TwoFactor.objects.filter(user=self.user).exists())

    def test_wrong_codes_are_throttled(self):
        TwoFactor.objects.create(user=self.user, secret=totp.new_secret())
        self.client.post("/admin/login/", {"username": "owner", "password": "Strong-pass-123"})
        codes = [self.client.post("/admin/login/2fa/", {"code": "000000"}).status_code for _ in range(10)]
        self.assertEqual(codes[-1], 429)


class SessionTests(StaffSetup):
    def test_sign_out_other_devices(self):
        other = self.client_class()
        other.login(username="owner", password="Strong-pass-123")
        other.get("/admin/")
        self.client.login(username="owner", password="Strong-pass-123")
        self.client.get("/admin/")
        self.assertContains(self.client.get("/admin/security/sessions/"), "Shu qurilma")
        self.client.post("/admin/security/sessions/", {"key": "all"})
        self.assertEqual(other.get("/admin/").status_code, 302)  # the other device was signed out
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_blocking_user_ends_sessions(self):
        editor = get_user_model().objects.create_user("editor", password="Strong-pass-456", is_staff=True)
        other = self.client_class()
        other.login(username="editor", password="Strong-pass-456")
        self.client.login(username="owner", password="Strong-pass-123")
        self.client.post(f"/admin/users/{editor.pk}/toggle/")
        self.assertEqual(other.get("/admin/").status_code, 302)

    def test_session_settings(self):
        from django.conf import settings

        self.assertTrue(settings.SESSION_SAVE_EVERY_REQUEST)
        self.assertLessEqual(settings.SESSION_COOKIE_AGE, 4 * 3600)
        self.assertTrue(settings.CSRF_COOKIE_HTTPONLY)


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class UploadTests(StaffSetup):
    def test_rejects_html_disguised_as_video_and_image(self):
        self.client.login(username="owner", password="Strong-pass-123")
        base = {"title_en": "a", "title_uz": "a", "title_ru": "a", "description_en": "d", "description_uz": "d",
                "description_ru": "d", "order": "0", "is_active": "on"}
        fake_video = SimpleUploadedFile("x.mp4", b"<html><script>alert(1)</script></html>", "video/mp4")
        response = self.client.post("/admin/hero/add/", {**base, "video": fake_video})
        self.assertContains(response, "Bu fayl video emas")
        fake_image = SimpleUploadedFile("x.html", b"<script>alert(1)</script>", "text/html")
        response = self.client.post("/admin/hero/add/", {**base, "image": fake_image})
        self.assertEqual(response.status_code, 200)
        from core.models import HeroSlide

        self.assertFalse(HeroSlide.objects.filter(title_en="a").exists())

    def test_rich_text_cleaned_on_save(self):
        from services.models import Service

        self.client.login(username="owner", password="Strong-pass-123")
        service = Service.objects.get(slug="eld-service")
        from panel.tests import PanelTests

        data = PanelTests._service_post(self, service, full_info_en='<p>ok</p><script>alert(1)</script>')
        self.client.post(f"/admin/services/{service.pk}/", data)
        service.refresh_from_db()
        self.assertEqual(service.full_info_en, "<p>ok</p>")


class AnalyticsInputTests(TestCase):
    def test_hostile_input_neutralized(self):
        import json

        from analytics.models import PageView

        response = self.client.post(
            "/a/collect/", json.dumps({"p": "//evil.com/x", "r": "javascript:alert(1)"}),
            content_type="application/json", HTTP_USER_AGENT="Mozilla/5.0 Chrome/130",
        )
        view = PageView.objects.get(pk=response.json()["id"])
        self.assertEqual((view.path, view.referrer), ("/", ""))
