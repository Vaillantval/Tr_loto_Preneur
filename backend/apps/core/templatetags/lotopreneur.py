from django import template
from django.utils.safestring import mark_safe

from apps.core.markdown import render_markdown

register = template.Library()


@register.filter
def markdown(value):
    return mark_safe(render_markdown(value))  # noqa: S308 — sortie assainie par nh3
