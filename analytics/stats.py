"""Numbers and a short written analysis for the panel's statistics page."""

import datetime
import zoneinfo
from collections import Counter

from django.conf import settings
from django.db.models import Count, Max, Min, Q, Sum
from django.db.models.functions import TruncDate, TruncHour
from django.utils import timezone

from .geo import country_label
from .models import PageView
from .ua import DIRECT

PERIODS = [(1, "24 soat"), (7, "7 kun"), (30, "30 kun"), (90, "90 kun")]
DEVICE_LABELS = {"mobile": "Telefon", "desktop": "Kompyuter", "tablet": "Planshet"}
LANG_LABELS = {"en": "Inglizcha", "uz": "O'zbekcha", "ru": "Ruscha"}


def tz():
    return zoneinfo.ZoneInfo(getattr(settings, "ANALYTICS_TIME_ZONE", "Asia/Tashkent"))


def human_duration(seconds):
    seconds = int(seconds or 0)
    if seconds < 60:
        return f"{seconds} s"
    minutes, sec = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes} daq {sec} s" if sec else f"{minutes} daq"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} soat {minutes} daq"


def purge_old():
    days = getattr(settings, "ANALYTICS_RETENTION_DAYS", 180)
    PageView.objects.filter(started_at__lt=timezone.now() - datetime.timedelta(days=days)).delete()


def _summary(qs):
    views = qs.count()
    visitors = qs.values("visitor_id").distinct().count()
    sessions = list(
        qs.values("session_id").annotate(pages=Count("id"), time=Sum("duration")).values_list("pages", "time")
    )
    n = len(sessions)
    total_time = sum(t or 0 for _, t in sessions)
    bounces = sum(1 for pages, _ in sessions if pages == 1)
    return {
        "views": views,
        "visitors": visitors,
        "sessions": n,
        "avg_time": total_time / n if n else 0,
        "pages_per_session": views / n if n else 0,
        "bounce": 100 * bounces / n if n else 0,
    }


def _change(now, before):
    if not before:
        return None
    return round(100 * (now - before) / before)


def _bars(rows, total, label=lambda v: v):
    """Rows of (value, count) -> list for horizontal bars (share of the biggest)."""
    top = max((c for _, c in rows), default=0)
    return [
        {
            "label": label(value),
            "raw": value,
            "count": count,
            "share": round(100 * count / total) if total else 0,
            "width": round(100 * count / top) if top else 0,
        }
        for value, count in rows
    ]


def _series(qs, days, zone):
    """Visitors per day (or per hour for 24 h), every bucket present."""
    now = timezone.localtime(timezone.now(), zone)
    if days == 1:
        trunc = TruncHour("started_at", tzinfo=zone)
        start = now.replace(minute=0, second=0, microsecond=0) - datetime.timedelta(hours=23)
        keys = [start + datetime.timedelta(hours=i) for i in range(24)]
        fmt = "%H:00"
    else:
        trunc = TruncDate("started_at", tzinfo=zone)
        keys = [now.date() - datetime.timedelta(days=days - 1 - i) for i in range(days)]
        fmt = "%d.%m"
    rows = qs.annotate(bucket=trunc).values("bucket").annotate(
        visitors=Count("visitor_id", distinct=True), views=Count("id")
    )
    by_key = {}
    for row in rows:
        key = row["bucket"]
        if days == 1 and key is not None:
            key = timezone.localtime(key, zone).replace(tzinfo=None)
        by_key[key] = row
    points = []
    for key in keys:
        lookup = key.replace(tzinfo=None) if days == 1 else key
        row = by_key.get(lookup, {})
        points.append({"label": key.strftime(fmt), "visitors": row.get("visitors", 0), "views": row.get("views", 0)})
    return points


