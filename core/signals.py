from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import ContactMessage
from .notifications import notify_new_lead


@receiver(post_save, sender=ContactMessage)
def lead_created(sender, instance, created, **kwargs):
    # Only brand-new leads (not edits in the admin), and only once the row is committed.
    if created:
        transaction.on_commit(lambda: notify_new_lead(instance))
