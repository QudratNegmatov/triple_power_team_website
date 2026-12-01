import datetime
import gzip
import json
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from analytics import geo
from analytics.models import PageView
from analytics.stats import overview
from analytics.ua import parse_ua, traffic_source

IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
WINDOWS = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"


class CollectTests(TestCase):
    def setUp(self):
        cache.clear()

    def collect(self, data, ua=IPHONE, **headers):
        return self.client.post("/a/collect/", json.dumps(data), content_type="application/json",
                                HTTP_USER_AGENT=ua, **headers)

    @override_settings(CLIENT_IP_SOURCE="cloudflare")
    def test_records_view_with_source_device_country(self):
        response = self.collect(
            {"p": "/uz/services/", "r": "https://www.google.com/", "tz": "America/Chicago", "l": "uz", "s": "390x844"},
            HTTP_CF_IPCOUNTRY="US", HTTP_CF_CONNECTING_IP="73.1.2.3",
        )
        self.assertEqual(response.status_code, 200)
        view = PageView.objects.get(pk=response.json()["id"])
        self.assertEqual((view.source, view.device, view.os, view.browser), ("Google", "mobile", "iOS", "Safari"))
        self.assertEqual((view.country, view.ip, view.timezone, view.language), ("US", "73.1.2.3", "America/Chicago", "uz"))
        self.assertIn("tpt_vid", response.cookies)
        self.assertTrue(response.cookies["tpt_vid"]["httponly"])

    def test_same_visitor_and_session_across_pages(self):
        first = PageView.objects.get(pk=self.collect({"p": "/"}).json()["id"])
        second = PageView.objects.get(pk=self.collect({"p": "/about/", "r": "http://testserver/"}).json()["id"])
        self.assertEqual((first.visitor_id, first.session_id), (second.visitor_id, second.session_id))
        self.assertEqual(second.source, "")  # came from our own page

    def test_bots_and_staff_are_not_counted(self):
        self.assertEqual(self.collect({"p": "/"}, ua="Googlebot/2.1").status_code, 204)
        get_user_model().objects.create_user("o", password="p-12345678", is_staff=True)
        self.client.login(username="o", password="p-12345678")
        self.assertEqual(self.collect({"p": "/"}, ua=WINDOWS).status_code, 204)
        self.assertEqual(PageView.objects.count(), 0)

    def test_foreign_origin_rejected(self):
        self.assertEqual(self.collect({"p": "/"}, HTTP_ORIGIN="https://evil.example").status_code, 204)
        self.assertEqual(PageView.objects.count(), 0)

    def test_ping_updates_only_own_view(self):
        view_id = self.collect({"p": "/"}).json()["id"]
        self.client.post("/a/ping/", json.dumps({"id": view_id, "d": 42}), content_type="application/json")
        self.assertEqual(PageView.objects.get(pk=view_id).duration, 42)
        self.client.post("/a/ping/", json.dumps({"id": view_id, "d": 10}), content_type="application/json")
        self.assertEqual(PageView.objects.get(pk=view_id).duration, 42)  # never goes down
        other = self.client_class()
        other.post("/a/ping/", json.dumps({"id": view_id, "d": 999}), content_type="application/json")
        self.assertEqual(PageView.objects.get(pk=view_id).duration, 42)

    def test_tracker_script_on_public_pages(self):
        self.assertContains(self.client.get("/"), "js/analytics")


class HelperTests(TestCase):
    def test_sources(self):
        own = {"tpt-service.com"}
        self.assertEqual(traffic_source("", "/", own), "To'g'ridan-to'g'ri")
        self.assertEqual(traffic_source("https://t.me/x", "/", own), "Telegram")
        self.assertEqual(traffic_source("https://tpt-service.com/about/", "/", own), "")
        self.assertEqual(traffic_source("", "/?utm_source=newsletter", own), "Newsletter")
        self.assertEqual(traffic_source("https://www.truckersforum.net/t/1", "/", own), "truckersforum.net")

    def test_ua(self):
        self.assertEqual(parse_ua(WINDOWS), ("desktop", "Chrome", "Windows"))

    def test_geo_lookup_from_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "dbip-country-lite.csv.gz"
            with gzip.open(path, "wt") as fh:
                fh.write("1.0.0.0,1.0.0.255,AU\n73.0.0.0,73.255.255.255,US\n2001:db8::,2001:db8:ffff:ffff:ffff:ffff:ffff:ffff,UZ\n")
            with override_settings(GEOIP_DIR=tmp):
                geo._db = None
                db = geo.database()
                self.assertEqual(geo.lookup("73.10.20.30", db), "US")
                self.assertEqual(geo.lookup("2001:db8::5", db), "UZ")
                self.assertEqual(geo.lookup("9.9.9.9", db), geo.UNKNOWN)
                PageView.objects.create(visitor_id="v", session_id="s", ip="1.0.0.7", path="/")
                geo.fill_countries(PageView.objects.all())
                self.assertEqual(PageView.objects.get().country, "AU")
            geo._db = None


class OverviewTests(TestCase):
    def test_numbers_and_insights(self):
        now = timezone.now()
        for i, (visitor, session, dur) in enumerate([("a", "s1", 30), ("a", "s1", 90), ("b", "s2", 10)]):
            PageView.objects.create(visitor_id=visitor, session_id=session, ip="73.1.1.1", country="US", path="/",
                                    device="mobile", source="Google" if i != 1 else "",
                                    started_at=now - datetime.timedelta(hours=i), duration=dur)
        data = overview(7)
        s = data["summary"]
        self.assertEqual((s["views"], s["visitors"], s["sessions"]), (3, 2, 2))
        self.assertEqual(s["avg_time"], 65)  # (120 + 10) / 2 visits
        self.assertEqual(round(s["bounce"]), 50)
        self.assertTrue(any("AQSH" in note for note in data["insights"]))


class StatsPageTests(TestCase):
    def setUp(self):
        get_user_model().objects.create_user("o", password="p-12345678", is_staff=True)
        self.client.login(username="o", password="p-12345678")

    def test_pages_render(self):
        PageView.objects.create(visitor_id="a", session_id="s", ip="73.1.1.1", country="US", path="/", duration=5)
        for days in (1, 7, 30, 90):
            self.assertEqual(self.client.get(f"/admin/stats/?days={days}").status_code, 200)
        self.assertContains(self.client.get("/admin/stats/ip/73.1.1.1/"), "73.1.1.1")
        self.assertEqual(self.client.get("/admin/stats/ip/8.8.8.8/").status_code, 404)

    def test_old_data_removed(self):
        PageView.objects.create(visitor_id="a", session_id="s", path="/",
                                started_at=timezone.now() - datetime.timedelta(days=400))
        self.client.get("/admin/stats/")
        self.assertEqual(PageView.objects.count(), 0)
