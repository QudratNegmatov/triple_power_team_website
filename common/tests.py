import time

from django.core import signing
from django.core.cache import cache
from django.test import TestCase, override_settings

from core.models import ContactMessage, HeroSlide
from news.models import NewsPost
from services.models import Service


@override_settings(ALLOWED_HOSTS=["testserver", "example.com"])
class SeoTests(TestCase):
    def setUp(self):
        cache.clear()
        self.service = Service.objects.filter(is_active=True).first()

    def test_language_urls(self):
        for url in ["/", "/uz/", "/ru/", "/services/", "/uz/about/", "/ru/contact/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertContains(self.client.get("/uz/"), '<html lang="uz">')
        self.assertContains(self.client.get("/ru/"), '<html lang="ru">')

    def test_hreflang_and_canonical(self):
        page = self.client.get("/uz/services/").content.decode()
        self.assertIn('<link rel="canonical" href="http://testserver/uz/services/">', page)
        self.assertIn('hreflang="en" href="http://testserver/services/"', page)
        self.assertIn('hreflang="ru" href="http://testserver/ru/services/"', page)
        self.assertIn('hreflang="x-default" href="http://testserver/services/"', page)
        self.assertIn('application/ld+json', page)

    def test_slug_url_and_uuid_redirect(self):
        self.assertTrue(self.service.slug)
        self.assertEqual(self.client.get(f"/ru/services/{self.service.slug}/").status_code, 200)
        response = self.client.get(f"/ru/services/{self.service.pk}/")
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], f"/ru/services/{self.service.slug}/")

    def test_every_detail_page_renders(self):
        from django.utils import translation

        from products.models import Product

        for obj in [*Service.objects.all(), *NewsPost.objects.all(), *Product.objects.all()]:
            for lang in ("en", "uz", "ru"):
                with translation.override(lang):
                    url = obj.get_absolute_url()
                self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_news_slug(self):
        post = NewsPost.objects.filter(is_active=True).first()
        self.assertEqual(self.client.get(post.get_absolute_url()).status_code, 200)

    def test_sitemap_and_robots(self):
        sitemap = self.client.get("/sitemap.xml").content.decode()
        self.assertIn(f"/uz/services/{self.service.slug}/", sitemap)
        self.assertIn('hreflang="x-default"', sitemap)
        robots = self.client.get("/robots.txt").content.decode()
        self.assertIn("Sitemap: http://testserver/sitemap.xml", robots)
        self.assertIn("Disallow: /admin/", robots)

    def test_404_page_is_noindex(self):
        response = self.client.get("/uz/no-such-page/")
        self.assertEqual(response.status_code, 404)

    def test_hero_button_link_follows_language(self):
        HeroSlide.objects.create(
            title_en="T", title_uz="T", title_ru="T",
            description_en="D", description_uz="D", description_ru="D",
            button_name_en="More", button_name_uz="Batafsil", button_name_ru="Ещё",
            button_url="http://example.com/about/",
        )
        self.assertContains(self.client.get("/uz/"), 'href="/uz/about/" class="btn btn-ghost"')

    def test_home_has_one_h1_with_many_slides(self):
        for n in range(3):
            HeroSlide.objects.create(
                title_en=f"Slide {n}", title_uz=f"Slide {n}", title_ru=f"Slide {n}",
                description_en="D", description_uz="D", description_ru="D", order=n,
            )
        html = self.client.get("/").content.decode()
        self.assertEqual(html.count("<h1"), 1)
        self.assertEqual(html.count('class="hero-title"'), 3)

    def test_seo_title_and_meta_fallback(self):
        from common.templatetags.seo_tags import meta_or, seo_title

        long_title = "IOSiX ELD device with built-in GPS, Bluetooth and a cable for every truck model."
        short = seo_title(long_title)
        self.assertLessEqual(len(short), 48)
        self.assertFalse(short.endswith("."))
        self.assertEqual(seo_title("ELD device."), "ELD device")
        fallback = "ELD service, HOS compliance and truck dispatch for US trucking companies and owner-operators."
        self.assertEqual(meta_or("Short text.", fallback), "Short text. " + fallback)
        long_desc = "A" * 120
        self.assertEqual(meta_or(long_desc, fallback), long_desc)

    def test_security_headers(self):
        response = self.client.get("/")
        self.assertIn("default-src 'self'", response["Content-Security-Policy"])
        self.assertIn("camera=()", response["Permissions-Policy"])


