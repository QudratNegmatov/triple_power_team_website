from .models import ContactInfo


def contact_info(request):
    info = ContactInfo.objects.filter(is_active=True).prefetch_related("locations").first()
    return {"site_contact_info": info}


def contact_popup(request):
    """The "Get in touch" pop-up for visitors (not for the team, not on the
    contact and privacy pages, which have their own forms/links)."""
    from django.conf import settings

    from .forms import PopupForm
    from .models import ContactPopup

    match = getattr(request, "resolver_match", None)
    if (
        request.path.startswith((f"/{settings.ADMIN_URL}", f"/{settings.PANEL_URL}"))
        or (match and match.url_name in ("contact", "privacy"))
        or (request.user.is_authenticated and request.user.is_staff)
    ):
        return {}
    popup = ContactPopup.objects.filter(is_active=True).first()
    if popup is None:
        return {}
    return {"contact_popup": popup, "popup_form": PopupForm()}
