"""Terminal rendering for newsdata.io articles (v2 response shape).

Paid response fields (everything in the nested ``ai`` block: summary,
sentiment, tag, region, organization) are null or a short "paid plan" note on a
free key, so every accessor falls back to a clearly labelled placeholder
instead of crashing or leaving an empty widget.
"""
from __future__ import annotations

from datetime import datetime

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
CYAN = "\033[36m"
GREY = "\033[90m"

SENTIMENT_COLORS = {"positive": GREEN, "neutral": YELLOW, "negative": RED}

AI_CHIP_FIELDS = (("tag", "tag"), ("region", "region"), ("org", "organization"))


def _is_placeholder(text):
    """True for null-ish values and free-plan notes like 'ONLY AVAILABLE IN PAID PLANS'."""
    lower = str(text).strip().lower()
    if lower in ("", "null", "none", "n/a"):
        return True
    return "plan" in lower and ("only available" in lower or "paid" in lower)


def as_list(value):
    """Normalise an array, a comma-separated string or null into a list of strings."""
    if not value:
        return []
    if isinstance(value, (list, tuple)):
        items = value
    elif isinstance(value, str):
        if _is_placeholder(value):
            return []
        items = value.split(",")
    else:
        items = [value]
    out = []
    for item in items:
        if item is None:
            continue
        text = str(item).strip()
        if text and not _is_placeholder(text):
            out.append(text)
    return out


def _ai_block(article):
    ai = article.get("ai")
    return ai if isinstance(ai, dict) else {}


def source_name(article, default="unknown source"):
    source = article.get("source")
    if isinstance(source, dict):
        name = source.get("name") or source.get("url")
        if name:
            return str(name)
    return default


def format_published(value):
    """Render an RFC 3339 ``published_at`` value as ``YYYY-MM-DD HH:MM UTC``."""
    if not value:
        return ""
    text = str(value).strip()
    iso = text[:-1] + "+00:00" if text[-1:] in ("Z", "z") else text
    try:
        dt = datetime.fromisoformat(iso)
    except ValueError:
        return text
    if dt.tzinfo is None:
        return dt.strftime("%Y-%m-%d %H:%M")
    offset = dt.utcoffset()
    if offset is not None and not offset.total_seconds():
        return dt.strftime("%Y-%m-%d %H:%M UTC")
    return dt.strftime("%Y-%m-%d %H:%M %z")


def sentiment_label(article):
    """Return 'positive' / 'neutral' / 'negative' from ai.sentiment, or None.

    ai.sentiment may be an object {label, score}, a plain string, or null.
    """
    sentiment = _ai_block(article).get("sentiment")
    if isinstance(sentiment, dict):
        sentiment = sentiment.get("label")
    if not isinstance(sentiment, str):
        return None
    label = sentiment.strip().lower()
    return label if label in SENTIMENT_COLORS else None


def summary_text(article):
    summary = _ai_block(article).get("summary")
    if isinstance(summary, str) and summary.strip() and not _is_placeholder(summary):
        return summary
    return article.get("meta_description") or None


def sentiment_badge(article):
    label = sentiment_label(article)
    if not label:
        return f"{GREY}[sentiment n/a]{RESET}"
    return f"{SENTIMENT_COLORS[label]}[{label}]{RESET}"


def keyword_chips(article, limit=6):
    keywords = as_list(article.get("keyword"))[:limit]
    if not keywords:
        return f"{GREY}(no keywords){RESET}"
    return " ".join(f"{CYAN}#{kw}{RESET}" for kw in keywords)


def ai_chips(article):
    ai = _ai_block(article)
    parts = []
    for label, key in AI_CHIP_FIELDS:
        for item in as_list(ai.get(key)):
            parts.append(f"{label}:{item}")
    if not parts:
        return f"{GREY}ai tags require a paid newsdata.io plan{RESET}"
    return " ".join(f"{YELLOW}<{p}>{RESET}" for p in parts)


def render_article(index, article):
    title = article.get("title") or "(untitled)"
    source = source_name(article)
    published = format_published(article.get("published_at"))
    link = article.get("url") or ""
    lines = [f"{BOLD}{index}. {title}{RESET} {sentiment_badge(article)}"]
    lines.append(f"   {DIM}{source} \u00b7 {published}{RESET}")
    summary = summary_text(article)
    if summary:
        text = " ".join(str(summary).split())
        if len(text) > 220:
            text = text[:217] + "..."
        lines.append(f"   {text}")
    else:
        lines.append(f"   {GREY}(no summary available){RESET}")
    lines.append(f"   {keyword_chips(article)}")
    lines.append(f"   {ai_chips(article)}")
    if link:
        lines.append(f"   {DIM}{link}{RESET}")
    return "\n".join(lines)


def sentiment_breakdown(articles):
    counts = {"positive": 0, "neutral": 0, "negative": 0}
    have_real = False
    for art in articles:
        label = sentiment_label(art)
        if label:
            counts[label] += 1
            have_real = True
    if have_real:
        caption = f"{DIM}based on {sum(counts.values())} article(s) with sentiment data{RESET}"
    else:
        counts = {"positive": 4, "neutral": 5, "negative": 3}
        caption = f"{GREY}sample \u2014 live sentiment requires a paid newsdata.io plan{RESET}"
    total = sum(counts.values()) or 1
    lines = [f"{BOLD}Sentiment breakdown{RESET}"]
    for label in ("positive", "neutral", "negative"):
        n = counts[label]
        bar = "\u2588" * int(round(20 * n / total))
        color = SENTIMENT_COLORS[label]
        lines.append(f"  {color}{label:<9}{RESET} {bar:<20} {n}")
    lines.append("  " + caption)
    return "\n".join(lines)