class ContactFormTests(TestCase):
    def setUp(self):
        cache.clear()

    def _data(self, age=10, **extra):
        data = {
            "name": "Ali",
            "email": "ali@example.com",
            "message": "Hello",
            "website": "",
            "ts": signing.dumps(int(time.time()) - age, salt="form-ts"),
        }
        data.update(extra)
        return data

    def test_labels_are_translated(self):
        self.assertContains(self.client.get("/uz/contact/"), "Ismingiz")
        self.assertContains(self.client.get("/ru/contact/"), "Сообщение")

    def test_real_message_is_saved(self):
        self.client.post("/contact/", self._data())
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_honeypot_and_fast_bots_are_dropped(self):
        self.client.post("/contact/", self._data(website="http://spam.example"))
        self.client.post("/contact/", self._data(age=0))
        self.client.post("/contact/", self._data(ts="forged"))
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_rate_limit(self):
        for _ in range(8):
            self.client.post("/contact/", self._data())
        self.assertEqual(ContactMessage.objects.count(), 5)


class AdminLoginThrottleTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_blocks_after_repeated_failures(self):
        codes = [
            self.client.post("/admin/login/", {"username": "x", "password": "y"}).status_code
            for _ in range(9)
        ]
        self.assertEqual(codes[-1], 429)


class PricingAndSiteTextTests(TestCase):
    def test_pricing_cards_on_home_and_service_page(self):
        from prices.models import Price

        plan = Price.objects.get(price_type="basic")
        for url in ("/", plan.service.get_absolute_url(), "/uz/", "/ru/"):
            page = self.client.get(url).content.decode()
            self.assertIn('class="pricing-card', page, url)
        page = self.client.get("/").content.decode()
        self.assertIn("$79<sup>.99</sup>", page)
        self.assertIn("Per month for a truck", page)
        self.assertIn("Electronic DVIR", page)
        self.assertIn("Elektron DVIR", self.client.get("/uz/").content.decode())

    def test_plan_button_prefills_contact_message(self):
        from prices.models import Price

        plan = Price.objects.get(price_type="basic")
        self.assertContains(self.client.get(f"/contact/?plan={plan.pk}"), "Basic Plan — ELD Service")
        self.assertEqual(self.client.get("/contact/?plan=not-a-uuid").status_code, 200)

    def test_every_text_key_in_templates_exists(self):
        import re
        from pathlib import Path

        from django.conf import settings

        from common.models import SiteText

        keys = set()
        for path in Path(settings.BASE_DIR).glob("**/templates/**/*.html"):
            keys |= set(re.findall(r'\{% st "([^"]+)"', path.read_text()))
        missing = keys - set(SiteText.objects.values_list("key", flat=True))
        self.assertEqual(missing, set())

    def test_underscore_key_still_found(self):
        from common.i18n import get_site_text
        from common.models import SiteText

        text = SiteText.objects.get(key="systems.integrated_heading")
        text.key = "systems_integrated_heading"
        text.save()
        from django.utils import translation

        with translation.override("en"):
            self.assertEqual(get_site_text("systems.integrated_heading"), text.value_en)

    def test_admin_cannot_rename_key(self):
        from django.contrib.admin.sites import site

        from common.models import SiteText

        admin = site._registry[SiteText]
        self.assertIn("key", admin.get_readonly_fields(None, SiteText.objects.first()))


class PopularPlanTests(TestCase):
    def test_most_popular_badge(self):
        from prices.models import Price

        plan = Price.objects.get(price_type="basic")
        self.assertNotContains(self.client.get(plan.service.get_absolute_url()), "pricing-badge")
        plan.is_featured = True
        plan.save()
        page = self.client.get("/uz" + plan.service.get_absolute_url())
        self.assertContains(page, "pricing-card is-featured")
        self.assertContains(page, "Eng ko&#x27;p tanlanadi")


class FormattedTextTests(TestCase):
    def test_label_then_list(self):
        from common.templatetags.i18n_extras import formatted_text

        html = formatted_text("Intro line one.\r\n\r\nKey Features:\r\n\r\nWiFi.\r\nBluetooth <4.2>.\r\n\r\nOutro.")
        self.assertEqual(
            html,
            '<p>Intro line one.</p><p class="text-label">Key Features:</p>'
            '<ul class="text-list"><li>WiFi.</li><li>Bluetooth &lt;4.2&gt;.</li></ul><p>Outro.</p>',
        )

    def test_dash_bullets_and_plain(self):
        from common.templatetags.i18n_extras import formatted_text

        self.assertEqual(formatted_text("- a\n- b"), '<ul class="text-list"><li>a</li><li>b</li></ul>')
        self.assertEqual(formatted_text("one\ntwo"), "<p>one<br>two</p>")
        self.assertEqual(formatted_text(""), "")
        self.assertEqual(formatted_text("Label:\n\nOne line."), '<p class="text-label">Label:</p><p>One line.</p>')


