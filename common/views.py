from django.conf import settings
from django.http import HttpResponse
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET


@require_GET
@cache_control(max_age=86400, public=True)
def robots_txt(request):
    lines = [
        "User-agent: *",
        # Only the login address is listed; PANEL_URL (if set) is deliberately not published.
        f"Disallow: /{settings.ADMIN_URL}",
        "Disallow: /i18n/",
        "Disallow: /a/",
        "",
        f"Sitemap: {request.build_absolute_uri('/sitemap.xml')}",
        "",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")


@require_GET
@cache_control(max_age=3600, public=True)
def favicon(request):
    from django.shortcuts import redirect
    from django.templatetags.static import static

    # Temporary redirect: the target's hashed name changes whenever the icon
    # does, so browsers must not remember this redirect forever.
    return redirect(static("img/favicon.svg"))


@require_GET
@cache_control(max_age=86400, public=True)
def security_txt(request):
    """How to report a security problem (RFC 9116)."""
    from datetime import timedelta

    from django.utils import timezone

    from core.models import ContactInfo

    info = ContactInfo.objects.filter(is_active=True).exclude(email="").first()
    email = info.email if info else "info@tpt-service.com"
    expires = (timezone.now() + timedelta(days=180)).strftime("%Y-%m-%dT00:00:00Z")
    body = f"Contact: mailto:{email}\nExpires: {expires}\nPreferred-Languages: en, uz, ru\n"
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


def csrf_failure(request, reason=""):
    """Friendly page instead of Django's technical CSRF error."""
    from django.shortcuts import render

    return render(request, "403_csrf.html", status=403)
