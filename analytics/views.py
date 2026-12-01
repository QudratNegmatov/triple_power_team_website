import json
import uuid
from urllib.parse import urlsplit

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from common.forms import client_ip

from .geo import header_country
from .models import PageView
from .ua import is_bot, parse_ua, traffic_source

VISITOR_COOKIE = "tpt_vid"
SESSION_COOKIE = "tpt_sid"
SESSION_GAP = 30 * 60  # a new visit starts after 30 minutes without activity
MAX_DURATION = 4 * 3600
RATE_LIMIT = 240  # page views per IP per 10 minutes


def _same_origin(request):
    origin = request.META.get("HTTP_ORIGIN")
    if not origin:
        return True  # sendBeacon from older browsers may omit it
    return urlsplit(origin).hostname == request.get_host().split(":")[0]


def _payload(request):
    try:
        data = json.loads(request.body[:4000] or b"{}")
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _set_cookie(response, name, value, max_age):
    response.set_cookie(
        name, value, max_age=max_age, httponly=True, samesite="Lax", secure=not settings.DEBUG
    )


def _valid_id(value):
    try:
        return str(uuid.UUID(str(value)))
    except ValueError:
        return None


@csrf_exempt
@require_POST
def collect(request):
    """Record one page view; answers with its id for the timing pings."""
    ua = request.META.get("HTTP_USER_AGENT", "")[:500]
    data = _payload(request)
    if data is None or not _same_origin(request) or is_bot(ua):
        return HttpResponse(status=204)
    if request.user.is_authenticated and request.user.is_staff:
        return HttpResponse(status=204)  # the team's own visits are not counted
    ip = client_ip(request) or None
    key = f"analytics-rate:{ip}"
    count = cache.get(key, 0)
    if count >= RATE_LIMIT:
        return HttpResponse(status=429)
    cache.set(key, count + 1, 600)

    path = str(data.get("p") or "/")[:300]
    if not path.startswith("/") or path.startswith("//") or "\\" in path:
        path = "/"
    visitor = _valid_id(request.COOKIES.get(VISITOR_COOKIE)) or str(uuid.uuid4())
    session = _valid_id(request.COOKIES.get(SESSION_COOKIE)) or str(uuid.uuid4())
    device, browser, os_name = parse_ua(ua)
    own_hosts = {request.get_host().split(":")[0].lower(), *[h.lower() for h in settings.ALLOWED_HOSTS]}
    referrer = str(data.get("r") or "")[:500]
    if not referrer.lower().startswith(("http://", "https://")):
        referrer = ""  # keep only real web addresses
    view = PageView.objects.create(
        visitor_id=visitor,
        session_id=session,
        ip=ip,
        country=header_country(request),
        timezone=str(data.get("tz") or "")[:64],
        path=path,
        title=str(data.get("t") or "")[:200],
        language=str(data.get("l") or "")[:5],
        referrer=referrer,
        source=traffic_source(referrer, path, own_hosts),
        device=device,
        browser=browser,
        os=os_name,
        screen=str(data.get("s") or "")[:20],
    )
    response = JsonResponse({"id": str(view.pk)})
    _set_cookie(response, VISITOR_COOKIE, visitor, 365 * 86400)
    _set_cookie(response, SESSION_COOKIE, session, SESSION_GAP)
    return response


@csrf_exempt
@require_POST
def ping(request):
    """Update how long a page has been on screen (only the visitor's own views)."""
    data = _payload(request)
    visitor = _valid_id(request.COOKIES.get(VISITOR_COOKIE))
    view_id = _valid_id((data or {}).get("id"))
    if not (data and visitor and view_id and _same_origin(request)):
        return HttpResponse(status=204)
    try:
        seconds = max(0, min(int(data.get("d", 0)), MAX_DURATION))
    except (TypeError, ValueError):
        return HttpResponse(status=204)
    PageView.objects.filter(pk=view_id, visitor_id=visitor, duration__lt=seconds).update(duration=seconds)
    response = HttpResponse(status=204)
    session = _valid_id(request.COOKIES.get(SESSION_COOKIE))
    if session:
        _set_cookie(response, SESSION_COOKIE, session, SESSION_GAP)  # still active: keep the visit going
    return response
