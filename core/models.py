from ckeditor.fields import RichTextField
from django.db import models

from common.models import ContentModel, SubmissionModel


def hero_video_storage():
    """HeroSlide.video needs Cloudinary's video resource type, not its
    image-only default - using the plain "default" storage for a video
    upload makes Cloudinary reject it."""
    from django.conf import settings
    from django.core.files.storage import default_storage

    if getattr(settings, "CLOUDINARY_CLOUD_NAME", None):
        from cloudinary_storage.storage import VideoMediaCloudinaryStorage

        return VideoMediaCloudinaryStorage()
    return default_storage


class WhyChooseUs(ContentModel):
    eyebrow_en = models.CharField(max_length=100, default="Why choose us")
    eyebrow_uz = models.CharField(max_length=100, default="Nega bizni tanlashadi")
    eyebrow_ru = models.CharField(max_length=100, default="Почему выбирают нас")
    heading_en = models.CharField(max_length=200)
    heading_uz = models.CharField(max_length=200)
    heading_ru = models.CharField(max_length=200)
    intro_en = models.TextField()
    intro_uz = models.TextField()
    intro_ru = models.TextField()

    class Meta:
        verbose_name = "Why Choose Us section"
        verbose_name_plural = "Why Choose Us section"

    def __str__(self):
        return self.heading_en


class WhyChooseUsPoint(ContentModel):
    section = models.ForeignKey(WhyChooseUs, related_name="points", on_delete=models.CASCADE)
    icon = models.CharField(
        max_length=50,
        blank=True,
        help_text="Icon keyword (truck, clock, warehouse, star, shield, users, document, package, map-pin, dashboard, check, globe)",
    )
    image = models.ImageField(upload_to="why_us/", blank=True, null=True)
    title_en = models.CharField(max_length=150)
    title_uz = models.CharField(max_length=150)
    title_ru = models.CharField(max_length=150)
    short_description_en = models.CharField(max_length=250)
    short_description_uz = models.CharField(max_length=250)
    short_description_ru = models.CharField(max_length=250)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.title_en


class WhyChooseUsStat(ContentModel):
    section = models.ForeignKey(WhyChooseUs, related_name="stats", on_delete=models.CASCADE)
    icon = models.CharField(
        max_length=50,
        help_text="truck, clock, warehouse, star, shield, users, document, package, map-pin, dashboard, check, globe",
    )
    number = models.CharField(max_length=20, help_text='e.g. "120+" or "99%"')
    label_en = models.CharField(max_length=50)
    label_uz = models.CharField(max_length=50)
    label_ru = models.CharField(max_length=50)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"{self.number} {self.label_en}"


class HeroSlide(ContentModel):
    title_en = models.CharField(max_length=150)
    title_uz = models.CharField(max_length=150)
    title_ru = models.CharField(max_length=150)
    description_en = models.TextField(max_length=200, help_text="Keep it short - long text breaks the hero layout.")
    description_uz = models.TextField(max_length=200)
    description_ru = models.TextField(max_length=200)
    button_name_en = models.CharField(max_length=50, blank=True)
    button_name_uz = models.CharField(max_length=50, blank=True)
    button_name_ru = models.CharField(max_length=50, blank=True)
    button_url = models.CharField(max_length=200, blank=True)
    image = models.ImageField(upload_to="hero/", blank=True, null=True)
    video = models.FileField(upload_to="hero/", blank=True, null=True, storage=hero_video_storage)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.title_en

    def clean(self):
        from django.core.exceptions import ValidationError

        if not self.image and not self.video:
            raise ValidationError("Add either an image or a video for this slide.")


class AboutPage(ContentModel):
    """The company's own info block on the About page (and its homepage preview)."""

    title_en = models.CharField(max_length=200)
    title_uz = models.CharField(max_length=200)
    title_ru = models.CharField(max_length=200)
    short_description_en = models.TextField(help_text="Shown on the homepage preview card.")
    short_description_uz = models.TextField()
    short_description_ru = models.TextField()
    full_description_en = RichTextField(help_text="Full write-up shown on the About page.")
    full_description_uz = RichTextField()
    full_description_ru = RichTextField()
    contact_label_en = models.CharField(max_length=50, blank=True, help_text='e.g. "Contact us"')
    contact_label_uz = models.CharField(max_length=50, blank=True)
    contact_label_ru = models.CharField(max_length=50, blank=True)
    contact_url = models.CharField(max_length=200, blank=True)
    image = models.ImageField(upload_to="about/", blank=True, null=True)

    class Meta:
        verbose_name = "About page (company info)"
        verbose_name_plural = "About page (company info)"

    def __str__(self):
        return self.title_en


