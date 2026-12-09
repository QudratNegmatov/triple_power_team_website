from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from common.sitemaps import SITEMAPS
from analytics import views as analytics_views
from common.views import favicon, robots_txt, security_txt

urlpatterns = [
    # The panel adds its own prefixes (ADMIN_URL for login, PANEL_URL for the rest).
    path("", include("panel.urls")),
    path("i18n/", include("django.conf.urls.i18n")),
    path("robots.txt", robots_txt, name="robots_txt"),
    path("a/collect/", analytics_views.collect, name="analytics_collect"),
    path("a/ping/", analytics_views.ping, name="analytics_ping"),
    path("favicon.ico", favicon),
    path(".well-known/security.txt", security_txt),
    path("sitemap.xml", sitemap, {"sitemaps": SITEMAPS}, name="django.contrib.sitemaps.views.sitemap"),
]

# Every visitor page has its own address per language, so search engines can
# index all three: English at /, Uzbek at /uz/..., Russian at /ru/...
urlpatterns += i18n_patterns(
    path("", include("core.urls")),
    path("services/", include("services.urls")),
    path("products/", include("products.urls")),
    path("portfolio/", include("portfolio.urls")),
    path("news/", include("news.urls")),
    prefix_default_language=False,
)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
