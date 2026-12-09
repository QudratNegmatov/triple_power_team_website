"""Tell the team right away when a visitor leaves contact details.

Two optional channels, each switched on by environment variables (see deploy/env.example):
  * Telegram: TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID  (instant phone notification)
  * Email:    EMAIL_HOST (+ credentials) + NOTIFY_EMAIL_TO

Sending happens in a background thread after the database commit, so a slow or broken
notification service never delays or fails the visitor's request. Failures are logged
(without secrets) and the lead stays in the database either way.
"""

import json
import logging
import re
import threading
import urllib.request

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)

# Control characters in visitor text could break an email header or a chat message.
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def _clean(value, limit):
    return _CONTROL.sub(" ", str(value or "")).strip()[:limit]


def build_message(lead):
    """(subject, text) for a ContactMessage. Plain text only, so nothing is interpreted."""
    name = _clean(lead.name, 100).replace("\n", " ")
    lines = [
        f"Yangi so'rov: {lead.get_source_display()}",
        f"Ism: {name}",
        f"Telefon: {_clean(lead.phone, 30) or '-'}",
        f"Email: {_clean(lead.email, 254) or '-'}",
    ]
    if lead.page:
        lines.append(f"Sahifa: {_clean(lead.page, 300)}")
    if lead.message:
        lines.append("")
        lines.append(_clean(lead.message, 1500))
    return f"Yangi so'rov: {name}", "\n".join(lines)


def telegram_configured():
    return bool(getattr(settings, "TELEGRAM_BOT_TOKEN", "") and getattr(settings, "TELEGRAM_CHAT_ID", ""))


def email_configured():
    return bool(getattr(settings, "EMAIL_HOST", "") and getattr(settings, "NOTIFY_EMAIL_TO", []))


def send_telegram(text):
    url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = json.dumps(
        {"chat_id": settings.TELEGRAM_CHAT_ID, "text": text[:4000], "disable_web_page_preview": True}
    ).encode()
    request = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=8) as response:
        response.read()


def send_email(subject, text):
    send_mail(
        subject,
        text,
        getattr(settings, "DEFAULT_FROM_EMAIL", None) or settings.EMAIL_HOST_USER or None,
        list(settings.NOTIFY_EMAIL_TO),
        fail_silently=False,
    )


def _deliver(subject, text):
    # The bot token is part of the Telegram URL, so errors are logged by type only.
    if telegram_configured():
        for attempt in (1, 2):
            try:
                send_telegram(text)
                break
            except Exception as exc:  # noqa: BLE001 - never let a notification crash anything
                logger.warning("Telegram notification failed (try %s): %s", attempt, type(exc).__name__)
    if email_configured():
        try:
            send_email(subject, text)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Email notification failed: %s", type(exc).__name__)


def notify_new_lead(lead):
    """Called once, right after the lead is committed."""
    if not (telegram_configured() or email_configured()):
        return
    subject, text = build_message(lead)
    if getattr(settings, "NOTIFY_ASYNC", True):
        threading.Thread(target=_deliver, args=(subject, text), daemon=True).start()
    else:
        _deliver(subject, text)
