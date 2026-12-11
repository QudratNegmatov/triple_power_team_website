"""Search-engine titles and descriptions that carry the words people actually search for
(ELD service, HOS, FMCSA, DOT audit). A text is replaced only while it still equals the
value seeded in 0007: anything edited in the admin panel is left alone."""

import importlib

from django.db import migrations

seed_0007 = importlib.import_module("common.migrations.0007_seo_text")

# key -> (en, uz, ru). Titles stay near 60 characters, descriptions under 160.
NEW = {
    "seo.home_title": (
        "ELD Service, HOS & FMCSA Compliance | Triple Power Team",
        "ELD xizmati, HOS va FMCSA talablari | Triple Power Team",
        "ELD-сервис, HOS и FMCSA compliance | Triple Power Team",
    ),
    "seo.default_description": (
        "ELD service for US trucking companies and owner-operators: HOS log monitoring, FMCSA compliance, DOT audit support, IFTA and 24/7 dispatch.",
        "AQSHdagi trucking kompaniyalar va owner-operatorlar uchun ELD xizmati: HOS loglari nazorati, FMCSA talablariga rioya, DOT audit yordami, IFTA va 24/7 dispatch.",
        "ELD-сервис для траковых компаний и owner-operators в США: контроль HOS-логов, соблюдение FMCSA, поддержка на DOT-аудитах, IFTA и диспетчеризация 24/7.",
    ),
    "seo.services_title": (
        "ELD, HOS Compliance & Dispatch Services | Triple Power Team",
        "ELD, HOS compliance va Dispatch xizmatlari | Triple Power Team",
        "ELD, HOS compliance и диспетчеризация | Triple Power Team",
    ),
    "seo.services_description": (
        "ELD service with HOS log monitoring, FMCSA compliance and DOT audit support, plus dispatchers who find well-paying loads. Safety and Fleet coming soon.",
        "HOS loglari nazorati, FMCSA talablariga rioya va DOT audit yordami bilan ELD xizmati hamda yaxshi to'lanadigan yuk topadigan dispatch jamoasi.",
        "ELD-сервис с контролем HOS-логов, соблюдением FMCSA и поддержкой на DOT-аудитах, а также диспетчеры, которые находят выгодные грузы.",
    ),
}

OLD = {key: (en, uz, ru) for key, _desc, en, uz, ru in seed_0007.TEXTS if key in NEW}


def update(apps, schema_editor):
    SiteText = apps.get_model("common", "SiteText")
    for key, new_values in NEW.items():
        row = SiteText.objects.filter(key=key).first()
        if row is None:
            continue
        for field, old, new in zip(("value_en", "value_uz", "value_ru"), OLD[key], new_values):
            if getattr(row, field) == old:
                setattr(row, field, new)
        row.save(update_fields=["value_en", "value_uz", "value_ru"])


def restore(apps, schema_editor):
    SiteText = apps.get_model("common", "SiteText")
    for key, new_values in NEW.items():
        row = SiteText.objects.filter(key=key).first()
        if row is None:
            continue
        for field, old, new in zip(("value_en", "value_uz", "value_ru"), OLD[key], new_values):
            if getattr(row, field) == new:
                setattr(row, field, old)
        row.save(update_fields=["value_en", "value_uz", "value_ru"])


class Migration(migrations.Migration):

    dependencies = [
        ("common", "0008_sitetext_key_allow_dots"),
    ]

    operations = [
        migrations.RunPython(update, restore),
    ]
