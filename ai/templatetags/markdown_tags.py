"""Sanitized Markdown rendering for stored AI chat messages."""

import bleach
import markdown
from django import template
from django.utils.safestring import mark_safe

register = template.Library()

ALLOWED_TAGS = {
    'p', 'br', 'strong', 'em', 'del', 'ul', 'ol', 'li',
    'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'blockquote',
    'code', 'pre', 'hr', 'table', 'thead', 'tbody', 'tr', 'th', 'td',
}


@register.filter
def to_html(value):
    """Render Markdown and remove unsafe HTML before marking it safe."""
    rendered = markdown.markdown(
        value or '',
        extensions=('tables', 'fenced_code'),
    )
    cleaned = bleach.clean(
        rendered,
        tags=ALLOWED_TAGS,
        attributes={},
        protocols=(),
        strip=True,
    )
    return mark_safe(cleaned)
