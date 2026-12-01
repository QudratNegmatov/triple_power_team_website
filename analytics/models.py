import uuid

from django.db import models
from django.utils import timezone as dj_timezone


class PageView(models.Model):
    """One page opened by a visitor. Written by the small script on public
    pages (so bots that don't run JavaScript are not counted); `duration` is
    the time the page was actually on screen, updated while it stays open."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    visitor_id = models.CharField(max_length=36, db_index=True)
    session_id = models.CharField(max_length=36, db_index=True)
    ip = models.GenericIPAddressField(null=True, blank=True, db_index=True)
    country = models.CharField(max_length=2, blank=True, help_text="ISO code; empty = not looked up yet, -- = unknown")
    timezone = models.CharField(max_length=64, blank=True)
    path = models.CharField(max_length=300)
    title = models.CharField(max_length=200, blank=True)
    language = models.CharField(max_length=5, blank=True)
    referrer = models.CharField(max_length=500, blank=True)
    source = models.CharField(max_length=60, blank=True, help_text="Where the visit came from; empty = from another page of the site")
    device = models.CharField(max_length=10, blank=True)
    browser = models.CharField(max_length=30, blank=True)
    os = models.CharField(max_length=30, blank=True)
    screen = models.CharField(max_length=20, blank=True)
    started_at = models.DateTimeField(default=dj_timezone.now, db_index=True)
    duration = models.PositiveIntegerField(default=0, help_text="Seconds the page was visible")

    class Meta:
        ordering = ["-started_at"]
        indexes = [models.Index(fields=["started_at", "visitor_id"])]

    def __str__(self):
        return f"{self.path} ({self.ip})"
