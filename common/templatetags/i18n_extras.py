from django import template
from django.utils.safestring import mark_safe

from common.i18n import get_site_text, get_translated

register = template.Library()


@register.simple_tag
def tr(obj, field_name):
    """Usage: {% tr service "title" %} -> service.title_<current language>"""
    return get_translated(obj, field_name)


@register.simple_tag
def tr_html(obj, field_name):
    """Same as tr, for rich-text fields: the HTML is cleaned (allow-list) first."""
    from common.sanitize import clean_html

    return mark_safe(clean_html(get_translated(obj, field_name)))


@register.simple_tag
def st(key):
    """Usage: {% st "nav.home" %} -> the SiteText value for the current language."""
    return get_site_text(key)


@register.filter
def localize_url(url):
    """Point a site-internal link (e.g. a hero button typed as "/about/") at
    the visitor's language version ("/uz/about/"). Other links are unchanged."""
    from common.i18n import current_language

    from urllib.parse import urlsplit

    from django.conf import settings

    url = (url or "").strip()
    parts = urlsplit(url)
    if parts.netloc and parts.hostname in settings.ALLOWED_HOSTS:
        # A full link to this same site: keep only the path part.
        url = parts.path + (f"?{parts.query}" if parts.query else "") + (f"#{parts.fragment}" if parts.fragment else "")
    if not url.startswith("/") or url.startswith("//"):
        return url
    return localized_path(url, current_language())


def localized_path(url, lang):
    """"/about/" -> "/uz/about/" for lang="uz". The link may be written in any
    language's form; unknown paths are returned unchanged."""
    from urllib.parse import urlsplit, urlunsplit

    from django.conf import settings
    from django.urls import Resolver404, resolve, reverse
    from django.utils import translation

    parts = urlsplit(url)
    for code, _name in settings.LANGUAGES:
        with translation.override(code):
            try:
                match = resolve(parts.path)
            except Resolver404:
                continue
        with translation.override(lang):
            try:
                path = reverse(match.view_name, args=match.args, kwargs=match.kwargs)
            except Exception:
                return url
        return urlunsplit(("", "", path, parts.query, parts.fragment))
    return url


@register.filter
def formatted_text(value):
    """Plain text from the admin -> paragraphs and bullet lists.

    - Blank lines separate blocks.
    - A one-line block ending with ":" ("Key Features:") becomes a label, and
      the block after it becomes a bullet list (one item per line) when it has
      several lines, or a paragraph when it has one.
    - Lines starting with "-", "*" or "•" are bullet items too.
    - Any other block is a paragraph (single line breaks kept)."""
    import re

    from django.utils.html import escape

    text = str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return ""
    bullet = re.compile(r"^\s*[-*•]\s+")
    parts, after_label = [], False
    for block in re.split(r"\n\s*\n", text):
        lines = [line.strip() for line in block.split("\n") if line.strip()]
        if not lines:
            continue
        if len(lines) == 1 and lines[0].endswith(":") and not bullet.match(lines[0]):
            parts.append(f'<p class="text-label">{escape(lines[0])}</p>')
            after_label = True
            continue
        if (after_label and len(lines) > 1) or all(bullet.match(line) for line in lines):
            items = "".join(f"<li>{escape(bullet.sub('', line))}</li>" for line in lines)
            if parts and parts[-1].startswith("<ul") and not after_label:
                parts[-1] = parts[-1][:-5] + items + "</ul>"
            else:
                parts.append(f'<ul class="text-list">{items}</ul>')
        else:
            parts.append("<p>" + "<br>".join(escape(line) for line in lines) + "</p>")
        after_label = False
    return mark_safe("".join(parts))


@register.simple_tag
def text_with_link(key, link_key, url):
    """SiteText `key` with "{link}" replaced by a link (text from `link_key`)."""
    from django.utils.html import escape

    text = get_site_text(key)
    link = f'<a href="{escape(url)}" target="_blank" rel="noopener">{escape(get_site_text(link_key))}</a>'
    if "{link}" not in text:
        return mark_safe(f"{escape(text)} {link}")
    before, _, after = text.partition("{link}")
    return mark_safe(f"{escape(before)}{link}{escape(after)}")