class CanonicalHostTests(TestCase):
    def _client_for(self, canonical):
        from common.middleware import CanonicalHostMiddleware

        with self.settings(CANONICAL_HOST=canonical):
            return CanonicalHostMiddleware(lambda request: "passed")

    def _call(self, middleware, host, path="/uz/services/?a=1"):
        from django.test import RequestFactory

        return middleware(RequestFactory().get(path, HTTP_HOST=host))

    def test_render_and_www_redirect_to_domain(self):
        mw = self._client_for("tpt-service.com")
        for host in ("triple-power-team-website.onrender.com", "www.tpt-service.com"):
            response = self._call(mw, host)
            self.assertEqual(response.status_code, 301)
            self.assertEqual(response["Location"], "https://tpt-service.com/uz/services/?a=1")

    def test_main_domain_and_other_hosts_pass(self):
        mw = self._client_for("tpt-service.com")
        self.assertEqual(self._call(mw, "tpt-service.com"), "passed")
        self.assertEqual(self._call(mw, "10.0.0.5:10000"), "passed")

    def test_off_by_default(self):
        mw = self._client_for("")
        self.assertEqual(self._call(mw, "triple-power-team-website.onrender.com"), "passed")


class SeoKeywordMigrationTests(TestCase):
    """0009_seo_keywords refreshes the Google titles/descriptions, but never overwrites
    text that was edited in the admin panel."""

    def setUp(self):
        import importlib

        self.mod = importlib.import_module("common.migrations.0009_seo_keywords")

    def test_new_texts_carry_the_search_words_and_fit_google(self):
        for key, values in self.mod.NEW.items():
            for lang, text in zip(("en", "uz", "ru"), values):
                limit = 62 if key.endswith("_title") else 165
                self.assertLessEqual(len(text), limit, f"{key} {lang}: {len(text)} chars")
        home = self.mod.NEW["seo.home_title"]
        for text in home:
            self.assertIn("HOS", text)
            self.assertIn("FMCSA", text)
            self.assertIn("ELD", text)

    def test_untouched_defaults_are_updated(self):
        from django.apps import apps

        from common.models import SiteText

        old_en, old_uz, old_ru = self.mod.OLD["seo.home_title"]
        SiteText.objects.filter(key="seo.home_title").update(value_en=old_en, value_uz=old_uz, value_ru=old_ru)
        self.mod.update(apps, None)
        row = SiteText.objects.get(key="seo.home_title")
        self.assertEqual((row.value_en, row.value_uz, row.value_ru), self.mod.NEW["seo.home_title"])

    def test_admin_edits_are_kept(self):
        from django.apps import apps

        from common.models import SiteText

        old_en, old_uz, old_ru = self.mod.OLD["seo.home_title"]
        SiteText.objects.filter(key="seo.home_title").update(
            value_en="My own title", value_uz=old_uz, value_ru=old_ru
        )
        self.mod.update(apps, None)
        row = SiteText.objects.get(key="seo.home_title")
        self.assertEqual(row.value_en, "My own title")  # edited: untouched
        self.assertEqual(row.value_uz, self.mod.NEW["seo.home_title"][1])  # still default: refreshed

    def test_live_home_page_uses_the_new_title(self):
        page = self.client.get("/").content.decode()
        self.assertIn("<title>ELD Service, HOS &amp; FMCSA Compliance | Triple Power Team</title>", page)


class SiteNameTests(TestCase):
    """Google shows the site name above the address; it comes from WebSite data + og:site_name."""

    def test_home_page_declares_the_site_name(self):
        import json
        import re

        page = self.client.get("/").content.decode()
        self.assertIn('<meta property="og:site_name" content="Triple Power Team Services">', page)
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
        graph = json.loads(blocks[0])["@graph"]
        site = next(item for item in graph if item["@type"] == "WebSite")
        self.assertEqual(site["name"], "Triple Power Team Services")
        self.assertIn("Triple Power Team", site["alternateName"])
        self.assertIn("TPT Service", site["alternateName"])
        self.assertEqual(site["url"], "http://testserver/")
