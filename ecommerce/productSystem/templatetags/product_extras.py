import re

from django import template
from django.conf import settings
from django.template.defaultfilters import floatformat
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()

SAFE_CSS_COLOR = re.compile(r"^(#[0-9a-fA-F]{3,8}|[a-zA-Z]{3,20})$")

BOLD = re.compile(r"\*\*(.+?)\*\*")
STRIKE = re.compile(r"~~(.+?)~~")
ITALIC = re.compile(r"\*(\S(?:.*?\S)?)\*")

BULLET = re.compile(r"^[-*]\s+(.*)$")
NUMBERED = re.compile(r"^\d+[.)]\s+(.*)$")
HEADING = re.compile(r"^#{1,3}\s+(.*)$")
QUOTE = re.compile(r"^&gt;\s?(.*)$")  # ">" has already been escaped
BLOCK_PREFIX = re.compile(r"^\s*([-*]\s+|\d+[.)]\s+|#{1,3}\s+|>\s?)")


@register.filter
def money(value):
    """1299.5 -> "1,299.50", with CURRENCY_SYMBOL from settings in front if one is set."""
    amount = floatformat(value, "2g")
    symbol = getattr(settings, "CURRENCY_SYMBOL", "")
    return f"{symbol}{amount}" if symbol else amount


@register.filter
def swatch(color):
    """A colour that is safe to put in a style attribute, or "transparent"."""
    color = (color or "").strip()
    return color if SAFE_CSS_COLOR.match(color) else "transparent"


@register.filter
def initials(user):
    """For the avatar: "Ada Lovelace" -> "AL", "Ada" -> "A", no name -> first letter of the username."""
    first = (user.first_name or "").strip()
    last = (user.last_name or "").strip()
    return ((first[:1] + last[:1]) or user.get_username()[:1]).upper()


@register.filter
def color_label(color):
    color = (color or "").strip()
    return color.upper() if color.startswith("#") else color.capitalize()


def _inline(text):
    text = BOLD.sub(r"<strong>\1</strong>", text)
    text = STRIKE.sub(r"<del>\1</del>", text)
    return ITALIC.sub(r"<em>\1</em>", text)


@register.filter
def rich_text(text):
    """
    Turn the description editor's simple markup into HTML:
    **bold**, *italic*, ~~strike~~, "## heading", "- bullets", "1. numbers", "> quote".
    Everything is HTML-escaped first, so the only tags in the output are the ones added here.
    (static/js/app.js has the same rules for the editor's preview tab.)
    """
    html, paragraph, list_tag = [], [], None

    def flush_paragraph():
        if paragraph:
            html.append("<p>" + "<br>".join(paragraph) + "</p>")
            paragraph.clear()

    def close_list():
        nonlocal list_tag
        if list_tag:
            html.append(f"</{list_tag}>")
            list_tag = None

    def open_list(tag):
        nonlocal list_tag
        if list_tag != tag:
            close_list()
            html.append(f"<{tag}>")
            list_tag = tag

    for raw_line in escape(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw_line.strip()
        if not line:
            flush_paragraph()
            close_list()
        elif match := BULLET.match(line):
            flush_paragraph()
            open_list("ul")
            html.append(f"<li>{_inline(match[1])}</li>")
        elif match := NUMBERED.match(line):
            flush_paragraph()
            open_list("ol")
            html.append(f"<li>{_inline(match[1])}</li>")
        elif match := HEADING.match(line):
            flush_paragraph()
            close_list()
            html.append(f"<h3>{_inline(match[1])}</h3>")
        elif match := QUOTE.match(line):
            flush_paragraph()
            close_list()
            html.append(f"<blockquote>{_inline(match[1])}</blockquote>")
        else:
            close_list()
            paragraph.append(_inline(line))

    flush_paragraph()
    close_list()
    return mark_safe("".join(html))


@register.filter
def plain_text(text):
    """The description without any markup, on one line (for product cards)."""
    lines = (BLOCK_PREFIX.sub("", line).strip() for line in (text or "").splitlines())
    joined = " ".join(line for line in lines if line)
    joined = BOLD.sub(r"\1", joined)
    joined = STRIKE.sub(r"\1", joined)
    return ITALIC.sub(r"\1", joined)