class Founder(ContentModel):
    """One of the company's founders, shown on the About page in an alternating layout."""

    name = models.CharField(max_length=150, help_text="Full name — not translated.")
    description_en = models.TextField(help_text="What they say about themselves.")
    description_uz = models.TextField()
    description_ru = models.TextField()
    contact = models.CharField(
        max_length=150, blank=True, help_text="Email, phone, or a social/profile link."
    )
    image = models.ImageField(upload_to="founders/", blank=True, null=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.name


class Testimonial(ContentModel):
    """A client quote shown on the homepage (up to 6, rotating 3 at a time)."""

    name = models.CharField(max_length=150, help_text="Full name — not translated.")
    role_en = models.CharField(max_length=150, help_text='Who they are, e.g. "Fleet Owner, Sunrise Logistics"')
    role_uz = models.CharField(max_length=150)
    role_ru = models.CharField(max_length=150)
    feedback_en = models.TextField()
    feedback_uz = models.TextField()
    feedback_ru = models.TextField()
    image = models.ImageField(upload_to="testimonials/", blank=True, null=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.name


class ContactInfo(ContentModel):
    """Sitewide contact details (email/phone are data, not translated content)."""

    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=50, blank=True)

    class Meta:
        verbose_name = "Contact info"
        verbose_name_plural = "Contact info"

    def __str__(self):
        return self.email or self.phone or "Contact info"


class ContactLocation(ContentModel):
    contact_info = models.ForeignKey(ContactInfo, related_name="locations", on_delete=models.CASCADE)
    address_en = models.CharField(max_length=250)
    address_uz = models.CharField(max_length=250)
    address_ru = models.CharField(max_length=250)
    map_url = models.CharField(max_length=300, blank=True, help_text="Optional link to a map.")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.address_en


class ContactMessage(SubmissionModel):
    SOURCE_CONTACT = "contact"
    SOURCE_POPUP = "popup"
    SOURCE_CHOICES = [(SOURCE_CONTACT, "Aloqa sahifasi"), (SOURCE_POPUP, "Reklama oynasi")]

    name = models.CharField(max_length=100)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    message = models.TextField(blank=True)
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default=SOURCE_CONTACT)
    page = models.CharField(max_length=300, blank=True, help_text="Page the visitor was on")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} <{self.email or self.phone}>"


class ContactPopup(ContentModel):
    """The "Get in touch" window shown to new visitors a few seconds after
    they arrive. Only the first active one is used."""

    title_en = models.CharField(max_length=80, default="Get in touch")
    title_uz = models.CharField(max_length=80, default="Biz bilan")
    title_ru = models.CharField(max_length=80, default="Свяжитесь")
    highlight_en = models.CharField(max_length=80, blank=True, default="with us", help_text="Green part of the title")
    highlight_uz = models.CharField(max_length=80, blank=True, default="bog'laning")
    highlight_ru = models.CharField(max_length=80, blank=True, default="с нами")
    lead_en = models.CharField(max_length=250)
    lead_uz = models.CharField(max_length=250)
    lead_ru = models.CharField(max_length=250)
    button_en = models.CharField(max_length=50, default="Send message")
    button_uz = models.CharField(max_length=50, default="Yuborish")
    button_ru = models.CharField(max_length=50, default="Отправить")
    success_en = models.CharField(max_length=250)
    success_uz = models.CharField(max_length=250)
    success_ru = models.CharField(max_length=250)
    delay_seconds = models.PositiveIntegerField(default=6, help_text="Seconds after arriving before it opens")
    hide_days = models.PositiveIntegerField(default=7, help_text="Not shown again for this many days after closing")

    class Meta:
        verbose_name = "Contact pop-up"

    def __str__(self):
        return f"{self.title_en} {self.highlight_en}".strip()


class PrivacyPolicy(ContentModel):
    """The privacy policy page (/privacy/). Plain text: blank lines split
    paragraphs, a line ending with ":" becomes a heading for the lines below."""

    title_en = models.CharField(max_length=150, default="Privacy Policy")
    title_uz = models.CharField(max_length=150, default="Maxfiylik siyosati")
    title_ru = models.CharField(max_length=150, default="Политика конфиденциальности")
    body_en = models.TextField()
    body_uz = models.TextField()
    body_ru = models.TextField()

    class Meta:
        verbose_name = "Privacy policy"
        verbose_name_plural = "Privacy policy"

    def __str__(self):
        return self.title_en
