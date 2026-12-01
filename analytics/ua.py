"""Small, dependency-free helpers: device/browser/OS from the User-Agent, and
a readable traffic source from the referrer."""

import re
from urllib.parse import parse_qs, urlsplit

BOT_RE = re.compile(
    r"bot|crawl|spider|slurp|bingpreview|facebookexternalhit|embedly|preview|headless|"
    r"lighthouse|pingdom|uptime|monitor|curl|wget|python-requests|httpclient|go-http|scrapy",
    re.I,
)


def is_bot(ua):
    return not ua or bool(BOT_RE.search(ua))


def parse_ua(ua):
    ua = ua or ""
    if re.search(r"iPad|Tablet|PlayBook|Silk|(Android(?!.*Mobile))", ua):
        device = "tablet"
    elif re.search(r"Mobi|iPhone|iPod|Android|Windows Phone", ua):
        device = "mobile"
    else:
        device = "desktop"

    for name, pattern in [
        ("Edge", r"Edg/"),
        ("Opera", r"OPR/|Opera"),
        ("Yandex", r"YaBrowser"),
        ("Samsung", r"SamsungBrowser"),
        ("Telegram", r"Telegram"),
        ("Instagram", r"Instagram"),
        ("Facebook", r"FBAN|FBAV"),
        ("Chrome", r"Chrome/|CriOS"),
        ("Firefox", r"Firefox/|FxiOS"),
        ("Safari", r"Safari/"),
    ]:
        if re.search(pattern, ua):
            browser = name
            break
    else:
        browser = "Boshqa"

    if re.search(r"iPhone|iPad|iPod", ua):
        os_name = "iOS"
    elif "Android" in ua:
        os_name = "Android"
    elif "Windows" in ua:
        os_name = "Windows"
    elif "Mac OS X" in ua or "Macintosh" in ua:
        os_name = "macOS"
    elif "CrOS" in ua:
        os_name = "ChromeOS"
    elif "Linux" in ua:
        os_name = "Linux"
    else:
        os_name = "Boshqa"
    return device, browser, os_name


SOURCES = [
    ("Google", r"(^|\.)google\."),
    ("Bing", r"(^|\.)bing\.com$"),
    ("Yandex", r"(^|\.)yandex\.|(^|\.)ya\.ru$"),
    ("DuckDuckGo", r"duckduckgo\.com$"),
    ("Telegram", r"(^|\.)t\.me$|telegram"),
    ("Facebook", r"facebook\.com$|(^|\.)fb\.|fb\.com$"),
    ("Instagram", r"instagram\.com$"),
    ("LinkedIn", r"linkedin\.com$|lnkd\.in$"),
    ("YouTube", r"youtube\.com$|youtu\.be$"),
    ("WhatsApp", r"whatsapp\.(com|net)$|wa\.me$"),
    ("X (Twitter)", r"(^|\.)x\.com$|twitter\.com$|t\.co$"),
    ("ChatGPT", r"chatgpt\.com$|openai\.com$"),
]

DIRECT = "To'g'ridan-to'g'ri"


def traffic_source(referrer, path, own_hosts):
    """utm_source wins; then the referrer's site; same-site referrer -> "" (internal)."""
    query = parse_qs(urlsplit(path).query)
    if query.get("utm_source"):
        return query["utm_source"][0][:60].strip().capitalize()
    if not referrer:
        return DIRECT
    host = (urlsplit(referrer).hostname or "").lower()
    if not host:
        return DIRECT
    if host in own_hosts:
        return ""
    for name, pattern in SOURCES:
        if re.search(pattern, host):
            return name
    return host.removeprefix("www.")[:60]
