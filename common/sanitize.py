"""Allow-list HTML cleaning for rich text written in the panel. Scripts,
event handlers (onclick=...), styles, iframes and javascript: links are
removed; links to other sites get rel="noopener noreferrer"."""

import nh3

TAGS = {
    "p", "br", "b", "strong", "i", "em", "u", "s", "h2", "h3", "h4",
    "ul", "ol", "li", "a", "blockquote", "hr", "span", "div",
}
ATTRIBUTES = {"a": {"href", "title", "target"}}
URL_SCHEMES = {"http", "https", "mailto", "tel"}


def clean_html(value):
    if not value:
        return ""
    return nh3.clean(
        str(value),
        tags=TAGS,
        attributes=ATTRIBUTES,
        url_schemes=URL_SCHEMES,
        link_rel="noopener noreferrer",
    )
