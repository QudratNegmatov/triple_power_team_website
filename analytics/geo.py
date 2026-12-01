"""Country of an IP address.

1. Cloudflare's CF-IPCountry header, when the request carries it.
2. Otherwise the free DB-IP "IP to Country Lite" database (CC BY 4.0,
   https://db-ip.com), downloaded once a month into var/geoip/ and looked up
   in memory. Lookups happen when the statistics page is opened, never while a
   visitor is waiting."""

import bisect
import csv
import gzip
import io
import ipaddress
import logging
import time
from array import array
from datetime import date
from pathlib import Path

from django.conf import settings

log = logging.getLogger(__name__)

UNKNOWN = "--"
MAX_AGE = 35 * 86400
RETRY_AFTER = 6 * 3600
_db = None  # (v4_starts, v4_ends, v4_codes, v6_starts, v6_ends, v6_codes)
_failed_at = 0.0


def header_country(request):
    code = (request.META.get("HTTP_CF_IPCOUNTRY") or "").upper()
    return code if len(code) == 2 and code.isalpha() and code not in ("XX", "T1") else ""


def db_path():
    return Path(getattr(settings, "GEOIP_DIR", Path(settings.BASE_DIR) / "var" / "geoip")) / "dbip-country-lite.csv.gz"


def _download(path):
    import urllib.request

    today = date.today()
    months = [today.strftime("%Y-%m"), date(today.year - (today.month == 1), (today.month - 2) % 12 + 1, 1).strftime("%Y-%m")]
    path.parent.mkdir(parents=True, exist_ok=True)
    for month in months:
        url = f"https://download.db-ip.com/free/dbip-country-lite-{month}.csv.gz"
        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                data = response.read()
            path.write_bytes(data)
            log.info("GeoIP database downloaded: %s", url)
            return True
        except Exception as exc:  # network refused, 404 early in the month, ...
            log.warning("GeoIP download failed (%s): %s", url, exc)
    return False


def _load(path):
    v4s, v4e, v6s, v6e = array("Q"), array("Q"), array("Q"), array("Q")
    v4c, v6c = [], []
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        for start, end, code in csv.reader(fh):
            if ":" in start:
                v6s.append(int(ipaddress.IPv6Address(start)) >> 64)
                v6e.append(int(ipaddress.IPv6Address(end)) >> 64)
                v6c.append(code)
            else:
                v4s.append(int(ipaddress.IPv4Address(start)))
                v4e.append(int(ipaddress.IPv4Address(end)))
                v4c.append(code)
    return v4s, v4e, v4c, v6s, v6e, v6c


def database():
    """The loaded database, or None if it isn't available."""
    global _db, _failed_at
    if _db is not None:
        return _db
    path = db_path()
    fresh = path.exists() and time.time() - path.stat().st_mtime < MAX_AGE
    if not fresh:
        if time.time() - _failed_at < RETRY_AFTER:
            if not path.exists():
                return None
        elif not _download(path):
            _failed_at = time.time()
            if not path.exists():
                return None
    try:
        _db = _load(path)
    except Exception as exc:
        log.warning("GeoIP database unreadable: %s", exc)
        return None
    return _db


def lookup(ip, db):
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return UNKNOWN
    if addr.version == 4:
        starts, ends, codes, value = db[0], db[1], db[2], int(addr)
    else:
        if addr.ipv4_mapped:
            return lookup(str(addr.ipv4_mapped), db)
        starts, ends, codes, value = db[3], db[4], db[5], int(addr) >> 64
    i = bisect.bisect_right(starts, value) - 1
    if i >= 0 and value <= ends[i]:
        code = codes[i]
        return code if code != "ZZ" else UNKNOWN
    return UNKNOWN


def fill_countries(queryset, limit=3000):
    """Look up the country for page views that don't have one yet."""
    pending = list(
        queryset.filter(country="").exclude(ip=None).values_list("ip", flat=True).distinct()[:limit]
    )
    if not pending:
        return 0
    db = database()
    if db is None:
        return 0
    model = queryset.model
    for ip in pending:
        model.objects.filter(ip=ip, country="").update(country=lookup(ip, db))
    return len(pending)


# Country names in Uzbek for the countries most likely to show up; others
# fall back to the ISO code.
NAMES = {
    "US": "AQSH", "UZ": "O'zbekiston", "RU": "Rossiya", "KZ": "Qozog'iston", "KG": "Qirg'iziston",
    "TJ": "Tojikiston", "TM": "Turkmaniston", "CA": "Kanada", "MX": "Meksika", "TR": "Turkiya",
    "DE": "Germaniya", "GB": "Buyuk Britaniya", "FR": "Fransiya", "NL": "Niderlandiya", "PL": "Polsha",
    "UA": "Ukraina", "BY": "Belarus", "AZ": "Ozarbayjon", "GE": "Gruziya", "AM": "Armaniston",
    "AE": "BAA", "SA": "Saudiya Arabistoni", "IN": "Hindiston", "CN": "Xitoy", "KR": "Janubiy Koreya",
    "JP": "Yaponiya", "SG": "Singapur", "IE": "Irlandiya", "FI": "Finlandiya", "SE": "Shvetsiya",
    "LT": "Litva", "LV": "Latviya", "EE": "Estoniya", "CZ": "Chexiya", "IT": "Italiya", "ES": "Ispaniya",
    "BR": "Braziliya", "AU": "Avstraliya", "IL": "Isroil", "PK": "Pokiston", "AF": "Afg'oniston",
}


def country_label(code):
    if not code:
        return "Aniqlanmagan"
    if code == UNKNOWN:
        return "Noma'lum"
    flag = "".join(chr(0x1F1E6 + ord(c) - ord("A")) for c in code.upper())
    return f"{flag} {NAMES.get(code.upper(), code.upper())}"