def chart(points, width=760, height=220):
    """Column chart geometry (one series: visitors). Bars <= 24px, 4px rounded
    top, square at the baseline, a 2px gap between neighbours."""
    left, right, top, bottom = 36, 8, 18, 26
    plot_w, plot_h = width - left - right, height - top - bottom
    peak = max((p["visitors"] for p in points), default=0)
    step = _nice_step(peak)
    y_max = step * max(1, -(-peak // step)) if peak else 4
    slot = plot_w / max(len(points), 1)
    bar_w = max(2, min(24, slot - 2))
    bars = []
    peak_index = max(range(len(points)), key=lambda i: points[i]["visitors"]) if peak else None
    label_every = max(1, len(points) // 10)
    for i, p in enumerate(points):
        h = plot_h * p["visitors"] / y_max if y_max else 0
        x = left + i * slot + (slot - bar_w) / 2
        y = top + plot_h - h
        r = min(4, h, bar_w / 2)
        path = (
            f"M{x:.1f},{top + plot_h:.1f} L{x:.1f},{y + r:.1f} Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f} "
            f"L{x + bar_w - r:.1f},{y:.1f} Q{x + bar_w:.1f},{y:.1f} {x + bar_w:.1f},{y + r:.1f} "
            f"L{x + bar_w:.1f},{top + plot_h:.1f} Z"
        ) if h > 0 else ""
        bars.append({
            "path": path,
            "hit_x": _n(left + i * slot),
            "hit_w": _n(slot),
            "cx": _n(x + bar_w / 2),
            "top_y": _n(y - 6),
            "label": p["label"],
            "visitors": p["visitors"],
            "views": p["views"],
            "show_tick": i % label_every == 0 or i == len(points) - 1,
            "is_peak": i == peak_index,
        })
    grid = [
        {"y": _n(top + plot_h - plot_h * v / y_max), "value": v, "label_x": _n(left - 6)}
        for v in range(0, y_max + 1, max(step, 1))
    ]
    return {
        "width": width, "height": height, "bars": bars, "grid": grid,
        "left": _n(left), "right": _n(width - right), "base_y": _n(top + plot_h), "tick_y": _n(height - 8),
    }


def _n(value):
    """SVG numbers as text, so the panel's Uzbek number format (comma) never touches them."""
    return f"{value:.1f}"


def _nice_step(peak):
    if peak <= 4:
        return 1
    raw = peak / 4
    magnitude = 10 ** (len(str(int(raw))) - 1)
    for m in (1, 2, 5, 10):
        if raw <= m * magnitude:
            return m * magnitude
    return 10 * magnitude


def overview(days):
    zone = tz()
    now = timezone.now()
    start = now - datetime.timedelta(days=days)
    qs = PageView.objects.filter(started_at__gte=start)
    prev = PageView.objects.filter(started_at__gte=start - datetime.timedelta(days=days), started_at__lt=start)

    summary = _summary(qs)
    before = _summary(prev)
    summary["visitors_change"] = _change(summary["visitors"], before["visitors"])
    summary["views_change"] = _change(summary["views"], before["views"])
    summary["avg_time_label"] = human_duration(summary["avg_time"])

    visitors_total = summary["visitors"] or 0

    def by_visitors(field, limit=8):
        rows = (
            qs.values(field).annotate(n=Count("visitor_id", distinct=True)).order_by("-n")[:limit]
        )
        return [(r[field], r["n"]) for r in rows]

    countries = _bars(by_visitors("country", 10), visitors_total, country_label)
    devices = _bars(by_visitors("device"), visitors_total, lambda v: DEVICE_LABELS.get(v, v or "—"))
    browsers = _bars(by_visitors("browser"), visitors_total)
    systems = _bars(by_visitors("os"), visitors_total)
    zones = _bars(by_visitors("timezone"), visitors_total, lambda v: v or "Noma'lum")
    languages = _bars(by_visitors("language"), visitors_total, lambda v: LANG_LABELS.get(v, v or "—"))

    source_rows = (
        qs.exclude(source="").values("source").annotate(n=Count("session_id", distinct=True)).order_by("-n")[:10]
    )
    source_list = [(r["source"], r["n"]) for r in source_rows]
    sources = _bars(source_list, sum(n for _, n in source_list))

    page_rows = (
        qs.values("path").annotate(views=Count("id"), visitors=Count("visitor_id", distinct=True),
                                   avg=Sum("duration") / Count("id")).order_by("-views")[:12]
    )
    pages = [
        {**r, "avg_label": human_duration(r["avg"] or 0)} for r in page_rows
    ]
    top_views = pages[0]["views"] if pages else 0
    for p in pages:
        p["width"] = round(100 * p["views"] / top_views) if top_views else 0

    points = _series(qs, days, zone)
    return {
        "summary": summary,
        "countries": countries,
        "devices": devices,
        "browsers": browsers,
        "systems": systems,
        "zones": zones,
        "languages": languages,
        "sources": sources,
        "pages": pages,
        "points": points,
        "chart": chart(points),
        "insights": insights(qs, summary, countries, devices, sources, pages, points, days, zone),
    }


def insights(qs, summary, countries, devices, sources, pages, points, days, zone):
    notes = []
    if not summary["views"]:
        return ["Bu davrda hali tashrif yo'q. Statistika birinchi tashrifchilar kelishi bilan to'plana boshlaydi."]
    period = dict(PERIODS)[days]
    change = summary["visitors_change"]
    if change is not None:
        trend = "o'sdi" if change > 0 else "kamaydi" if change < 0 else "o'zgarmadi"
        notes.append(
            f"Oxirgi {period}da {summary['visitors']} ta tashrifchi bo'ldi — oldingi {period}ga nisbatan "
            f"{abs(change)}% {trend}." if change else
            f"Oxirgi {period}da {summary['visitors']} ta tashrifchi bo'ldi — oldingi davr bilan bir xil."
        )
    else:
        notes.append(f"Oxirgi {period}da {summary['visitors']} ta tashrifchi {summary['views']} ta sahifani ko'rdi.")

    known = [c for c in countries if c["raw"] not in ("", "--")]
    if known:
        top = known[0]
        notes.append(f"Eng ko'p tashrif {top['label']}dan: tashrifchilarning {top['share']}%.")
        us = next((c for c in countries if c["raw"] == "US"), None)
        if (not us or us["share"] < 30) and top["raw"] != "US":
            notes.append("AQShdan tashrif kam. Asosiy mijozlar AQShda bo'lsa, Google Business Profile, "
                         "inglizcha yangiliklar va AQSh trucking guruhlarida ulashish foyda beradi.")

    mobile = next((d for d in devices if d["raw"] == "mobile"), None)
    if mobile and mobile["share"] >= 50:
        notes.append(f"Tashrifchilarning {mobile['share']}% telefondan kiryapti — sayt telefonda qulay bo'lishi muhim.")

    avg = summary["avg_time"]
    if avg:
        if avg < 20:
            notes.append(f"O'rtacha vaqt juda qisqa ({summary['avg_time_label']}). Bosh sahifada asosiy taklif va "
                         "\"Bog'lanish\" tugmasi darhol ko'rinishi kerak.")
        elif avg >= 90:
            notes.append(f"Tashrifchilar saytda o'rtacha {summary['avg_time_label']} qolmoqda — bu yaxshi ko'rsatkich.")
        else:
            notes.append(f"Tashrifchi saytda o'rtacha {summary['avg_time_label']} qolmoqda.")

    if summary["sessions"] >= 5:
        if summary["bounce"] >= 70:
            notes.append(f"Tashriflarning {round(summary['bounce'])}% faqat bitta sahifa bilan tugayapti. "
                         "Xizmatlar va tariflarga havolalarni ko'proq ko'rsatish foydali.")
        else:
            notes.append(f"Har bir tashrifda o'rtacha {summary['pages_per_session']:.1f} ta sahifa ko'rilmoqda.")

    if sources:
        top = sources[0]
        if top["raw"] == DIRECT:
            notes.append(f"Tashriflarning {top['share']}% to'g'ridan-to'g'ri (manzilni yozib yoki havoladan).")
        else:
            notes.append(f"Eng ko'p tashrif manbai — {top['label']} ({top['share']}%).")
        if not any(s["raw"] == "Google" for s in sources):
            notes.append("Hali Google qidiruvidan tashrif yo'q — Search Console'ga sayt va sitemap'ni qo'shish kerak.")

    if pages:
        notes.append(f"Eng ko'p ko'rilgan sahifa: {pages[0]['path']} ({pages[0]['views']} marta).")

    best = max(points, key=lambda p: p["visitors"])
    if best["visitors"] and days > 1:
        notes.append(f"Eng faol kun: {best['label']} ({best['visitors']} tashrifchi).")
    hours = Counter(
        timezone.localtime(t, zone).hour for t in qs.values_list("started_at", flat=True)[:5000]
    )
    if hours:
        hour, _ = hours.most_common(1)[0]
        notes.append(f"Eng ko'p tashrif soat {hour:02d}:00–{(hour + 1) % 24:02d}:00 oralig'ida (Toshkent vaqti).")
    return notes


def ip_table(days, query=""):
    start = timezone.now() - datetime.timedelta(days=days)
    qs = PageView.objects.filter(started_at__gte=start).exclude(ip=None)
    if query:
        qs = qs.filter(Q(ip__startswith=query) | Q(country__iexact=query))
    return (
        qs.values("ip")
        .annotate(
            views=Count("id"),
            visits=Count("session_id", distinct=True),
            time=Sum("duration"),
            first=Min("started_at"),
            last=Max("started_at"),
            country=Max("country"),
            device=Max("device"),
        )
        .order_by("-last")
    )
