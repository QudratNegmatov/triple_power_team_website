from django.conf import settings
from django.db import models


class TwoFactor(models.Model):
    """Time-based one-time codes (authenticator app) for a panel account."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="two_factor")
    secret = models.CharField(max_length=64)
    last_step = models.BigIntegerField(default=0, help_text="Last accepted 30-second step (a code works once).")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"2FA for {self.user}"
