from django import forms

from common.forms import SpamProtectedForm


class ContactForm(SpamProtectedForm):
    name = forms.CharField(max_length=100)
    email = forms.EmailField()
    message = forms.CharField(widget=forms.Textarea, max_length=3000)

    field_order = ["name", "email", "message", "website", "ts"]


class PopupForm(SpamProtectedForm):
    """The "Get in touch" pop-up: name and phone required, email optional."""

    name = forms.CharField(max_length=100)
    phone = forms.CharField(max_length=30)
    email = forms.EmailField(required=False)
    consent = forms.BooleanField()

    field_order = ["name", "phone", "email", "consent", "website", "ts"]

    def __init__(self, *args, **kwargs):
        from common.i18n import get_site_text

        kwargs.setdefault("auto_id", "lp_%s")
        super().__init__(*args, **kwargs)
        for name in ("name", "phone", "email"):
            self.fields[name].label = get_site_text(f"popup.{name}")
        self.fields["name"].widget.attrs["placeholder"] = get_site_text("popup.name_placeholder")
        self.fields["phone"].widget.attrs.update({"placeholder": "+1 000 000 0000", "inputmode": "tel"})
        self.fields["email"].widget.attrs["placeholder"] = "example@company.com"
        self.fields["consent"].error_messages["required"] = get_site_text("form.consent_required")

    def clean_phone(self):
        import re

        from common.i18n import get_site_text

        phone = self.cleaned_data["phone"].strip()
        digits = re.sub(r"\D", "", phone)
        if not re.fullmatch(r"[\d\s+().-]+", phone) or not 7 <= len(digits) <= 15:
            raise forms.ValidationError(get_site_text("form.phone_invalid"))
        return phone

    def submission_data(self):
        data = super().submission_data()
        data.pop("consent", None)
        return data
